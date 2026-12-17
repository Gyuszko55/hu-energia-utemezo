"""Percenként (és az árgörbe változásakor) újratervez minden eszközt. Árnyéküzem: semmit nem kapcsol."""

from __future__ import annotations

import logging
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ALAP_KW, CONF_AMPER, CONF_ARGORBE, CONF_CEL_SOC, CONF_DARABOLHATO, CONF_FAZIS, CONF_HATARIDO, CONF_HAZ,
    CONF_KAPACITAS, CONF_KW, CONF_KWH, CONF_MIN_SOC, CONF_SOC, CONF_TIPUS, CONF_TOBBLET, DOMAIN, ESZKOZ, FRISSITES_MP,
    HATASFOK,
)
from .motor.terv import Ar, Eszkoz, Terv, akku_mod, igeny_kwh, indoklas, kovetkezo_hatarido, tervez

_LOGGER = logging.getLogger(__name__)
FESZULTSEG = 230
MIN_TOLTO_KW = 1.4  # autótöltő: 6 A × 230 V (IEC 61851) – ennél kisebb árammal nem tölt


def _szam(hass: HomeAssistant, eid: str | None) -> float | None:
    if not eid or (s := hass.states.get(eid)) is None:
        return None
    try:
        return float(s.state)
    except (TypeError, ValueError):
        return None


def _kw(hass: HomeAssistant, eid: str | None) -> float | None:
    v = _szam(hass, eid)
    if v is None:
        return None
    egys = (hass.states.get(eid).attributes.get("unit_of_measurement") or "").lower()
    return v / 1000 if egys == "w" else v * 1000 if egys == "mw" else v


def helyi(t: datetime) -> datetime:
    """Helyi idő, időzóna nélkül – a tervező így számol (negyedóra-határok, határidő)."""
    return dt_util.as_local(t).replace(tzinfo=None)


class UtemezoKoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=timedelta(seconds=FRISSITES_MP), config_entry=entry)
        self.azonnal: dict[str, bool] = {}

    @property
    def beall(self) -> dict[str, Any]:
        return {**self.config_entry.data, **self.config_entry.options}

    def eszkozok(self) -> dict[str, Any]:
        return {sid: s for sid, s in self.config_entry.subentries.items() if s.subentry_type == ESZKOZ}

    @callback
    def figyel(self) -> None:
        eid = [e for e in (self.beall.get(CONF_ARGORBE), self.beall.get(CONF_TOBBLET)) if e]
        if eid:
            self.config_entry.async_on_unload(async_track_state_change_event(
                self.hass, eid, lambda _e: self.hass.async_create_task(self.async_request_refresh())))

    def korlat_kw(self) -> float | None:
        amper = float(self.beall.get(CONF_AMPER) or 0)
        return round(int(self.beall.get(CONF_FAZIS) or 1) * amper * FESZULTSEG / 1000, 2) if amper > 0 else None

    def arak(self) -> tuple[list[Ar], str | None]:
        s = self.hass.states.get(self.beall.get(CONF_ARGORBE) or "")
        if s is None:
            return [], None
        ki = []
        for p in s.attributes.get("pontok") or []:
            try:
                t = dt_util.parse_datetime(p["t"])
                ki.append(Ar(helyi(t), None if p.get("ar") is None else float(p["ar"])))
            except (KeyError, TypeError, ValueError):
                continue
        return ki, s.attributes.get("forras")

    async def _async_update_data(self) -> dict[str, Any]:
        most = helyi(dt_util.now())
        arak, forras = self.arak()
        b = self.beall
        tobblet_kw = max(_kw(self.hass, b.get(CONF_TOBBLET)) or 0.0, 0.0)
        ts = self.hass.states.get(b.get(CONF_TOBBLET) or "")
        tobblet_ar = ts.attributes.get("betap_ar") if ts is not None else None
        haz_kw = _kw(self.hass, b.get(CONF_HAZ))
        korlat = self.korlat_kw()
        eszk: list[Eszkoz] = []
        info: dict[str, dict[str, Any]] = {}
        for sid, sub in self.eszkozok().items():
            d = sub.data
            tipus = d.get(CONF_TIPUS, "fogyaszto")
            soc = _szam(self.hass, d.get(CONF_SOC))
            hat = None
            if d.get(CONF_HATARIDO):
                o, p, *_ = (int(x) for x in str(d[CONF_HATARIDO]).split(":"))
                hat = kovetkezo_hatarido(most, o, p)
            igeny = igeny_kwh(tipus, soc=soc, cel_soc=d.get(CONF_CEL_SOC), kapacitas=d.get(CONF_KAPACITAS),
                              fix_kwh=d.get(CONF_KWH), hatasfok=HATASFOK.get(tipus, 1.0))
            info[sid] = {"nev": sub.title, "tipus": tipus, "soc": soc, "hatarido": hat, "igeny_kwh": igeny}
            if igeny is None:
                continue
            eszk.append(Eszkoz(sid, sub.title, tipus, float(d.get(CONF_KW) or 0), igeny, hatarido=hat,
                               darabolhato=bool(d.get(CONF_DARABOLHATO, tipus != "fogyaszto")),
                               azonnal=self.azonnal.get(sid, False),
                               min_kw=MIN_TOLTO_KW if tipus == "auto" else None))
        tervek = {t.azon: t for t in tervez(arak, most, eszk, korlat_kw=korlat, alap_kw=float(b.get(CONF_ALAP_KW) or 0),
                                             most_haz_kw=haz_kw, tobblet_kw=tobblet_kw,
                                             tobblet_ar=None if tobblet_ar is None else float(tobblet_ar))}
        ki: dict[str, Any] = {}
        for sid, i in info.items():
            terv = tervek.get(sid)
            if terv is None:
                terv = Terv(sid, ok="nincs_soc")
            i["terv"] = terv
            i["miert"] = (f"{i['nev']}: nincs töltöttség-adat és fix igény – nem tervez." if terv.ok == "nincs_soc"
                          else indoklas(terv, i["nev"], i["hatarido"]))
            if i["tipus"] == "akku":
                d = self.eszkozok()[sid].data
                i["akku_mod"], i["akku_miert"] = akku_mod(arak, most, i["soc"], float(d.get(CONF_MIN_SOC) or 0),
                                                          terv, tobblet_kw)
            ki[sid] = i
        return {"most": most, "forras": forras, "korlat_kw": korlat, "haz_kw": haz_kw, "tobblet_kw": tobblet_kw,
                "tobblet_ar": tobblet_ar, "eszkozok": ki, "van_ar": bool(arak)}

    def valasz(self) -> dict[str, Any]:
        """A `terv` szolgáltatás válasza: a teljes terv, negyedórákkal."""
        d = self.data or {}
        eszk = {}
        for i in (d.get("eszkozok") or {}).values():
            t: Terv = i["terv"]
            eszk[i["nev"]] = {k: v for k, v in asdict(t).items() if k not in ("azon", "negyedek", "kw_negyed")} | {
                "tipus": i["tipus"], "igeny_kwh": i["igeny_kwh"], "soc": i["soc"],
                "hatarido": i["hatarido"].isoformat() if i["hatarido"] else None,
                "kezdes": t.kezdes.isoformat() if t.kezdes else None, "vege": t.vege.isoformat() if t.vege else None,
                "negyedek": [x.strftime("%m-%d %H:%M") for x in t.negyedek], "kw_negyed": t.kw_negyed, "miert": i["miert"],
                **({"akku_mod": i["akku_mod"], "akku_miert": i["akku_miert"]} if "akku_mod" in i else {}),
            }
        return {"arnyekuzem": True, "korlat_kw": d.get("korlat_kw"), "haz_kw": d.get("haz_kw"),
                "tobblet_kw": d.get("tobblet_kw"), "arforras": d.get("forras"), "eszkozok": eszk}
