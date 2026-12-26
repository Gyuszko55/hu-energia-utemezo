"""Percenként (és az árgörbe változásakor) újratervez minden eszközt; bekapcsolt Vezérlésnél kapcsol is."""

from __future__ import annotations

import logging
from functools import partial
import math
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ALAP_KW, CONF_AMPER, CONF_ARAM, CONF_ARGORBE, CONF_CEL_SOC, CONF_DARABOLHATO, CONF_FAZIS, CONF_HATARIDO, CONF_HAZ,
    CONF_KAPACITAS, CONF_KAPCSOLO, CONF_KW, CONF_KWH, CONF_MIN_SOC, CONF_SOC, CONF_TIPUS, CONF_TOBBLET, DOMAIN, ESZKOZ, FRISSITES_MP,
    HATASFOK, CONF_HOMERO, CONF_LITER, CONF_CEL_C, CONF_HISZT, CONF_LEGIO, CONF_LEGIO_C, CONF_COP,
    CONF_ESZK_FAZIS, CONF_HAZ_L, CONF_KOMFORT_C, CONF_MERES, CONF_VETEL, ESZK_FAZIS, CONF_ELAVULT, ELAVULT_PERC,
    CONF_HAZ_I, CONF_TARTALEK, TUSKE_ARANY, CONF_OPTIMALIZAL, CONF_FONTOSSAG,
    CONF_PV_ELORE, CONF_PV_SZORZO, CONF_PROFIL, CONF_KOPAS, CONF_KORHATASFOK, PROFIL_NAP,
    CONF_SZABALYOZO, CONF_MIN_KW, CONF_KISUTO_KW, CONF_TOLT_HATASFOK, CONF_KISUT_HATASFOK,
    CONF_PV_TELJ, CONF_AKKU_TELJ, CONF_AKKU_TOLT_POZ, CONF_EGZAKT, EGZAKT_PERC, EGZAKT_MP, CONF_RUGALMASSAG, RUGALMASSAG,
    CONF_INDITAS_FT, INDITAS_FT, CONF_KIMELO, AUTO_MIN_A, KIMELO_SZUNET_PERC, KIMELO_MINIDO_PERC, CONF_TANULAS, TANULAS_NAP, TANULAS_MIN_NAP, PV_KORR, PROFIL_KORR,
)
from .motor.terv import (
    NEGYED, Ar, Eszkoz, Terv, akku_mod, bojler_cel, bojler_igeny_kwh, futo_foglalas, igeny_kwh, indoklas, kovetkezo_hatarido,
    negyed_kezdete, tervez,
)
from .motor import elore as EL
from .meres import _amper, _kor_perc, _kw, _szam  # noqa: F401 – 1.1.0: a meres.py-ból (a tesztek innen is elérik)
from .motor import ervenyes as E
from .motor.korlat import fazis_teher, terheles_arany
from .motor.korlat import tuske as tuske_
from .motor import naplo as N
from .motor.vegrehajt import (
    KI_PROBA, MIN_BE, MIN_KI, TURELEM, Allapot, aram_a, kulso_lepes, lepes, minido, szabalyozo_ertek, szabalyozo_min_kw,
    uj_ciklus,
)
from .motor.merleg import energiamerleg
from .motor.akku import akku_strategia
from .motor import osszevetes as O
from .motor import egzakt as EG
from .motor import napelem as PV

_LOGGER = logging.getLogger(__name__)
FESZULTSEG = 230


def utc(t: datetime) -> datetime:
    """0.4.6: a tervező UTC-ben számol (időzónás), így óraátállításkor sem ugrik az idő (futásidő, minimális idők,
    a határidőig hátralévő negyedórák). Időzóna nélküli időt helyinek vesz (a 0.4.6 előtti mentett állapot ilyen)."""
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt_util.get_default_time_zone())
    return dt_util.as_utc(t)


_IDOK = ("ciklus", "fut_ig", "legionella", "valtas", "kulso_tol", "kulso_utolso")
KULSO_KUSZOB_KW = 0.02  # 0.5.0: e fölötti mért teljesítménynél működik (a készenléti fogyasztás ennél kisebb)


def _ar_most(arak: list[Ar], most: datetime) -> float | None:
    """A mostani negyedóra ára (Ft/kWh), ha van."""
    return next((p.ar for p in arak if p.tol <= most < p.tol + NEGYED), None)


def _ar_atlag(arak: list[Ar], tol: datetime, ig: datetime) -> float | None:
    """0.5.4: a [tol, ig) szakasz időarányos átlagára (Ft/kWh). Ha közben negyedóra-határ (árváltás) van, a két
    szakasz a saját árával számít, nem az egész a mostanival. Az ár nélküli részt kihagyja; ha sehol nincs ár: None."""
    if ig <= tol:
        return _ar_most(arak, ig)
    sum_ft = sum_s = 0.0
    for p in arak:
        a, b = max(p.tol, tol), min(p.tol + NEGYED, ig)
        if b > a and p.ar is not None:
            s = (b - a).total_seconds()
            sum_ft, sum_s = sum_ft + s * p.ar, sum_s + s
    return sum_ft / sum_s if sum_s else None


def _tized(x: float, n: int = 2) -> str:
    return f"{x:.{n}f}".replace(".", ",")


class UtemezoKoordinator(DataUpdateCoordinator[dict[str, Any]]):
    _elozo_meres: tuple[float | None, list[float | None]] | None = None  # 0.6.0: az előző (nem túlterhelt) mérés
    _tul_elozo = False  # 0.6.0: az előző frissítésben is túlterhelés volt
    _tul_jelezve = False
    _profil: dict[int, float] = {}  # 0.8.0: napszakos alapterhelés (helyi óra → kW); csak újra-értékadással változik
    _profil_ido: datetime | None = None
    _ossz: dict[str, dict[str, list[float | None]]] | None = None  # 1.2.0: előrejelzés–tény összevetés (pv, alap) óránként
    _profil_nf: dict[str, dict[int, float]] = {}  # 1.2.0: hétköznapi és hétvégi profil
    _pv_jelzes: str | None = None
    _archiv: dict[str, dict[str, dict]] = {}  # 1.4.0: a naplóból kiesett futások havi összesítése (eszközönként)
    _egzakt_ido: datetime | None = None  # 1.3.0
    _egzakt_fut = False
    _egzakt_telepites: bool | None = None
    _egzakt_eredmeny: dict[str, Any] | None = None  # 1.0.1: a napelem-előrejelzés utoljára jelzett állapota (egyszer naplóz)

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=timedelta(seconds=FRISSITES_MP), config_entry=entry)
        self.azonnal: dict[str, bool] = {}
        self.vezerles: dict[str, bool] = {}  # 0.2: valódi kapcsolás eszközönként (alapból ki)
        self.allapot: dict[str, Allapot] = {}
        self._tar = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self._utolso: datetime | None = None
        self.naplo: dict[str, list[N.Futas]] = {}  # 0.5.1: eszközönként a korábbi futások
        self._visszatoltve: dict[str, str] = {}  # 0.5.1: eszköz → a szenzor, amelyből az előzményt már visszatöltötte
        self._kw_most: dict[str, float] = {}  # amennyivel a sajátként bekapcsolt eszköz most tervezetten megy
        self._figyelmeztetve: set[str] = set()
        self._sikertelen: set[str] = set()  # 0.4.4: a sikertelen bekapcsolásról már szólt (a következő sikeresig nem ismétli)
        self._elavult: set[str] = set()  # 0.5.4: az elavultként jelzett mérők (a visszatérésig nem ismétli)
        self._hibak: dict[str, dict[str, str]] = {}  # 0.6.0: eszközönként az utolsó kapcsolási hiba (a sikeresig)

    async def betolt(self) -> None:
        d = await self._tar.async_load() or {}
        self.allapot = {sid: Allapot.betolt(a) for sid, a in (d.get("allapot") or {}).items()}
        self.naplo = {sid: [N.Futas.betolt(f) for f in fl] for sid, fl in (d.get("naplo") or {}).items()}
        self._visszatoltve = dict(d.get("visszatoltve") or {})
        self._ossz = {k: dict(v) for k, v in (d.get("osszevetes") or {}).items() if isinstance(v, dict)}  # 1.2.0
        self._archiv = {s: dict(v) for s, v in (d.get("archiv") or {}).items() if isinstance(v, dict)}  # 1.4.0
        for a in self.allapot.values():  # 0.4.6 előtti mentés: helyi, időzóna nélküli idők → UTC
            for k in _IDOK:
                if (t := getattr(a, k)) is not None:
                    setattr(a, k, utc(t))

    def _adat(self) -> dict[str, Any]:
        return {"allapot": {sid: a.adat() for sid, a in self.allapot.items()},
                "naplo": {sid: [f.adat() for f in fl] for sid, fl in self.naplo.items()}, "visszatoltve": self._visszatoltve,
                "osszevetes": self._ossz or {}, "archiv": self._archiv}

    def _ment(self) -> None:
        self._tar.async_delay_save(self._adat, 5)

    async def ment_most(self) -> None:
        """Újratöltés/leállítás előtt: a késleltetett mentés ne vesszen el (a `sajat` jelző kell az új példánynak)."""
        await self._tar.async_save(self._adat())

    @property
    def beall(self) -> dict[str, Any]:
        return {**self.config_entry.data, **self.config_entry.options}

    def eszkozok(self) -> dict[str, Any]:
        return {sid: s for sid, s in self.config_entry.subentries.items() if s.subentry_type == ESZKOZ}

    @callback
    def figyel(self) -> None:
        eid = [e for e in (self.beall.get(CONF_ARGORBE), self.beall.get(CONF_TOBBLET)) if e]
        if eid:
            self.config_entry.async_on_unload(async_track_state_change_event(self.hass, eid, self._valtozott))

    @callback
    def _valtozott(self, _esemeny: Any) -> None:
        """Az árgörbe vagy a többlet változott: újratervez (az eseményhurokban, késleltetve összevonva)."""
        self.config_entry.async_create_background_task(self.hass, self.async_request_refresh(), "ütemező újratervezés")

    async def profil_frissit(self) -> None:
        """0.8.0: napszakos alapterhelés a házmérő óránkénti statisztikájából (az utolsó PROFIL_NAP nap, óránként a
        felső negyedes érték). Háttérben, induláskor és 6 óránként."""
        eid = self.beall.get(CONF_HAZ)
        if not eid or not self.beall.get(CONF_PROFIL, True) or (st := self.hass.states.get(eid)) is None:
            return
        try:
            from homeassistant.components.recorder import get_instance, statistics  # noqa: PLC0415
        except ImportError:
            return
        egys = (st.attributes.get("unit_of_measurement") or "").lower()
        szor = 0.001 if egys == "w" else 1000.0 if egys == "mw" else 1.0
        most = dt_util.utcnow()
        try:
            stat = await get_instance(self.hass).async_add_executor_job(
                lambda: statistics.statistics_during_period(self.hass, most - timedelta(days=PROFIL_NAP), most, {eid},
                                                            "hour", None, {"mean"}))
        except Exception:  # noqa: BLE001 – a profil hiánya nem állítja meg az ütemezőt (marad az állandó alapterhelés)
            _LOGGER.warning("A fogyasztási profil nem számolható (%s)", eid, exc_info=True)
            return
        pontok = []
        for x in stat.get(eid, []):
            t = x["start"]
            t = dt_util.utc_from_timestamp(t) if isinstance(t, (int, float)) else t
            if (v := E.szam(x.get("mean"))) is not None:
                pontok.append((t, v * szor))
        self._profil = EL.profil(pontok, dt_util.get_default_time_zone())
        self._profil_nf = EL.profil_napfajta(pontok, dt_util.get_default_time_zone())
        self._profil_ido = most
        _LOGGER.info("Fogyasztási profil: %d óra, %d mérésből", len(self._profil), len(pontok))

    def _szorzo(self) -> float:
        """0.6.0: a biztonsági tartalékkal csökkentett korlát szorzója."""
        return 1 - min(max(E.beall(self.beall.get(CONF_TARTALEK), 0), 0.0), 50.0) / 100

    def korlat_kw(self) -> float | None:
        amper = E.beall(self.beall.get(CONF_AMPER), 0)
        return round(int(self.beall.get(CONF_FAZIS) or 1) * amper * FESZULTSEG / 1000 * self._szorzo(), 2) if amper > 0 else None

    def _mert_kw(self, eid: str | None, most: datetime, ertek: Any = None) -> float | None:
        """0.5.4: a fő mérők (ház, fázisok, többlet, vétel; 0.6.0: áram) értéke kW-ban (áramnál A-ben) – None, ha nincs,
        nem szám, vagy elavult (a beállított percnél régebben jelentett: pl. leszakadt a mérő, de az utolsó értéke megmaradt)."""
        v = (ertek or _kw)(self.hass, eid)
        if v is None:
            if eid and eid not in self._elavult:
                self._elavult.add(eid)
                st = self.hass.states.get(eid)
                _LOGGER.warning("%s: nem ad számot (%s) – nem számol vele", eid, st.state if st is not None else "nincs ilyen entitás")
            return None
        perc = E.beall(self.beall.get(CONF_ELAVULT, ELAVULT_PERC), 0)
        kor = _kor_perc(self.hass.states.get(eid), most) if perc > 0 else None
        if kor is not None and kor > perc:
            if eid not in self._elavult:
                self._elavult.add(eid)
                _LOGGER.warning("%s: %d perce nem jelentett (határ: %d perc) – elavultnak veszi, nem számol vele",
                                eid, int(kor), int(perc))
            return None
        if eid in self._elavult:
            self._elavult.discard(eid)
            _LOGGER.info("%s: újra friss mérés", eid)
        return v

    def arak(self) -> tuple[list[Ar], str | None]:
        s = self.hass.states.get(self.beall.get(CONF_ARGORBE) or "")
        if s is None:
            return [], None
        ki = []
        for p in s.attributes.get("pontok") or []:
            try:
                t = dt_util.parse_datetime(str(p["t"]))
                if t is None:
                    continue  # értelmezhetetlen időpont: kihagyja
                ar_ = None if p.get("ar") is None else E.tartomany(p["ar"], E.AR_FT)
                if p.get("ar") is not None and ar_ is None:
                    continue  # 1.0.1: nan, inf, szöveg vagy képtelen nagyságrend: a pont kimarad
                ki.append(Ar(utc(t), ar_))
            except (KeyError, TypeError, ValueError, AttributeError):
                continue
        # 1.0.1: ugyanarra a negyedórára több pont: az utolsó érvényes ár marad (a rendezés és a költség egyértelmű)
        egyedi: dict[datetime, Ar] = {}
        for a in ki:
            if a.ar is not None or a.tol not in egyedi:
                egyedi[a.tol] = a
        return sorted(egyedi.values(), key=lambda a: a.tol), s.attributes.get("forras")

    async def _async_update_data(self) -> dict[str, Any]:
        most = dt_util.utcnow()
        arak, forras = self.arak()
        b = self.beall
        tobblet_kw = max(self._mert_kw(b.get(CONF_TOBBLET), most) or 0.0, 0.0)  # elavult többlet: 0 (nem számít rá)
        ts = self.hass.states.get(b.get(CONF_TOBBLET) or "")
        tobblet_ar = E.tartomany(ts.attributes.get("betap_ar"), E.AR_FT) if ts is not None else None  # 1.0.1
        haz_kw = self._mert_kw(b.get(CONF_HAZ), most)
        korlat = self.korlat_kw()
        vetel_kw = self._mert_kw(b.get(CONF_VETEL), most) if b.get(CONF_VETEL) else None
        # 0.4.5: fázisonkénti korlát – 3 fázisnál, ha mind a három fázis mérője megvan és ad értéket
        fazis_l = [self._mert_kw(b.get(k), most) for k in CONF_HAZ_L]
        amper = E.beall(b.get(CONF_AMPER), 0)
        haromf = str(b.get(CONF_FAZIS) or "1") == "3"
        # 0.6.0: árammérő – a kismegszakító áramot figyel: ha megvan, a fázisterhelést (1 fázisnál a házét) ebből veszi,
        # a névleges 230 V-tal kW-ra váltva (a korlát is amper × 230 V, így az arány pontos, a teljesítménytényezőtől függetlenül)
        aram_k = [x for x in (CONF_HAZ_I if haromf else CONF_HAZ_I[:1]) if b.get(x)]
        aram_l = [self._mert_kw(b.get(x), most, _amper) for x in aram_k]
        if haromf and len(aram_k) == 3 and all(x is not None for x in aram_l):
            fazis_l = [x * FESZULTSEG / 1000 for x in aram_l]
        elif not haromf and aram_k and aram_l[0] is not None:
            haz_kw = max(haz_kw or 0.0, aram_l[0] * FESZULTSEG / 1000)
        fazisos = haromf and amper > 0 and all(x is not None for x in fazis_l)
        fazis_korlat = round(amper * FESZULTSEG / 1000 * self._szorzo(), 2) if fazisos else None
        # 0.5.4: ha van korlát, és a megadott ház- vagy fázismérő elavult vagy nem ad számot, nem tudni, mennyi a szabad
        # teljesítmény: újat nem indít (ami megy, megy tovább; a tervezés és a Miért-sor működik)
        merok = [b.get(CONF_HAZ)] + ([b.get(x) for x in CONF_HAZ_L] if haromf else []) + [b.get(x) for x in aram_k]
        vak = [e for e in merok if e and e in self._elavult] if korlat is not None else []
        # 0.6.0: rövid túlterhelési csúcs (pl. vízforraló): az első túlterhelt percben, ha legfeljebb TUSKE_ARANY-szoros,
        # az előző mérést veszi – a saját menő eszköz nem áll le egy tüske miatt, de újat ilyenkor sem indít. Ha a
        # következő percben is tart, a valódi mérés számít (a saját eszközök visszavesznek).
        arany = terheles_arany(haz_kw, korlat, fazis_l, fazis_korlat)  # 1.0.1: a fázisok a házmérő mellett is számítanak
        tuske = False
        if arany > 1:
            if tuske_(arany, tul_elozo=self._tul_elozo, van_elozo=self._elozo_meres is not None, tures=TUSKE_ARANY):
                tuske = True
                e_haz, e_f = self._elozo_meres
                haz_kw = e_haz if e_haz is not None and haz_kw is not None else haz_kw
                if fazisos and all(x is not None for x in e_f):
                    fazis_l = list(e_f)
            elif not self._tul_jelezve:
                self._tul_jelezve = True
                _LOGGER.warning("Túlterhelés: a mért terhelés a korlát %d %%-a – a saját eszközök visszavesznek", round(arany * 100))
            self._tul_elozo = True
        else:
            self._tul_elozo = self._tul_jelezve = False
        if not tuske:
            self._elozo_meres = (haz_kw, list(fazis_l))
        tulterheles = arany > 1 and not tuske
        dt_s = (most - self._utolso).total_seconds() if self._utolso else 0.0
        self._utolso = most
        # A saját (ütemező által bekapcsolt), újratervezett eszközök teljesítménye a házmérőben már benne van: nem foglal
        # kétszer – a mostani tervezett teljesítményükkel vonjuk le. A futó, nem megszakítható gép a mérőben marad, és a
        # futása végéig a következő negyedórákat is foglalja (a tervező nem tervezi újra, ezért máshogy nem számolna vele).
        t0 = negyed_kezdete(most)
        foglalas: dict[datetime, float] = {}
        foglalas_f: dict[datetime, list[float]] = {}
        levon = 0.0
        levon_f = [0.0, 0.0, 0.0]
        for sid, s in self.eszkozok().items():
            a = self.allapot.get(sid, Allapot())
            kw = E.beall(s.data.get(CONF_KW), 0)
            fz = ESZK_FAZIS.get(s.data.get(CONF_ESZK_FAZIS))
            if a.fut_ig is not None:
                # házmérő nélkül a mostani negyedórát is foglalja (nincs mérés, amelyben benne lenne)
                for t, p in futo_foglalas(t0, a.fut_ig, kw, haz_kw is None).items():
                    foglalas[t] = foglalas.get(t, 0.0) + p
                for t, p in futo_foglalas(t0, a.fut_ig, kw, False).items():
                    foglalas_f[t] = [x + y for x, y in zip(foglalas_f.get(t, [0.0, 0.0, 0.0]), fazis_teher(p, fz))]
            elif a.sajat:
                p = self._kw_most.get(sid, kw)
                levon += p
                if fz is not None:  # ismeretlen fázisnál nem vonja le (a mérőben marad: óvatosabb)
                    for i_ in range(3):
                        levon_f[i_] += p if fz == i_ + 1 else p / 3 if fz == 0 else 0.0
        haz_mert = haz_kw  # 1.1.0: a mérleghez a teljes mért fogyasztás (a saját eszközökkel együtt)
        if haz_kw is not None:
            haz_kw = max(haz_kw - levon, 0.0)
        most_fazis = [max(fazis_l[i_] - levon_f[i_], 0.0) for i_ in range(3)] if fazisos else None
        eszk: list[Eszkoz] = []
        info: dict[str, dict[str, Any]] = {}
        for sid, sub in self.eszkozok().items():
            d = sub.data
            tipus = d.get(CONF_TIPUS, "fogyaszto")
            soc = E.tartomany(_szam(self.hass, d.get(CONF_SOC)), E.SOC)  # 1.0.1: 0–100 %
            hat = None
            if d.get(CONF_HATARIDO):
                o, p, *_ = (int(x) for x in str(d[CONF_HATARIDO]).split(":"))
                hat = utc(kovetkezo_hatarido(dt_util.as_local(most), o, p))  # a napi határidő helyi idő
            igeny = igeny_kwh(tipus, soc=soc, cel_soc=d.get(CONF_CEL_SOC), kapacitas=d.get(CONF_KAPACITAS),
                              fix_kwh=d.get(CONF_KWH), hatasfok=E.beall(d.get(CONF_TOLT_HATASFOK), 0) / 100
                              if tipus == "akku" and d.get(CONF_TOLT_HATASFOK) else HATASFOK.get(tipus, 1.0))
            a = self.allapot.setdefault(sid, Allapot())
            uj_ciklus(a, hat)
            meres = soc
            bojler: dict[str, Any] = {}
            if tipus == "bojler":
                soc = None
                meres = E.tartomany(_szam(self.hass, d.get(CONF_HOMERO)), E.VIZ_C)  # 1.0.1
                legio_c = E.beall(d.get(CONF_LEGIO_C), 65)
                if meres is not None and meres >= legio_c - 1:
                    a.legionella = most  # elérte a legionella-hőfokot (akár magától, akár ciklusban)
                cel, legio = bojler_cel(most, cel_c=E.beall(d.get(CONF_CEL_C), 55), legionella=bool(d.get(CONF_LEGIO, True)),
                                        legionella_c=legio_c, utolso_legionella=a.legionella)
                bojler = {"homerseklet": meres, "cel_c": cel, "legionella_ciklus": legio,
                          "legionella_utoljara": dt_util.as_local(a.legionella).isoformat() if a.legionella else None}
                # 0.4.5: komfort-alsóhatár – ez alatt az ártól függetlenül fűt (amíg el nem éri; futás közben +0,5 °C)
                komfort = E.beall(d.get(CONF_KOMFORT_C), 0)
                komfort_kell = bool(komfort) and meres is not None and meres < komfort + (0.5 if a.sajat else 0.0)
                bojler["komfort_c"] = komfort or None
                bojler["komfort"] = komfort_kell
                if meres is not None and d.get(CONF_LITER):
                    igeny = bojler_igeny_kwh(homerseklet=meres, cel_c=cel, liter=E.beall(d[CONF_LITER], 0),
                                             hiszterezis=E.beall(d.get(CONF_HISZT), 5), fut=a.sajat or komfort_kell,
                                             cop=E.beall(d.get(CONF_COP), 1), hatasfok=HATASFOK["bojler"])
            if igeny is not None and meres is None:
                igeny = 0.0 if a.kesz else round(max(igeny - a.kesz_kwh, 0.0), 3)  # fix igény: a leadott levonva
            info[sid] = {"nev": sub.title, "tipus": tipus, "soc": soc, "hatarido": hat, "igeny_kwh": igeny, **bojler}
            # 0.5.0: ütemezésen kívüli futás (kézzel vagy a gép saját időzítőjével indult; nem az ütemező indította)
            # 0.5.1: minden futást követ (a naplóhoz); az ütemező saját futása nem „külső”
            sajat = a.sajat or a.fut_ig is not None
            if d.get(CONF_MERES):
                mert = _kw(self.hass, d.get(CONF_MERES))
                megy, kw_k = mert is not None and mert > KULSO_KUSZOB_KW, mert
            else:
                be = self._kapcsolo(sid)[1] if d.get(CONF_KAPCSOLO) else None
                megy = be is True or (be is None and sajat)
                kw_k = self._kw_most.get(sid, E.beall(d.get(CONF_KW), 0)) if sajat else E.beall(d.get(CONF_KW), 0)
            ar_k = _ar_atlag(arak, most - timedelta(seconds=min(dt_s, 900)), most) if dt_s > 0 else _ar_most(arak, most)
            if (kesz := kulso_lepes(a, most, megy, kw_k, ar_k, dt_s, sajat=sajat)) is not None:
                self._naploz(sid, kesz, arak)
            if a.kulso_tol is not None and not a.kulso_sajat:
                info[sid]["kulso"] = {"kezdes": dt_util.as_local(a.kulso_tol).isoformat(), "kw": round(kw_k or 0.0, 3) if megy else 0.0,
                                      "kwh": round(a.kulso_kwh, 3), "koltseg_ft": None if a.kulso_ft is None else round(a.kulso_ft, 1),
                                      "perc": int((most - a.kulso_tol).total_seconds() // 60), "mert": bool(d.get(CONF_MERES)),
                                      "szunet": not megy}
            if igeny is None or a.fut_ig is not None:
                continue
            # minimális be-/kikapcsolási idő: csak ha valóban kapcsol (Vezérlés be)
            # 1.7.0: kímélő autótöltésnél a minimális be- és kikapcsolt idő 15 perc (ritkább kapcsolás, pl. ingadozó korlátnál)
            kimelo = tipus == "auto" and d.get(CONF_KIMELO, True)
            perc = timedelta(minutes=KIMELO_MINIDO_PERC if kimelo else 5)
            kell, tilos = minido(a, most, azonnal=self.azonnal.get(sid, False) or bool(bojler.get("komfort")),
                                 min_be=perc, min_ki=perc) if self.vezerles.get(sid) else (False, False)
            info[sid]["minido"] = "be" if kell else "ki" if tilos else None
            info[sid]["minido_perc"] = int(perc.total_seconds() // 60)
            if (vak or tuske) and not a.sajat:
                tilos, kell = True, False
                info[sid]["vak" if vak else "tuske"] = True
            eszk.append(Eszkoz(sid, sub.title, tipus, E.beall(d.get(CONF_KW), 0), igeny, hatarido=hat,
                               darabolhato=bool(d.get(CONF_DARABOLHATO, tipus != "fogyaszto")),
                               azonnal=self.azonnal.get(sid, False) or bool(bojler.get("komfort")),
                               min_kw=self._min_kw(d, tipus), most_kell=kell, most_tilos=tilos,
                               fazis=ESZK_FAZIS.get(d.get(CONF_ESZK_FAZIS)), elsobbseg=int(d.get(CONF_FONTOSSAG) or 3),
                               rugalmassag=RUGALMASSAG.get(d.get(CONF_RUGALMASSAG) or "nagy", 0.0),
                               inditas_ft=E.szam(d.get(CONF_INDITAS_FT), INDITAS_FT.get(tipus, 0.0)),
                               # 1.7.0: autónál (alapból) rövid szünetre nem kapcsol ki, 6 A-en tartja
                               tart_szunet=timedelta(minutes=KIMELO_SZUNET_PERC)
                               if tipus == "auto" and d.get(CONF_KIMELO, True) and a.sajat and self.vezerles.get(sid) else None,
                               # a mért többletből a saját, most menő eszköz fogyasztása már hiányzik: visszakapja
                               most_megy_kw=self._kw_most.get(sid, E.beall(d.get(CONF_KW), 0))
                               if a.sajat and self.vezerles.get(sid) else 0.0))
        # 0.8.0: napszakos alapterhelés és várható napelem-többlet a jövő negyedóráira
        tz = dt_util.get_default_time_zone()
        jovo = [p.tol for p in arak if p.tol >= t0] or [t0 + NEGYED * x for x in range(96)]
        alap_q = EL.alap_negyedek(self._profil, jovo, tz, self._profil_nf) if self._profil and b.get(CONF_PROFIL, True) else {}
        # 1.4.0: tanulás – ahol a ház rendszeresen többet fogyasztott, mint a profil, ott a profilt arányosan megemeli
        # (csak felfelé: a korlát szempontjából óvatos), a napelem-előrejelzést ahol rendszeresen túlbecsült, lejjebb veszi
        alap_q_nyers = dict(alap_q)  # az összevetés a nyers profilt rögzíti (különben a korrekció önmagát mérné vissza)
        tanul = bool(b.get(CONF_TANULAS, True)) and self._ossz is not None
        korr_alap = (O.orankenti_arany(self._ossz.get("alap", {}), most, tz, TANULAS_NAP, TANULAS_MIN_NAP) if tanul else {})
        korr_alap = {h: min(max(v, PROFIL_KORR[0]), PROFIL_KORR[1]) for h, v in korr_alap.items()}
        if korr_alap and alap_q:
            alap_q = {q: round(v * korr_alap.get(q.astimezone(tz).hour, 1.0), 3) for q, v in alap_q.items()}
        korr_pv = (O.orankenti_arany(self._ossz.get("pv", {}), most, tz, TANULAS_NAP, TANULAS_MIN_NAP) if tanul else {})
        korr_pv = {h: min(max(v, PV_KORR[0]), PV_KORR[1]) for h, v in korr_pv.items()}
        alap_kw = E.beall(b.get(CONF_ALAP_KW), 0)
        elore_t: dict[datetime, float] = {}
        pv_nyers: dict[datetime, float] = {}
        pv_allapot = None
        if b.get(CONF_PV_ELORE):
            pvs = self.hass.states.get(b[CONF_PV_ELORE])
            pontok_pv = EL.pv_pontok(dict(pvs.attributes)) if pvs is not None and pvs.state not in ("unavailable", "unknown") else []
            # 1.0.1: a lejárt (nem frissült) vagy régen frissült előrejelzésre nem tervez
            pv_allapot = EL.pv_friss(pontok_pv, most, utc(pvs.last_updated) if getattr(pvs, "last_updated", None) else None)
            if pv_allapot == "ok":
                pv_nyers = EL.pv_negyedek(pontok_pv)
                pv = EL.pv_negyedek(pontok_pv, E.beall(b.get(CONF_PV_SZORZO), 80) / 100)
                if korr_pv:  # 1.4.0: a tanult óránkénti szorzó a beállított helyett (ahol van elég adat)
                    pv = {q: round(pv_nyers[q] * korr_pv[q.astimezone(tz).hour], 3) if q.astimezone(tz).hour in korr_pv else v
                          for q, v in pv.items()}
                elore_t = EL.tobblet_elore(pv, alap_q, alap_kw, t0)
            elif pv_allapot != self._pv_jelzes:
                _LOGGER.warning("A napelem-előrejelzés (%s) nem használható: %s – nélküle tervez", b[CONF_PV_ELORE], pv_allapot)
            self._pv_jelzes = pv_allapot
        opt: dict[str, Any] = {}
        fn = partial(tervez, arak, most, eszk, korlat_kw=korlat, alap_kw=alap_kw,
                     most_haz_kw=haz_kw, tobblet_kw=tobblet_kw,
                     tobblet_ar=tobblet_ar,
                     foglalas=foglalas, fazis_korlat_kw=fazis_korlat, most_fazis_kw=most_fazis,
                     foglalas_f=foglalas_f if fazisos else None, vetel_kw=vetel_kw,
                     optimalizal=bool(b.get(CONF_OPTIMALIZAL, True)), info=opt, alap_q=alap_q or None,
                     elore=elore_t or None)
        # 0.7.0: a tervezés (több sorrend kipróbálása) háttérszálon – tiszta függvény, nem nyúl a HA-hoz
        ex = getattr(self.hass, "async_add_executor_job", None)
        tervek = {t.azon: t for t in (await ex(fn) if ex is not None else fn())}
        # 1.3.0: kísérleti egzakt (MILP) tervező – ugyanazokkal a bemenetekkel, EGZAKT_PERC percenként, háttérszálon;
        # csak összevet, nem vezérel. Az Azonnal és a nemrég bekapcsolt eszköz terve rögzített (a heurisztikáé).
        if b.get(CONF_EGZAKT) and arak and ex is not None and not self._egzakt_fut and (
                self._egzakt_ido is None or most - self._egzakt_ido >= timedelta(minutes=EGZAKT_PERC)):
            self._egzakt_ido = most
            rogz = [tervek[e.azon] for e in eszk if (e.azonnal or e.most_kell) and e.azon in tervek]
            pont_h = EG.pontszam(eszk, list(tervek.values()))
            fn_e = partial(EG.egzakt_terv, arak, most, eszk, rogzitett=rogz, korlat_kw=korlat, alap_kw=alap_kw,
                           alap_q=alap_q or None, most_haz_kw=haz_kw, foglalas=foglalas, fazis_korlat_kw=fazis_korlat,
                           most_fazis_kw=most_fazis, foglalas_f=foglalas_f if fazisos else None, tobblet_kw=tobblet_kw,
                           tobblet_ar=tobblet_ar, elore=elore_t or None, idokorlat_s=EGZAKT_MP)
            self.config_entry.async_create_background_task(self.hass, self._egzakt(fn_e, eszk, pont_h, most),
                                                           "ütemező egzakt összevetés")
        ki: dict[str, Any] = {}
        for sid, i in info.items():
            a = self.allapot[sid]
            terv = tervek.get(sid)
            if a.fut_ig is not None:  # a nem megszakítható futás tart: a végéig megy
                n = max(int((a.fut_ig - negyed_kezdete(most)) / NEGYED), 1)
                terv = Terv(sid, [negyed_kezdete(most) + NEGYED * k for k in range(n)], most=True, ok="fut")
            if terv is None:
                terv = Terv(sid, ok="nincs_soc")
            i["terv"] = terv
            i["miert"] = (f"{i['nev']}: nincs {'hőmérő' if i['tipus'] == 'bojler' else 'töltöttség-adat'} és fix igény – nem tervez."
                          if terv.ok == "nincs_soc"
                          else f"{i['nev']}: fut {dt_util.as_local(a.fut_ig).strftime('%H:%M')}-ig (egyben, nem szakítja meg)."
                          if terv.ok == "fut"
                          else indoklas(terv, i["nev"], i["hatarido"], dt_util.get_default_time_zone()))
            if i["tipus"] == "bojler" and i.get("homerseklet") is not None:
                if terv.ok == "nincs_igeny":
                    i["miert"] = f"{i['nev']}: a víz {i['homerseklet']:.0f} °C – most nem kell fűteni (cél {i['cel_c']:.0f} °C)."
                if i.get("komfort") and terv.most:
                    i["miert"] = (f"{i['nev']}: a víz {i['homerseklet']:.0f} °C, a komfort-alsóhatár ({i['komfort_c']:.0f} °C) "
                                  "alatt – az ártól függetlenül most fűt.")
                if i.get("legionella_ciklus"):
                    i["miert"] += f" Heti legionella-ciklus: {i['cel_c']:.0f} °C-ra fűt."
            if a.kesz and terv.ok == "nincs_igeny":
                i["miert"] = f"{i['nev']}: lefutott – a következő ciklusban (a határidő után) indulhat újra."
            if a.felulirva:
                i["miert"] += " Kézzel közbenyúltak: a határidőig nem kapcsol."
            if i.get("vak"):
                i["miert"] += f" A mérő ({', '.join(vak)}) nem ad friss adatot: amíg vissza nem jön, most nem indít."
            if i.get("tuske"):
                i["miert"] += " Rövid túlterhelési csúcs: ebben a percben nem indít."
            if (h := self._hibak.get(sid)) is not None:
                i["hiba"] = h
            if (k := i.get("kulso")) is not None:
                i["miert"] += (f" Ütemezésen kívül megy {dt_util.as_local(a.kulso_tol).strftime('%H:%M')} óta"
                               + (" (most szünetel)" if k["szunet"] else f", most {_tized(k['kw'])} kW")
                               + f", eddig {_tized(k['kwh'])} kWh" + (f", {k['koltseg_ft']:.0f} Ft" if k["koltseg_ft"] is not None else "") + ".")
            # érvényes terv: van ár, vagy ár nélkül a határidő miatt tervezett; különben nem kapcsol se be, se ki
            await self._vegrehajt(sid, i, terv, most, dt_s, terv.ok not in ("nincs_ar", "nincs_soc"))
            # 0.4.5: az Azonnal kapcsoló magától visszaáll, ha elérte a célt, vagy a nem megszakítható futás lement
            if self.azonnal.get(sid) and (terv.ok == "nincs_igeny" or a.kesz):
                self.azonnal[sid] = False
                _LOGGER.info("%s: az Azonnal visszaállt (%s)", i["nev"], "lefutott" if a.kesz else "elérte a célt")
            i["allapot"] = a.adat()
            i["vezerles"] = self.vezerles.get(sid, False)
            if i["tipus"] == "akku":
                d = self.eszkozok()[sid].data
                min_soc = E.beall(d.get(CONF_MIN_SOC), 0)
                i["akku_mod"], i["akku_miert"] = akku_mod(arak, most, i["soc"], min_soc, terv, tobblet_kw)
                # 0.8.0: gazdaságos merítés – ha ismert a töltöttség és a kapacitás (a töltés, a minimum és a mostani
                # többlet elsőbbsége marad)
                # 1.2.0: előretekintő stratégia és 24 órás töltöttség-előrejelzés (a tervezett hálózati töltéssel és a
                # várható napelem-többlettel) – a pálya akkor is, ha most tölt vagy a minimumon áll
                if i["soc"] is not None and d.get(CONF_KAPACITAS) and arak:
                    strat = akku_strategia(
                        {p.tol: p.ar for p in arak if p.ar is not None}, most, soc=i["soc"], min_soc=min_soc,
                        kapacitas_kwh=E.beall(d[CONF_KAPACITAS], 0), alap=alap_q, alap_kw=alap_kw, tobblet=elore_t,
                        tobblet_ar=tobblet_ar, hatasfok=self._korhatasfok(d), kopas_ft=E.beall(d.get(CONF_KOPAS, 20), 0),
                        kisuto_kw=E.szam(d.get(CONF_KISUTO_KW)), tolto_kw=E.beall(d.get(CONF_KW), 0) or None,
                        kisut_hatasfok=E.beall(d.get(CONF_KISUT_HATASFOK), 0) / 100 or None,
                        tolt_hatasfok=E.beall(d.get(CONF_TOLT_HATASFOK), 0) / 100 or None,
                        tolt_terv=dict(zip(terv.negyedek, terv.kw_negyed)))
                    i["akku_strategia"] = {
                        "kuszob_ft": strat.kuszob, "merites_kwh": strat.merites_kwh, "merites_negyed": len(strat.merites),
                        "soc_elore": [{"t": dt_util.as_local(t).isoformat(timespec="minutes"), "soc": s_} for t, s_ in strat.orankent()],
                        "soc_min_24h": min((s_ for _, s_ in strat.palya), default=None)}
                    # a töltés, a minimum és a mostani többlet elsőbbsége marad
                    if i["akku_mod"] != "toltes" and i["soc"] > min_soc and tobblet_kw <= 0:
                        i["akku_mod"], i["akku_miert"] = strat.mod, strat.miert
            ki[sid] = i
        self._ment()
        diag = {"elavult": sorted(self._elavult), "vak": vak, "tuske": tuske, "tulterheles": tulterheles,
                "terheles_arany": round(arany, 3), "van_ar": bool(arak),
                "sikertelen": sorted(ki[s]["nev"] for s in self._sikertelen if s in ki),
                "kapcsolasi_hiba": {ki[s]["nev"]: h for s, h in self._hibak.items() if s in ki}, "optimalizalas": opt,
                "alap_profil": dict(sorted(self._profil.items())) or None,
                "pv_elore": pv_allapot,
                "pv_tobblet_kwh_24h": round(sum(v for q, v in elore_t.items() if q < t0 + timedelta(hours=24)) * 0.25, 2)}
        # 1.1.0: egységes energiamérleg – napelem, energiatároló, hálózat, ház, és ebből az ütemezett eszközök
        akku_m = self._mert_kw(b.get(CONF_AKKU_TELJ), most) if b.get(CONF_AKKU_TELJ) else None
        if akku_m is not None and not b.get(CONF_AKKU_TOLT_POZ, True):
            akku_m = -akku_m
        halozat = None
        if vetel_kw is not None:
            halozat = vetel_kw - (tobblet_kw if b.get(CONF_TOBBLET) and vetel_kw <= 0.01 else 0.0)
        elif b.get(CONF_TOBBLET):
            halozat = -tobblet_kw if tobblet_kw > 0 else None
        merleg = energiamerleg(pv_kw=self._mert_kw(b.get(CONF_PV_TELJ), most) if b.get(CONF_PV_TELJ) else None,
                               akku_kw=akku_m, halozat_kw=halozat, haz_kw=haz_mert,
                               utemezett_kw=sum(v for s_, v in self._kw_most.items() if self.allapot.get(s_, Allapot()).sajat),
                               van_pv=bool(b.get(CONF_PV_TELJ)), van_akku=bool(b.get(CONF_AKKU_TELJ)))
        # 1.2.0: előrejelzés és tény – napelem (nyers előrejelzés vs. mért termelés), alapterhelés (profil vs. a mért
        # fogyasztás az ütemezett eszközök nélkül)
        if self._ossz is None:
            self._ossz = {}
        if b.get(CONF_PV_TELJ):
            pvr = self._ossz.setdefault("pv", {})
            O.teny_hozzaad(pvr, most, merleg.get("pv_kw"), dt_s)
            if pv_nyers:
                O.elore_rogzit(pvr, pv_nyers, most)
            O.tisztit(pvr, most)
            diag["pv_pontossag"] = O.statisztika(pvr, most, csak_nappal=True)
        if alap_q_nyers and haz_mert is not None:
            alr = self._ossz.setdefault("alap", {})
            O.teny_hozzaad(alr, most, merleg.get("egyeb_kw"), dt_s)
            O.elore_rogzit(alr, alap_q_nyers, most)
            O.tisztit(alr, most)
            diag["profil_pontossag"] = O.statisztika(alr, most)
        if b.get(CONF_EGZAKT):
            diag["egzakt"] = self._egzakt_eredmeny
        if korr_pv or korr_alap:
            diag["tanulas"] = {"pv_szorzo": dict(sorted(korr_pv.items())) or None,
                               "profil_szorzo": dict(sorted(korr_alap.items())) or None}
        if self._profil_nf.get("hetvege"):
            diag["alap_profil_hetvege"] = dict(sorted(self._profil_nf["hetvege"].items()))
        diag["allapot"] = ("hiba" if vak or tulterheles or diag["kapcsolasi_hiba"]
                           else "figyelmeztetes" if diag["elavult"] or diag["sikertelen"] or tuske or not arak
                           or pv_allapot not in (None, "ok") else "rendben")
        return {"most": most, "forras": forras, "diag": diag, "korlat_kw": korlat, "haz_kw": haz_kw, "tobblet_kw": tobblet_kw,
                "tobblet_ar": tobblet_ar, "eszkozok": ki, "van_ar": bool(arak), "elavult": sorted(self._elavult), "merleg": merleg}

    async def _egzakt(self, fn: Any, eszk: list[Eszkoz], pont_h: tuple, most: datetime) -> None:
        """1.3.0: az egzakt terv háttérben; ha a scipy nincs meg, egyszer megpróbálja telepíteni (csak ha az összevetést
        bekapcsolták). Az eredmény az Állapot szenzor `egzakt` jellemzőjébe kerül."""
        self._egzakt_fut = True
        try:
            if not await self.hass.async_add_executor_job(EG.elerheto):
                if self._egzakt_telepites is None:
                    self._egzakt_telepites = await self._scipy_telepit()
                if not self._egzakt_telepites or not await self.hass.async_add_executor_job(EG.elerheto):
                    self._egzakt_eredmeny = {"allapot": "nem_elerheto", "ido": dt_util.as_local(most).isoformat(timespec="minutes")}
                    return
            r = await self.hass.async_add_executor_job(fn)
            if r is None:
                return
            pont_e = EG.pontszam(eszk, r.tervek)
            self._egzakt_eredmeny = {
                "allapot": r.allapot, "ido_s": r.ido_s, "valtozok": r.valtozok,
                "ido": dt_util.as_local(most).isoformat(timespec="minutes"),
                "heurisztika_ft": pont_h[-1], "egzakt_ft": pont_e[-1], "kulonbseg_ft": round(pont_h[-1] - pont_e[-1], 2),
                "heurisztika_hiany_kwh": round(sum(pont_h[:-1]), 3), "egzakt_hiany_kwh": round(sum(pont_e[:-1]), 3),
                "egzakt_jobb": pont_e < pont_h}
        except Exception:  # noqa: BLE001 – a kísérleti összevetés hibája nem érinti a vezérlést
            _LOGGER.warning("Az egzakt összevetés nem sikerült", exc_info=True)
            self._egzakt_eredmeny = {"allapot": "hiba", "ido": dt_util.as_local(most).isoformat(timespec="minutes")}
        finally:
            self._egzakt_fut = False

    async def _scipy_telepit(self) -> bool:
        """A scipy telepítése a Home Assistant saját követelmény-kezelőjével (csak a bekapcsolt összevetéshez)."""
        try:
            from homeassistant.requirements import async_process_requirements  # noqa: PLC0415

            await async_process_requirements(self.hass, DOMAIN, ["scipy>=1.11"])
            _LOGGER.info("A scipy telepítve az egzakt összevetéshez")
            return True
        except Exception:  # noqa: BLE001
            _LOGGER.warning("A scipy nem telepíthető – az egzakt összevetés nem érhető el", exc_info=True)
            return False

    def _naploz(self, sid: str, kesz: dict[str, Any], arak: list[Ar] | None = None) -> None:
        """Lezárult futás a naplóba (a tüskéket kihagyja). 0.9.0: a nap átlagára (a megtakarításhoz) és – ha az ütemező
        indította – az indításkor tervezett költség."""
        a = self.allapot.get(sid)
        terv_ft = a.terv_ft if a is not None and kesz["sajat"] else None
        if a is not None:
            a.terv_ft = None
        if kesz["kwh"] < N.MIN_KWH:
            return
        tz = dt_util.get_default_time_zone()
        atlag = N.napi_atlag(arak or [], kesz["tol"].astimezone(tz).strftime("%Y-%m-%d"), tz)
        f = N.Futas(kesz["tol"], kesz["ig"], kesz["kwh"], kesz["max_kw"], kesz["ft"], "perc",
                    "utemezo" if kesz["sajat"] else "kezi", atlag, terv_ft)
        self._naplo_ir(sid, N.hozzaad(self.naplo.get(sid, []), [f]))

    async def visszatolt(self) -> None:
        """0.5.1: a korábbi futások visszatöltése a Teljesítmény-szenzor előzményéből – a részletes előzményből percre
        pontosan, a régebbi óránkénti statisztikából órára pontosan. Szenzoronként egyszer (új szenzornál újra)."""
        try:
            from homeassistant.components.recorder import get_instance, history, statistics  # noqa: PLC0415
        except ImportError:
            return
        most = dt_util.utcnow()
        for sid, sub in self.eszkozok().items():
            eid = sub.data.get(CONF_MERES)
            if not eid or self._visszatoltve.get(sid) == eid or (st := self.hass.states.get(eid)) is None:
                continue
            egys = (st.attributes.get("unit_of_measurement") or "").lower()
            szor = 0.001 if egys == "w" else 1000.0 if egys == "mw" else 1.0
            try:
                inst = get_instance(self.hass)
                h = await inst.async_add_executor_job(
                    lambda e=eid: history.state_changes_during_period(self.hass, most - timedelta(days=30), most, e,
                                                                     no_attributes=True, include_start_time_state=True))
                pontok = []
                for s in h.get(eid, []):
                    v = E.szam(s.state)
                    pontok.append((s.last_changed, None if v is None else v * szor))  # nem elérhető: nem fogyaszt
                reszletes = N.futasok_meresbol(pontok, most)
                tol_r = min((t for t, _ in pontok), default=most)
                stat = await inst.async_add_executor_job(
                    lambda e=eid, t=tol_r: statistics.statistics_during_period(self.hass, most - timedelta(days=400), t,
                                                                               {e}, "hour", None, {"mean"}))
                orak = []
                for x in stat.get(eid, []):
                    t = x["start"]
                    t = dt_util.utc_from_timestamp(t) if isinstance(t, (int, float)) else t
                    if (v := E.szam(x.get("mean"))) is not None and t + timedelta(hours=1) <= tol_r:
                        orak.append((t, v * szor))
                orasok = N.futasok_orasbol(orak)
            except Exception:  # noqa: BLE001 – a visszatöltés hibája nem állítja meg az ütemezőt
                _LOGGER.warning("%s: a korábbi futások nem tölthetők vissza (%s)", sub.title, eid, exc_info=True)
                continue
            # a még tartó futást a követés zárja le: a visszatöltésből a most is futót kihagyja
            if self.allapot.get(sid) and self.allapot[sid].kulso_tol is not None:
                reszletes = [f for f in reszletes if f.ig < self.allapot[sid].kulso_tol]
            self._naplo_ir(sid, N.hozzaad(self.naplo.get(sid, []), orasok + reszletes))
            self._visszatoltve[sid] = eid
            _LOGGER.info("%s: %d korábbi futás visszatöltve (%d percre, %d órára pontos)", sub.title,
                         len(reszletes) + len(orasok), len(reszletes), len(orasok))
        self._ment()
        self.async_update_listeners()

    def _naplo_ir(self, sid: str, uj: list[N.Futas]) -> None:
        """1.4.0: a naplóból kieső (legrégebbi) futások havi összesítése az archívumba kerül, hogy a hosszú távú
        statisztika ne vesszen el."""
        if "_archiv" not in self.__dict__:
            self._archiv = {}
        regi = self.naplo.get(sid, [])
        if regi and uj:
            hatar = uj[0].tol
            kiesett = [f for f in regi if f.tol < hatar]
            if kiesett:
                tz = dt_util.get_default_time_zone()
                arch = self._archiv.setdefault(sid, {})
                for k, x in N.honap_agg(kiesett, tz).items():
                    arch[k] = N.agg_osszead(arch.get(k, {}), x)
        self.naplo[sid] = uj

    def gazdasagossag(self, sid: str | None = None) -> dict[str, Any]:
        """1.4.0: gazdaságossági elemzés – egy eszközé vagy (sid nélkül) mindegyiké együtt: idei, tavalyi, összes és
        az utolsó 12 hónap (kWh, Ft, elért és napi átlagár, megtakarítás, az ütemező aránya, a terv pontossága)."""
        tz = dt_util.get_default_time_zone()
        honapok: dict[str, dict] = {}
        for s in ([sid] if sid else list(self.eszkozok())):
            hs = dict(self._archiv.get(s, {}))
            for k, x in N.honap_agg(self.naplo.get(s, []), tz).items():
                hs[k] = N.agg_osszead(hs.get(k, {}), x)
            for k, x in hs.items():
                honapok[k] = N.agg_osszead(honapok.get(k, {}), x)
        return N.gazdasagossag(honapok, dt_util.now().strftime("%Y-%m"))

    def naplo_adat(self, sid: str, db: int = 15) -> dict[str, Any]:
        """A futásnapló a kártyának: az utolsó `db` futás (helyi idővel, legújabb elöl) és a havi összesítés."""
        fl = self.naplo.get(sid, [])
        tz = dt_util.get_default_time_zone()

        def egy(f: N.Futas) -> dict[str, Any]:
            return f.adat() | {"tol": dt_util.as_local(f.tol).isoformat(), "ig": dt_util.as_local(f.ig).isoformat(),
                               "perc": int((f.ig - f.tol).total_seconds() // 60)}
        return {"naplo": [egy(f) for f in reversed(fl[-db:])], "havonta": N.havonta(fl, tz)[-12:],
                "naponta": N.naponta(fl, tz)[-31:], "utolso_futas": egy(fl[-1]) if fl else None}

    def honap_adat(self, sid: str) -> dict[str, Any]:
        """0.9.0: az eszköz e havi összesítése (helyi hónap) – a Havi költség szenzornak."""
        tz = dt_util.get_default_time_zone()
        most = dt_util.now()
        h = most.strftime("%Y-%m")
        fl = [f for f in self.naplo.get(sid, []) if f.tol.astimezone(tz).strftime("%Y-%m") == h]
        x = (N.havonta(fl, tz) or [{"honap": h, "db": 0, "kwh": 0.0, "ft": 0, "megtakaritas_ft": None, "terv_ft": None, "teny_ft": None}])[0]
        x["ft_ismert"] = sum(f.ft for f in fl if f.ft is not None)
        x["napi"] = N.naponta(fl, tz)[-7:]
        return x

    def _kapcsolo(self, sid: str) -> tuple[str | None, bool | None, Any]:
        eid = self.eszkozok()[sid].data.get(CONF_KAPCSOLO)
        st = self.hass.states.get(eid) if eid else None
        if st is None or st.state in ("unavailable", "unknown"):
            return eid, None, st
        dom = eid.split(".")[0]
        if dom in ("switch", "input_boolean"):
            return eid, st.state == "on", st
        if dom in ("number", "input_number"):
            try:
                lo = E.beall(st.attributes.get("min"), 0)
                # 0 feletti minimumnál a minimumon töltés és a „ki” nem különböztethető meg: nem tudni (nem kézi közbenyúlás)
                return eid, (float(st.state) > lo) if lo <= 0 else None, st
            except (TypeError, ValueError):
                return eid, None, st
        return eid, None, st  # nyomógomb: nincs állapota

    async def _vegrehajt(self, sid: str, i: dict[str, Any], terv: Terv, most: datetime, dt_s: float, van_ar: bool) -> None:
        """0.2: valódi kapcsolás – csak bekapcsolt Vezérlésnél és beállított kapcsolónál."""
        a = self.allapot[sid]
        d = self.eszkozok()[sid].data
        if sid not in self.vezerles:
            return  # a Vezérlés kapcsoló még nem állt vissza (indulás, újratöltés): a `sajat` jelzőhöz nem nyúl
        eid, be, st = self._kapcsolo(sid)
        if not self.vezerles.get(sid) or not eid:
            if a.sajat and not self.vezerles.get(sid):
                a.sajat = False  # a vezérlést kikapcsolták: ami megy, megy tovább, de már nem az övé
            return
        if st is None or st.state in ("unavailable", "unknown"):
            return  # 0.5.4: az eszköz nem elérhető vagy az állapota ismeretlen: nem nyúl hozzá (a tervezés megy tovább)
        kw_most = terv.kw_negyed[0] if terv.most and terv.kw_negyed else E.beall(d.get(CONF_KW), 0)
        parancs = lepes(a, most, terv_most=terv.most, kw_most=kw_most if a.sajat else 0.0,
                        darabolhato=bool(d.get(CONF_DARABOLHATO, i["tipus"] != "fogyaszto")),
                        negyedek=len(terv.negyedek), bekapcsolva=be, dt_s=dt_s, van_ar=van_ar)
        if a.latta_be:
            self._sikertelen.discard(sid)  # sikerült: egy újabb hibánál ismét szól
        if a.uzenet == "sikertelen_ki":
            _LOGGER.warning("%s: a kikapcsolás után a kapcsoló (%s) %d próbálkozás után is bekapcsolva maradt – feladja, "
                            "kézi bekapcsolásnak veszi", i["nev"], eid, KI_PROBA + 1)
        if a.uzenet == "sikertelen" and sid not in self._sikertelen:
            self._sikertelen.add(sid)
            _LOGGER.warning("%s: a bekapcsolás után a kapcsoló (%s) %d percig nem jelzett vissza – sikertelennek veszi, "
                            "később újra próbálja (a következő sikeres bekapcsolásig nem jelzi újra)",
                            i["nev"], eid, int(TURELEM.total_seconds() // 60))
        if i.get("minido") == "be" and terv.most:
            i["miert"] = i.get("miert", "") + f" Nemrég kapcsolt be: legalább {i.get('minido_perc', 5)} percig megy."
        elif i.get("minido") == "ki" and not terv.most:
            i["miert"] = i.get("miert", "") + f" Nemrég kapcsolt ki: legalább {i.get('minido_perc', 5)} percig áll."
        i["miert"] = i.get("miert", "") + {"turelem": " Bekapcsolta, a kapcsoló visszajelzésére vár.",
                       "sikertelen": " A bekapcsolás nem sikerült (a kapcsoló nem jelzett vissza) – később újra próbálja.",
                       "turelem_ki": " Kikapcsolta, a kapcsoló visszajelzésére vár.",
                       "ki_ujra": " A kikapcsolás nem sikerült – újra próbálja.",
                       "sikertelen_ki": " A kikapcsolás többszöri próbára sem sikerült – kézi bekapcsolásnak veszi.",
                       }.get(a.uzenet or "", "")
        if a.sajat:
            self._kw_most[sid] = kw_most if terv.most else E.beall(d.get(CONF_KW), 0)
        else:
            self._kw_most.pop(sid, None)
        dom = eid.split(".")[0]
        aram = d.get(CONF_ARAM) or d.get(CONF_SZABALYOZO)  # 1.1.0: általános szabályozó
        try:
            if dom in ("number", "input_number"):  # régi mód: a töltőáram egyben a be/ki
                lo = st.attributes.get("min")
                if parancs == "ki":
                    if E.beall(lo, 0) > 0 and sid not in self._figyelmeztetve:
                        self._figyelmeztetve.add(sid)
                        _LOGGER.warning("%s: a töltőáram (%s) minimuma %s A – ezzel a töltés nem áll le. Add meg a töltő "
                                        "be/ki kapcsolóját Kapcsolónak, az áramot a Töltőáram mezőben.", i["nev"], eid, lo)
                    await self.hass.services.async_call(dom, "set_value", {"entity_id": eid, "value": lo or 0}, blocking=True)
                elif parancs == "be" or (a.sajat and terv.most):
                    await self._aram(eid, kw_most, parancs == "be", d)
            else:
                if aram and parancs == "be":  # előbb az áram, aztán a bekapcsolás: ne induljon a korábbi (nagyobb) árammal
                    await self._aram(aram, kw_most, True, d)
                if parancs and dom in ("switch", "input_boolean"):
                    await self.hass.services.async_call(dom, "turn_on" if parancs == "be" else "turn_off",
                                                        {"entity_id": eid}, blocking=True)
                elif parancs == "be" and dom in ("button", "input_button"):
                    await self.hass.services.async_call(dom, "press", {"entity_id": eid}, blocking=True)
                if aram and parancs != "be" and a.sajat and terv.most:  # menet közben: követi a korlát szerinti áramot
                    await self._aram(aram, kw_most, False, d)
            if parancs == "be":
                a.terv_ft = terv.koltseg_ft if terv.negyedek else None  # 0.9.0: tervezett költség a futás naplójához
            if parancs == "be" and self._kapcsolo(sid)[1]:
                # a kapcsoló már a parancs után visszajelzett: innentől a „ki” kézi közbenyúlás, nem sikertelen parancs
                a.latta_be = True
            if parancs == "ki" and self._kapcsolo(sid)[1] is False:
                a.latta_ki = True  # a kikapcsolás rögtön látszik
            if parancs:
                _LOGGER.info("%s: %s (%s)", i["nev"], parancs, eid)
                self._hibak.pop(sid, None)  # 0.6.0: sikeres parancs: a korábbi hiba törlődik
        except Exception as err:  # noqa: BLE001 – egy eszköz hibája nem állítja meg a többit
            _LOGGER.warning("%s: a kapcsolás nem sikerült (%s)", i["nev"], eid, exc_info=True)
            self._hibak[sid] = {"ido": dt_util.as_local(most).isoformat(timespec="seconds"), "entitas": eid,
                                "parancs": parancs or "", "uzenet": str(err)[:200] or type(err).__name__}

    @staticmethod
    def _korhatasfok(d: dict[str, Any]) -> float:
        """1.1.0: körhatásfok – ha a töltési és a merítési külön meg van adva, a szorzatuk, különben a megadott kör."""
        t, m = E.beall(d.get(CONF_TOLT_HATASFOK), 0), E.beall(d.get(CONF_KISUT_HATASFOK), 0)
        return t * m / 10000 if t and m else E.beall(d.get(CONF_KORHATASFOK), 90) / 100

    def _min_kw(self, d: dict[str, Any], tipus: str) -> float | None:
        """1.1.0: a szabályozott teljesítmény alsó határa. Autó: a beállított, vagy 1,4 kW (6 A). Más eszköz csak
        szabályozóval szabályozható: a beállított minimum, vagy a szabályozó legkisebb értéke kW-ban."""
        if tipus == "auto":  # 1.7.0: legalább 6 A minden fázison (háromfázisú töltőnél 4,14 kW, nem 1,4)
            also = round(AUTO_MIN_A * 230 * self._eszk_fazisszam(d) / 1000, 2)
            m = E.szam(d.get(CONF_MIN_KW))
            return max(m, also) if m is not None and m > 0 else also
        if (m := E.szam(d.get(CONF_MIN_KW))) is not None and m > 0:
            return m
        if not d.get(CONF_SZABALYOZO) or (st := self.hass.states.get(d[CONF_SZABALYOZO])) is None:
            return None
        return szabalyozo_min_kw(egyseg=st.attributes.get("unit_of_measurement") or "", fazis=self._eszk_fazisszam(d),
                                 nevleges_kw=E.beall(d.get(CONF_KW), 0), lo=E.szam(st.attributes.get("min")))

    def _eszk_fazisszam(self, d: dict[str, Any]) -> int:
        """Hány fázison megy az eszköz (az áram ↔ teljesítmény váltáshoz): háromfázisú háznál a háromfázisú eszköz 3,
        az egy fázisra kötött 1; egyfázisú háznál 1."""
        if int(self.beall.get(CONF_FAZIS) or 1) != 3:
            return 1
        return 1 if ESZK_FAZIS.get(d.get(CONF_ESZK_FAZIS)) in (1, 2, 3) else 3

    async def _aram(self, eid: str, kw: float, mindenkepp: bool, d: dict[str, Any] | None = None) -> None:
        """A töltőáram vagy (1.1.0) általános szabályozó (number) beállítása a tervezett teljesítményhez – csak ha
        legalább egy lépésközzel (áramnál 1 A-rel) eltér, így nem kapcsolgat apró változásokra."""
        st = self.hass.states.get(eid)
        if st is None or st.state in ("unavailable", "unknown"):
            return
        lo, hi = st.attributes.get("min"), st.attributes.get("max")
        egys = (st.attributes.get("unit_of_measurement") or "").strip().lower()
        if d is None or egys in ("a", ""):  # töltőáram (A): a régi, egész amperes számítás
            fz = self._eszk_fazisszam(d) if d is not None else int(self.beall.get(CONF_FAZIS) or 1)
            if d is not None and (d.get(CONF_TIPUS) == "auto" or eid == d.get(CONF_ARAM)):
                lo = max(E.beall(lo, 0), AUTO_MIN_A)  # 1.7.0: autótöltőnél 6 A alá sosem (az entitás minimuma lehet 0)
            cel = aram_a(kw, fz, lo, hi)
            kuszob = 1.0
        else:
            lep = E.szam(st.attributes.get("step"))
            cel = szabalyozo_ertek(kw, egyseg=egys, fazis=self._eszk_fazisszam(d), nevleges_kw=E.beall(d.get(CONF_KW), 0),
                                   lo=E.szam(lo), hi=E.szam(hi), lepes=lep)
            kuszob = lep or (50.0 if egys == "w" else 0.05 if egys == "kw" else 1.0)
        try:
            eltér = abs(float(st.state) - cel) >= kuszob - 1e-9
        except (TypeError, ValueError):
            eltér = True
        if mindenkepp or eltér:
            await self.hass.services.async_call(eid.split(".")[0], "set_value", {"entity_id": eid, "value": cel}, blocking=True)

    async def napelem_szimulacio(self, p: dict[str, Any]) -> dict[str, Any]:
        """1.5.0: „mi lenne, ha…” napelem (és energiatároló) a házmérő elmúlt egy évének óránkénti fogyasztásával. A hely
        a HA beállításából (nem megy ki sehová); a fogyasztás 6 óráig, a tájolásonkénti termelés a fogyasztási évvel
        együtt gyorsítótárban."""
        eid = self.beall.get(CONF_HAZ)
        if not eid or (st := self.hass.states.get(eid)) is None:
            raise ValueError("nincs_hazmero")
        most = dt_util.utcnow()
        tz = dt_util.get_default_time_zone()
        gy = getattr(self, "_szim_fogy", None)
        if gy is None or gy["eid"] != eid or most - gy["ido"] > timedelta(hours=6):
            from homeassistant.components.recorder import get_instance, statistics  # noqa: PLC0415
            egys = (st.attributes.get("unit_of_measurement") or "").lower()
            szor = 0.001 if egys == "w" else 1000.0 if egys == "mw" else 1.0
            stat = await get_instance(self.hass).async_add_executor_job(
                lambda: statistics.statistics_during_period(self.hass, most - timedelta(days=366), most, {eid}, "hour", None, {"mean"}))
            pontok = []
            for x in stat.get(eid, []):
                t = x["start"]
                t = dt_util.utc_from_timestamp(t) if isinstance(t, (int, float)) else t
                if (v := E.szam(x.get("mean"))) is not None:
                    pontok.append((t, v * szor))
            if len(pontok) < 24 * 28:
                raise ValueError("keves_adat")
            idok, fogy, lef = await self.hass.async_add_executor_job(PV.fogyasztasi_ev, pontok, most, tz)
            gy = self._szim_fogy = {"eid": eid, "ido": most, "idok": idok, "fogy": fogy, "lef": lef, "pv": {}}
        szam = lambda k, alap, mn=0.0, mx=1e9: min(mx, max(mn, float(p[k]))) if p.get(k) is not None else alap  # noqa: E731
        export = p.get("export_kw")
        r = PV.Rendszer(kwp=szam("kwp", 4.0, 0.5, 50.0), irany=szam("irany", 0.0, -180.0, 180.0), doles=szam("doles", 35.0, 0.0, 90.0),
                        kelet_nyugat=bool(p.get("kelet_nyugat")), akku_kwh=szam("akku_kwh", 0.0, 0.0, 100.0),
                        export_kw=None if export is None else max(0.0, float(export)))
        arak = PV.Arak(rezsi=szam("rezsi_ar", PV.ALAP_REZSI_AR), piaci=szam("piaci_ar", PV.ALAP_PIACI_AR),
                       napi_keret=szam("napi_keret", PV.ALAP_NAPI_KERET, 0.0, 100.0), atveteli=szam("atveteli_ar", PV.ALAP_ATVETELI_AR))
        lat, lon = round(self.hass.config.latitude, 2), round(self.hass.config.longitude, 2)
        kulcs = tuple(PV.iranyok(r))
        if (pv := gy["pv"].get(kulcs)) is None:
            pv = gy["pv"][kulcs] = await self.hass.async_add_executor_job(PV.termeles_kwp, gy["idok"], lat, lon, tz, list(kulcs))
        ki = await self.hass.async_add_executor_job(partial(
            PV.teljes, gy["idok"], gy["fogy"], lat, lon, tz, r, arak, kwp_ar=szam("kwp_ar", PV.ALAP_KWP_AR),
            akku_ar=szam("akku_ar", PV.ALAP_AKKU_AR), tamogatas=szam("tamogatas", 0.0), aremelkedes=szam("aremelkedes", 0.0, -0.2, 0.3), pv=pv,
            inverter_ar_kwp=szam("inverter_ar_kwp", PV.ALAP_INVERTER_AR_KWP, 0.0, 1e6),
            akku_csere_arany=szam("akku_csere_szazalek", PV.ALAP_AKKU_CSERE_ARANY * 100, 0.0, 200.0) / 100,
            csere_ev=int(szam("csere_ev", PV.ALAP_CSERE_EV, 0.0, 30.0))))
        ki["alap"] = {"forras": eid, "nev": st.attributes.get("friendly_name") or eid, "tol": dt_util.as_local(gy["idok"][0]).isoformat(),
                      "ig": dt_util.as_local(gy["idok"][-1] + timedelta(hours=1)).isoformat(), "lefedettseg": round(gy["lef"], 3)}
        return ki

    def valasz(self) -> dict[str, Any]:
        """A `terv` szolgáltatás válasza: a teljes terv, negyedórákkal."""
        d = self.data or {}
        eszk = {}
        nevek: dict[str, str] = {}  # 0.4.6: azonos nevű eszközök (régi beállítás) nem írják felül egymást
        for sid, i in (d.get("eszkozok") or {}).items():
            nev, n = i["nev"], 2
            while nev in eszk:
                nev, n = f"{i['nev']} ({n})", n + 1
            nevek[sid] = nev
            t: Terv = i["terv"]
            eszk[nev] = {k: v for k, v in asdict(t).items() if k not in ("azon", "negyedek", "kw_negyed")} | {
                "tipus": i["tipus"], "igeny_kwh": i["igeny_kwh"], "soc": i["soc"],
                **{k: i[k] for k in ("homerseklet", "cel_c", "legionella_ciklus", "legionella_utoljara") if k in i},
                "hatarido": dt_util.as_local(i["hatarido"]).isoformat() if i["hatarido"] else None,
                "kezdes": dt_util.as_local(t.kezdes).isoformat() if t.kezdes else None,
                "vege": dt_util.as_local(t.vege).isoformat() if t.vege else None,
                "negyedek": [dt_util.as_local(x).strftime("%m-%d %H:%M") for x in t.negyedek], "kw_negyed": t.kw_negyed, "miert": i["miert"],
                **({"akku_mod": i["akku_mod"], "akku_miert": i["akku_miert"]} if "akku_mod" in i else {}),
                **({"kulso": i["kulso"]} if "kulso" in i else {}),
                **self.naplo_adat(sid),
            }
        return {"vezerles": {nevek[sid]: i.get("vezerles", False) for sid, i in (d.get("eszkozok") or {}).items()}, "korlat_kw": d.get("korlat_kw"), "haz_kw": d.get("haz_kw"),
                "tobblet_kw": d.get("tobblet_kw"), "arforras": d.get("forras"), "eszkozok": eszk,
                "allapot": d.get("diag"), "merleg": d.get("merleg"), "gazdasagossag": self.gazdasagossag()}
