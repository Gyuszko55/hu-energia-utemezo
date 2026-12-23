"""1.5.0: napelemes „mi lenne, ha…” szimuláció – Home Assistant nélkül, tiszta függvények.

A termelést a ház saját óránkénti fogyasztásának időpontjaira számolja:
- napállás (NOAA-közelítés) a megadott földrajzi helyre,
- tiszta égboltos besugárzás (Haurwitz) napi felhőzöttségi szorzóval (helyfüggetlen, rögzített sorozat – az
  eredmény ismételhető), szórt/közvetlen bontás havi aránnyal, a panel síkjára vetítve (izotróp égbolt + talaj),
- havonta a beépített magyarországi táblázatra hangolva: déli tájolás, 35° dőlés mellett 1 kWp ennyi kWh-t ad
  havonta (a veszteségekkel együtt, ≈1275 kWh/kWp/év). Más tájolásnál a vetítés adja a különbséget.

Utána óránként: közvetlen saját felhasználás, energiatároló (töltés a többletből, merítés a hiányra, hatásfokkal),
visszatáplálás (korláttal), vételezés. A költség havi elszámolással: a vételezés a napi keret × napok
rezsicsökkentett sávig a kedvezményes, fölötte a piaci áron; a visszatáplálás az átvételi áron (bruttó elszámolás).
Becslés: a valós termelés évről évre ±10 %-kal eltérhet. 1.5.1: a megtérülés az inverter és az energiatároló
cseréjével (alapból 12 évente) számol.
"""

from __future__ import annotations

import calendar
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta, tzinfo
from typing import Any

# déli tájolás, 35° dőlés, 1 kWp, veszteségekkel (kWh/hó) – magyarországi átlag
HAVI_KWH_KWP: tuple[float, ...] = (45, 65, 105, 135, 155, 160, 170, 155, 120, 85, 45, 35)
SZORT_ARANY: tuple[float, ...] = (0.62, 0.56, 0.50, 0.45, 0.42, 0.40, 0.38, 0.40, 0.45, 0.52, 0.62, 0.66)
REF_IRANY, REF_DOLES = 0.0, 35.0
ALBEDO = 0.2
MINTA = (7.5, 22.5, 37.5, 52.5)  # perc: az órán belüli mintavételi pontok

ALAP_REZSI_AR = 36.386  # Ft/kWh, A1 rezsicsökkentett (bruttó)
ALAP_PIACI_AR = 70.104  # Ft/kWh, A1 keret fölött
ALAP_NAPI_KERET = 6.91  # kWh/nap (2523 kWh/év)
ALAP_ATVETELI_AR = 5.0  # Ft/kWh – a szolgáltatói ajánlat szerint átírandó
ALAP_KWP_AR = 380_000  # Ft/kWp, kivitelezéssel, inverterrel (becslés)
ALAP_AKKU_AR = 250_000  # Ft/kWh (becslés)
ALAP_DEGRADACIO = 0.005  # évi teljesítménycsökkenés
ALAP_INVERTER_AR_KWP = 75_000  # Ft/kWp – invertercsere (1.5.1)
ALAP_AKKU_CSERE_ARANY = 0.7  # a tárolócsere a mai ár ennyiszerese (1.5.1)
ALAP_CSERE_EV = 12  # évente: inverter és energiatároló cseréje (1.5.1); 0 = nincs
AKKU_HASZNOS = 0.9  # a névleges kapacitás használható része
AKKU_HATASFOK = 0.9  # oda-vissza


@dataclass
class Rendszer:
    kwp: float
    irany: float = 0.0  # fok: 0 = dél, −90 = kelet, +90 = nyugat
    doles: float = 35.0
    kelet_nyugat: bool = False  # fele kelet, fele nyugat (az irany ilyenkor nem számít)
    akku_kwh: float = 0.0
    akku_kw: float | None = None  # None: a kapacitás fele, legalább 2,5 kW
    export_kw: float | None = None  # None: nincs korlát; 0: nem táplálhat vissza


@dataclass
class Arak:
    rezsi: float = ALAP_REZSI_AR
    piaci: float = ALAP_PIACI_AR
    napi_keret: float = ALAP_NAPI_KERET
    atveteli: float = ALAP_ATVETELI_AR


@dataclass
class Eredmeny:
    termeles: float = 0.0
    fogyasztas: float = 0.0
    kozvetlen: float = 0.0  # azonnal elhasznált napelemes energia
    akkubol: float = 0.0  # a tárolóból a házba
    export: float = 0.0
    elvesz: float = 0.0  # a visszatáplálási korlát miatt el nem termelt
    vetel: float = 0.0
    havonta: list[dict[str, Any]] = field(default_factory=list)

    @property
    def sajat(self) -> float:
        return self.kozvetlen + self.akkubol

    def szotar(self) -> dict[str, Any]:
        k = lambda x: round(x, 1)  # noqa: E731
        return {"termeles_kwh": k(self.termeles), "fogyasztas_kwh": k(self.fogyasztas), "kozvetlen_kwh": k(self.kozvetlen),
                "akkubol_kwh": k(self.akkubol), "sajat_kwh": k(self.sajat), "export_kwh": k(self.export),
                "elvesz_kwh": k(self.elvesz), "vetel_kwh": k(self.vetel),
                "onfogyasztas": round(self.sajat / self.termeles, 3) if self.termeles > 0 else None,
                "onellatas": round(self.sajat / self.fogyasztas, 3) if self.fogyasztas > 0 else None}


# --- napállás és besugárzás ---------------------------------------------------------------------------------------

def nap_pozicio(t_utc: datetime, lat: float, lon: float) -> tuple[float, float]:
    """(cos zenitszög, azimut fokban északtól az óramutató szerint) – NOAA-közelítés, ±0,5°."""
    nap = t_utc.timetuple().tm_yday
    ora = t_utc.hour + t_utc.minute / 60 + t_utc.second / 3600
    g = 2 * math.pi / 365 * (nap - 1 + (ora - 12) / 24)
    ido_egy = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                        - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    dekl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    valodi = ora * 60 + ido_egy + 4 * lon
    ha = math.radians(valodi / 4 - 180)
    fi = math.radians(lat)
    cosz = math.sin(fi) * math.sin(dekl) + math.cos(fi) * math.cos(dekl) * math.cos(ha)
    cosz = max(-1.0, min(1.0, cosz))
    az = math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(fi) - math.tan(dekl) * math.cos(fi))) + 180
    return cosz, az % 360


def _tiszta_ghi(cosz: float) -> float:
    return 1098 * cosz * math.exp(-0.057 / cosz) if cosz > 0.01 else 0.0


def napi_szorzo(t_helyi: datetime) -> float:
    """A nap felhőzöttségi szorzója (0,1–1,6): rögzített, dátumból képzett álvéletlen sorozat – télen több borult nap.
    Csak az arányokhoz kell (a havi hangolás úgyis a táblázatra viszi az összeget): a tároló és az önfogyasztás így
    nem egy irreálisan egyenletes „átlagnappal” számol."""
    m = t_helyi.month
    rnd = random.Random(m * 100 + t_helyi.day)
    tel = m in (11, 12, 1, 2)
    x = rnd.betavariate(0.9, 1.1) if tel else rnd.betavariate(1.6, 0.8)
    return 0.1 + 1.5 * x


def sik_besugarzas(cosz: float, nap_az: float, ghi: float, szort: float, irany: float, doles: float) -> float:
    """A panel síkjára eső besugárzás (W/m²) – izotróp égbolt + talajról visszavert."""
    if ghi <= 0 or cosz <= 0.01:
        return 0.0
    b = math.radians(doles)
    panel_az = (180 + irany) % 360
    sinz = math.sqrt(max(0.0, 1 - cosz * cosz))
    cosi = cosz * math.cos(b) + sinz * math.sin(b) * math.cos(math.radians(nap_az - panel_az))
    kozvetlen_h = ghi * (1 - szort)
    nyalab = kozvetlen_h * max(0.0, cosi) / max(cosz, 0.087)
    return nyalab + ghi * szort * (1 + math.cos(b)) / 2 + ghi * ALBEDO * (1 - math.cos(b)) / 2


def termeles_kwp(idopontok: Sequence[datetime], lat: float, lon: float, tz: tzinfo,
                 iranyok: Sequence[tuple[float, float, float]]) -> list[float]:
    """1 kWp óránkénti termelése (kWh) az órák kezdő időpontjaira (UTC-s, időzónás datetime). `iranyok`:
    [(irány, dőlés, részarány)], a részarányok összege 1. Havonta a HAVI_KWH_KWP táblára hangolva (a hónap
    lefedett napjainak arányában)."""
    ref: list[float] = []
    sajat: list[float] = []
    for t in idopontok:
        helyi = t.astimezone(tz)
        sz = napi_szorzo(helyi)
        df = SZORT_ARANY[helyi.month - 1]
        r = s = 0.0
        for p in MINTA:
            cosz, az = nap_pozicio(t + timedelta(minutes=p), lat, lon)
            ghi = _tiszta_ghi(cosz) * sz
            if ghi <= 0:
                continue
            r += sik_besugarzas(cosz, az, ghi, df, REF_IRANY, REF_DOLES)
            s += sum(resz * sik_besugarzas(cosz, az, ghi, df, ir, dl) for ir, dl, resz in iranyok)
        ref.append(r / len(MINTA))
        sajat.append(s / len(MINTA))
    # havi hangolás: a ref (déli, 35°) havi összege = táblázat × lefedett napok aránya
    osszeg: dict[tuple[int, int], float] = {}
    napok: dict[tuple[int, int], set[int]] = {}
    for t, r in zip(idopontok, ref):
        h = t.astimezone(tz)
        kulcs = (h.year, h.month)
        osszeg[kulcs] = osszeg.get(kulcs, 0.0) + r
        napok.setdefault(kulcs, set()).add(h.day)
    szorzo = {}
    for kulcs, o in osszeg.items():
        ev, ho = kulcs
        cel = HAVI_KWH_KWP[ho - 1] * len(napok[kulcs]) / calendar.monthrange(ev, ho)[1]
        szorzo[kulcs] = cel / o if o > 0 else 0.0
    ki = []
    for t, s in zip(idopontok, sajat):
        h = t.astimezone(tz)
        ki.append(s * szorzo[(h.year, h.month)])
    return ki


def iranyok(r: Rendszer) -> list[tuple[float, float, float]]:
    if r.kelet_nyugat:
        return [(-90.0, r.doles, 0.5), (90.0, r.doles, 0.5)]
    return [(r.irany, r.doles, 1.0)]


# --- óránkénti energiamérleg ---------------------------------------------------------------------------------------

def szimulal(idopontok: Sequence[datetime], fogyasztas: Sequence[float], pv_kwp: Sequence[float], r: Rendszer,
             tz: tzinfo) -> Eredmeny:
    """Óránkénti mérleg; `fogyasztas` és `pv_kwp` kWh/óra, az `idopontok`-kal egy hosszú."""
    e = Eredmeny()
    kap = max(0.0, r.akku_kwh) * AKKU_HASZNOS
    akku_kw = r.akku_kw if r.akku_kw is not None else max(2.5, r.akku_kwh * 0.5)
    eta = math.sqrt(AKKU_HATASFOK)
    soc = 0.0
    havi: dict[tuple[int, int], dict[str, float]] = {}
    for t, l, p1 in zip(idopontok, fogyasztas, pv_kwp):
        pv = max(0.0, p1 * r.kwp)
        l = max(0.0, l)
        kozv = min(pv, l)
        tobb, hiany = pv - kozv, l - kozv
        tolt = kisut = 0.0
        if kap > 0:
            tolt = min(tobb, akku_kw, (kap - soc) / eta)
            soc += tolt * eta
            tobb -= tolt
            kisut = min(hiany, akku_kw, soc * eta)
            soc -= kisut / eta
            hiany -= kisut
        ex = tobb if r.export_kw is None else min(tobb, max(0.0, r.export_kw))
        e.termeles += pv - (tobb - ex)
        e.elvesz += tobb - ex
        e.fogyasztas += l
        e.kozvetlen += kozv
        e.akkubol += kisut
        e.export += ex
        e.vetel += hiany
        h = t.astimezone(tz)
        m = havi.setdefault((h.year, h.month), {"fogyasztas": 0.0, "termeles": 0.0, "sajat": 0.0, "vetel": 0.0, "export": 0.0, "napok": set()})
        m["fogyasztas"] += l
        m["termeles"] += pv - (tobb - ex)
        m["sajat"] += kozv + kisut
        m["vetel"] += hiany
        m["export"] += ex
        m["napok"].add(h.day)
    e.havonta = [{"ev": k[0], "honap": k[1], "napok": len(v.pop("napok")), **{x: round(y, 2) for x, y in v.items()}}
                 for k, v in sorted(havi.items())]
    return e


def koltseg(havonta: Sequence[dict[str, Any]], arak: Arak, kulcs: str = "vetel", export: bool = True) -> float:
    """Havi elszámolás: a vételezés a napi keret × (lefedett) napok sávig rezsiáron, fölötte piaci áron; mínusz a
    visszatáplálás az átvételi áron (bruttó elszámolás)."""
    ossz = 0.0
    for m in havonta:
        v = m[kulcs]
        sav = arak.napi_keret * m["napok"]
        ossz += min(v, sav) * arak.rezsi + max(0.0, v - sav) * arak.piaci
        if export:
            ossz -= m.get("export", 0.0) * arak.atveteli
    return ossz


def cserek(kwp: float, akku_kwh: float, akku_ar: float, inverter_ar_kwp: float = ALAP_INVERTER_AR_KWP,
           akku_csere_arany: float = ALAP_AKKU_CSERE_ARANY, csere_ev: int = ALAP_CSERE_EV, evek: int = 25) -> list[dict[str, Any]]:
    """1.5.1: a futamidő alatti cserék – az inverter és (ha van) az energiatároló `csere_ev` évente (a 12., 24. …
    évben); a tárolócsere a mai ár `akku_csere_arany`-szorosa (az árak csökkenését is beleértve). 0 év: nincs csere."""
    ki: list[dict[str, Any]] = []
    if csere_ev <= 0:
        return ki
    for ev in range(csere_ev, evek + 1, csere_ev):
        if kwp > 0 and inverter_ar_kwp > 0:
            ki.append({"ev": ev, "mi": "inverter", "ft": round(kwp * inverter_ar_kwp)})
        if akku_kwh > 0 and akku_ar > 0 and akku_csere_arany > 0:
            ki.append({"ev": ev, "mi": "energiatároló", "ft": round(akku_kwh * akku_ar * akku_csere_arany)})
    return ki


def megterules(evi_megtakaritas: float, beruhazas: float, degradacio: float = ALAP_DEGRADACIO,
               aremelkedes: float = 0.0, evek: int = 25, csere: Sequence[dict[str, Any]] = ()) -> dict[str, Any]:
    """Megtérülés: az évi megtakarítás a termeléssel együtt romlik, az árral együtt nő; a cserék (1.5.1) az adott év
    végén levonódnak. Megtérülés = az az időpont, ahonnan az egyenleg a futamidő végéig már nem megy nulla alá (egy
    későbbi csere visszaviheti a mínuszba). Kamat nélkül."""
    csere_ev: dict[int, float] = {}
    for c in csere:
        csere_ev[c["ev"]] = csere_ev.get(c["ev"], 0.0) + c["ft"]
    ossz = -beruhazas
    sor = []  # (év eleji egyenleg, évi megtakarítás, év végi egyenleg)
    for ev in range(1, evek + 1):
        s = evi_megtakaritas * (1 - degradacio) ** (ev - 1) * (1 + aremelkedes) ** (ev - 1)
        eleje = ossz
        ossz += s - csere_ev.get(ev, 0.0)
        sor.append((eleje, s, ossz))
    ev_megt: float | None = None
    if sor and sor[-1][2] >= 0:
        k = len(sor) - 1  # a legkorábbi év, amelytől minden év végi egyenleg ≥ 0
        while k > 0 and sor[k - 1][2] >= 0:
            k -= 1
        eleje, s, _ = sor[k]
        ev_megt = k if eleje >= 0 else k + ((-eleje) / s if s > 0 else 1.0)
        ev_megt = min(ev_megt, k + 1.0)
    egyenleg = {ev: round(sor[ev - 1][2]) for ev in (10, 20, 25) if ev <= len(sor)}
    return {"beruhazas": round(beruhazas), "ev": round(ev_megt, 1) if ev_megt is not None else None,
            "egyenleg_10": egyenleg.get(10), "egyenleg_20": egyenleg.get(20), "egyenleg_25": egyenleg.get(25),
            "cserek": list(csere), "csere_20": round(sum(c["ft"] for c in csere if c["ev"] <= 20))}


# --- fogyasztási év összeállítása ---------------------------------------------------------------------------------

def fogyasztasi_ev(pontok: Sequence[tuple[datetime, float]], vege: datetime, tz: tzinfo,
                   napok: int = 365) -> tuple[list[datetime], list[float], float]:
    """Az utolsó `napok` nap óránkénti fogyasztása (kWh) a (óra kezdete UTC, kWh) pontokból. A hiányzó órákat a
    meglévők azonos hónap+óra átlagával, ennek híján az azonos óra átlagával tölti. Visszaad: időpontok,
    fogyasztás, lefedettség (0–1)."""
    vege = vege.replace(minute=0, second=0, microsecond=0)
    kezdo = vege - timedelta(days=napok)
    meglevo = {t.replace(minute=0, second=0, microsecond=0): v for t, v in pontok if kezdo <= t < vege and v is not None and v >= 0}
    ho_ora: dict[tuple[int, int], list[float]] = {}
    ora: dict[int, list[float]] = {}
    for t, v in meglevo.items():
        h = t.astimezone(tz)
        ho_ora.setdefault((h.month, h.hour), []).append(v)
        ora.setdefault(h.hour, []).append(v)
    atl = lambda xs: sum(xs) / len(xs)  # noqa: E731
    idok, fogy = [], []
    t = kezdo
    while t < vege:
        if t in meglevo:
            v = meglevo[t]
        else:
            h = t.astimezone(tz)
            v = atl(ho_ora[(h.month, h.hour)]) if (h.month, h.hour) in ho_ora else atl(ora[h.hour]) if h.hour in ora else 0.0
        idok.append(t)
        fogy.append(v)
        t += timedelta(hours=1)
    return idok, fogy, (len(meglevo) / len(idok)) if idok else 0.0


# --- a teljes szimuláció ------------------------------------------------------------------------------------------

AKKU_VALTOZATOK = (0.0, 5.0, 10.0, 15.0)
KWP_VALTOZATOK = (2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0)


def teljes(idopontok: Sequence[datetime], fogyasztas: Sequence[float], lat: float, lon: float, tz: tzinfo,
           r: Rendszer, arak: Arak, kwp_ar: float = ALAP_KWP_AR, akku_ar: float = ALAP_AKKU_AR,
           tamogatas: float = 0.0, aremelkedes: float = 0.0, pv: Sequence[float] | None = None,
           inverter_ar_kwp: float = ALAP_INVERTER_AR_KWP, akku_csere_arany: float = ALAP_AKKU_CSERE_ARANY,
           csere_ev: int = ALAP_CSERE_EV) -> dict[str, Any]:
    """A felugró ablak minden adata: a választott rendszer, havi bontás, tároló- és méretváltozatok, megtérülés.
    `pv`: az 1 kWp-s termelés, ha már ki van számolva (a tájolás nem változott)."""
    if pv is None:
        pv = termeles_kwp(idopontok, lat, lon, tz, iranyok(r))
    alap_havi = szimulal(idopontok, fogyasztas, [0.0] * len(pv), Rendszer(kwp=0), tz).havonta
    alap_ft = koltseg(alap_havi, arak, "vetel", export=False)

    def egy(rr: Rendszer) -> dict[str, Any]:
        e = szimulal(idopontok, fogyasztas, pv, rr, tz)
        uj = koltseg(e.havonta, arak)
        megt = alap_ft - uj
        beruh = max(0.0, rr.kwp * kwp_ar + rr.akku_kwh * akku_ar - tamogatas)
        return {"kwp": rr.kwp, "akku_kwh": rr.akku_kwh, **e.szotar(), "koltseg_ft": round(uj), "megtakaritas_ft": round(megt),
                "export_bevetel_ft": round(e.export * arak.atveteli), "megterules": megterules(
                    megt, beruh, aremelkedes=aremelkedes,
                    csere=cserek(rr.kwp, rr.akku_kwh, akku_ar, inverter_ar_kwp, akku_csere_arany, csere_ev)),
                "_havonta": e.havonta}

    fo = egy(r)
    havonta = fo.pop("_havonta")
    akkuk = sorted({*AKKU_VALTOZATOK, round(r.akku_kwh, 1)})
    valt_akku = []
    for a in akkuk:
        x = fo if a == r.akku_kwh else egy(Rendszer(**{**r.__dict__, "akku_kwh": a, "akku_kw": None if a != r.akku_kwh else r.akku_kw}))
        x.pop("_havonta", None)
        valt_akku.append({k: x[k] for k in ("akku_kwh", "onellatas", "onfogyasztas", "megtakaritas_ft", "megterules")})
    valt_kwp = []
    for k in sorted({*KWP_VALTOZATOK, round(r.kwp, 1)}):
        x = fo if k == r.kwp else egy(Rendszer(**{**r.__dict__, "kwp": k}))
        x.pop("_havonta", None)
        valt_kwp.append({kk: x[kk] for kk in ("kwp", "termeles_kwh", "onellatas", "onfogyasztas", "megtakaritas_ft", "megterules")})
    return {"rendszer": {"kwp": r.kwp, "irany": r.irany, "doles": r.doles, "kelet_nyugat": r.kelet_nyugat,
                         "akku_kwh": r.akku_kwh, "export_kw": r.export_kw},
            "arak": {"rezsi": arak.rezsi, "piaci": arak.piaci, "napi_keret": arak.napi_keret, "atveteli": arak.atveteli,
                     "kwp_ar": kwp_ar, "akku_ar": akku_ar, "tamogatas": tamogatas, "aremelkedes": aremelkedes,
                     "inverter_ar_kwp": inverter_ar_kwp, "akku_csere_arany": akku_csere_arany, "csere_ev": csere_ev},
            "alap_koltseg_ft": round(alap_ft), "eredmeny": fo, "havonta": havonta,
            "akku_valtozatok": valt_akku, "kwp_valtozatok": valt_kwp,
            "fajlagos_kwh_kwp": round(sum(pv), 0)}
