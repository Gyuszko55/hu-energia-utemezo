"""Eszközönként: következő indulás, tervezett költség, Miért?, (energiatárolónál) üzemmód; az ütemezőn: szabad teljesítmény."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import ESZKOZ
from .entitas import EszkozEntitas, UtemezoEntitas

AKKU_MODOK = ["toltes", "onfogyasztas", "tartas"]


def _tz(t: datetime | None) -> datetime | None:
    """Helyi, időzónás idő (a tervező UTC-ben számol; a jellemzők helyi időt mutatnak)."""
    if t is None:
        return None
    return dt_util.as_local(t if t.tzinfo is not None else t.replace(tzinfo=dt_util.get_default_time_zone()))


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    koord = entry.runtime_data
    async_add_entities([SzabadTeljesitmeny(koord, "szabad_teljesitmeny")] if koord.korlat_kw() else [])
    async_add_entities([Allapot(koord, "allapot"), HaviMegtakaritas(koord, "havi_megtakaritas"),
                        Energiamerleg(koord, "energiamerleg"), EvesMegtakaritas(koord, "eves_megtakaritas")])
    for sid, sub in entry.subentries.items():
        if sub.subentry_type != ESZKOZ:
            continue
        ent: list[SensorEntity] = [KovetkezoIndulas(koord, sid, "kovetkezo_indulas"),
                                   TervezettKoltseg(koord, sid, "tervezett_koltseg"), Miert(koord, sid, "miert"),
                                   HaviKoltseg(koord, sid, "havi_koltseg")]
        if sub.data.get("tipus") == "akku":
            ent.append(AkkuMod(koord, sid, "akku_mod"))
        async_add_entities(ent, config_subentry_id=sid)


class KovetkezoIndulas(EszkozEntitas, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self) -> datetime | None:
        return _tz(self.i["terv"].kezdes)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        t = self.i["terv"]
        return {"vege": (v.isoformat() if (v := _tz(t.vege)) else None), "ok": t.ok,
                "hatarido": (h.isoformat() if (h := _tz(self.i["hatarido"])) else None),
                "arnyekuzem": not self.i.get("vezerles", False)}


class TervezettKoltseg(EszkozEntitas, SensorEntity):
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = "Ft"
    _attr_suggested_display_precision = 0
    _unrecorded_attributes = frozenset({"negyedek"})

    @property
    def native_value(self) -> float | None:
        t = self.i["terv"]
        return t.koltseg_ft if t.negyedek else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        t, i = self.i["terv"], self.i
        meg = round(t.most_koltseg_ft - t.koltseg_ft, 1) if t.most_koltseg_ft is not None and t.negyedek else None
        return {"igeny_kwh": i["igeny_kwh"], "soc": i["soc"],
                **{k: i[k] for k in ("homerseklet", "cel_c", "legionella_ciklus") if k in i}, "atlag_ar": t.atlag_ar, "most_inditva_ft": t.most_koltseg_ft,
                "megtakaritas_ft": meg, "hiany_kwh": t.hiany_kwh,
                "negyedek": [_tz(x).strftime("%H:%M") for x in t.negyedek]}


class Miert(EszkozEntitas, SensorEntity):
    _attr_icon = "mdi:help-circle-outline"

    @property
    def native_value(self) -> str:
        return self.i["miert"][:255]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"ok": self.i["terv"].ok, "vezerles": self.i.get("vezerles", False), **(self.i.get("allapot") or {}),
                "kulso": self.i.get("kulso"), "utolso_futas": self.coordinator.naplo_adat(self.sid, 1)["utolso_futas"],
                **({"akku": self.i["akku_miert"]} if "akku_miert" in self.i else {})}


class AkkuMod(EszkozEntitas, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = AKKU_MODOK

    @property
    def native_value(self) -> str | None:
        return self.i.get("akku_mod")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"miert": self.i.get("akku_miert"), "arnyekuzem": not self.i.get("vezerles", False),
                **(self.i.get("akku_strategia") or {})}  # 1.2.0: küszöb, tervezett merítés, 24 órás töltöttség-előrejelzés


class SzabadTeljesitmeny(UtemezoEntitas, SensorEntity):
    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = "kW"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2

    @property
    def native_value(self) -> float | None:
        d = self.coordinator.data or {}
        if d.get("korlat_kw") is None or d.get("haz_kw") is None:
            return None
        return round(d["korlat_kw"] - d["haz_kw"], 2)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self.coordinator.data or {}
        return {"korlat_kw": d.get("korlat_kw"), "haz_kw": d.get("haz_kw")}


class Allapot(UtemezoEntitas, SensorEntity):
    """0.6.0: az ütemező egészsége – rendben | figyelmeztetes | hiba, a részletekkel (elavult mérő, túlterhelés,
    sikertelen vagy hibás kapcsolás, hiányzó árgörbe)."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["rendben", "figyelmeztetes", "hiba"]
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> str | None:
        return ((self.coordinator.data or {}).get("diag") or {}).get("allapot")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = dict(((self.coordinator.data or {}).get("diag") or {}))
        d.pop("allapot", None)
        return d


class Energiamerleg(UtemezoEntitas, SensorEntity):
    """1.1.0: egységes energiamérleg – az állapota a hálózati teljesítmény (+ vétel / − betáplálás), a jellemzői a
    napelem, az energiatároló (+ töltés / − merítés), a ház, ebből az ütemezett eszközök és az egyéb fogyasztás."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = "kW"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:scale-balance"

    @property
    def native_value(self) -> float | None:
        return ((self.coordinator.data or {}).get("merleg") or {}).get("halozat_kw")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return dict((self.coordinator.data or {}).get("merleg") or {})


class EvesMegtakaritas(UtemezoEntitas, SensorEntity):
    """1.4.0: idei megtakarítás összesen (minden eszköz, a napi átlagárhoz képest), a hosszú távú elemzéssel: idei,
    tavalyi, összes, az utolsó 12 hónap és eszközönként – a napló archívumával, így a régi futások sem vesznek el."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = "Ft"
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 0
    _attr_icon = "mdi:chart-timeline-variant-shimmer"

    @property
    def last_reset(self) -> datetime:
        return dt_util.start_of_local_day().replace(month=1, day=1)

    @property
    def native_value(self) -> float:
        return self.coordinator.gazdasagossag()["idei"]["megtakaritas_ft"] or 0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        k = self.coordinator
        g = k.gazdasagossag()
        g["eszkozok"] = {s.title: k.gazdasagossag(sid)["idei"] for sid, s in k.eszkozok().items()}
        return g


def _honap_eleje() -> datetime:
    return dt_util.start_of_local_day().replace(day=1)


class HaviKoltseg(EszkozEntitas, SensorEntity):
    """0.9.0: az eszköz e havi futásainak költsége (a futásnaplóból, az ismert árú futások), megtakarítással."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = "Ft"
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 0
    _unrecorded_attributes = frozenset({"napi"})

    @property
    def last_reset(self) -> datetime:
        return _honap_eleje()

    @property
    def native_value(self) -> float:
        return round(self.coordinator.honap_adat(self.sid)["ft_ismert"], 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        h = self.coordinator.honap_adat(self.sid)
        return {"kwh": h["kwh"], "futasok": h["db"], "megtakaritas_ft": h["megtakaritas_ft"],
                "tervezett_ft": h["terv_ft"], "tenyleges_ft": h["teny_ft"], "napi": h["napi"]}


class HaviMegtakaritas(UtemezoEntitas, SensorEntity):
    """0.9.0: e havi megtakarítás összesen – minden ismert árú futás a napja átlagárához képest."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = "Ft"
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 0
    _attr_icon = "mdi:piggy-bank-outline"

    @property
    def last_reset(self) -> datetime:
        return _honap_eleje()

    def _eszk(self) -> dict[str, dict[str, Any]]:
        k = self.coordinator
        return {s.title: k.honap_adat(sid) for sid, s in k.eszkozok().items()}

    @property
    def native_value(self) -> float:
        return round(sum(h["megtakaritas_ft"] or 0 for h in self._eszk().values()), 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        e = self._eszk()
        return {"eszkozok": {n: {"megtakaritas_ft": h["megtakaritas_ft"], "ft": h["ft_ismert"], "kwh": h["kwh"]} for n, h in e.items()},
                "koltseg_ft": round(sum(h["ft_ismert"] for h in e.values()), 1)}
