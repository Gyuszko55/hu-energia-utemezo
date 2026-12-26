"""Beállítás: az ütemező (árgörbe, többlet, házfogyasztás, kismegszakító) és alfiókként az eszközök."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry, ConfigFlow, ConfigFlowResult, ConfigSubentryFlow, OptionsFlow, SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector, EntitySelector, EntitySelectorConfig, NumberSelector, NumberSelectorConfig, NumberSelectorMode,
    SelectSelector, SelectSelectorConfig, SelectSelectorMode, TextSelector, TimeSelector,
)

from .const import (
    CONF_ALAP_KW, CONF_AMPER, CONF_ARGORBE, CONF_CEL_SOC, CONF_DARABOLHATO, CONF_FAZIS, CONF_HATARIDO, CONF_HAZ,
    CONF_ARAM, CONF_KAPACITAS, CONF_KAPCSOLO, CONF_MERES, CONF_KW, CONF_KWH, CONF_MIN_SOC, CONF_SOC, CONF_TIPUS, CONF_TOBBLET, DOMAIN, ESZKOZ,
    CONF_HOMERO, CONF_LITER, CONF_CEL_C, CONF_HISZT, CONF_LEGIO, CONF_LEGIO_C, CONF_COP,
    CONF_ESZK_FAZIS, CONF_HAZ_L, CONF_KOMFORT_C, CONF_VETEL, ESZK_FAZIS, TIPUSOK, CONF_ELAVULT, ELAVULT_PERC, CONF_HAZ_I, CONF_TARTALEK, CONF_OPTIMALIZAL, CONF_FONTOSSAG, CONF_PV_ELORE, CONF_PV_SZORZO, CONF_PROFIL, CONF_KOPAS, CONF_KORHATASFOK,
    CONF_SZABALYOZO, CONF_MIN_KW, CONF_KISUTO_KW, CONF_TOLT_HATASFOK, CONF_KISUT_HATASFOK, CONF_PV_TELJ, CONF_AKKU_TELJ,
    CONF_AKKU_TOLT_POZ, CONF_EGZAKT, CONF_RUGALMASSAG, RUGALMASSAG, CONF_INDITAS_FT, INDITAS_FT, CONF_KIMELO, CONF_TANULAS,
)


def _szam(lo: float, hi: float, lep: float, egys: str | None = None) -> NumberSelector:
    return NumberSelector(NumberSelectorConfig(min=lo, max=hi, step=lep, mode=NumberSelectorMode.BOX,
                                               **({"unit_of_measurement": egys} if egys else {})))


def _opc(kulcs: str, r: dict[str, Any]) -> vol.Optional:
    return vol.Optional(kulcs, description={"suggested_value": r[kulcs]} if r.get(kulcs) not in (None, "") else None)


def _fo_sema(r: dict[str, Any]) -> vol.Schema:
    return vol.Schema({
        vol.Required(CONF_ARGORBE, **({"default": r[CONF_ARGORBE]} if r.get(CONF_ARGORBE) else {})): EntitySelector(
            EntitySelectorConfig(domain="sensor", integration="hu_rezsi")),
        _opc(CONF_TOBBLET, r): EntitySelector(EntitySelectorConfig(domain="sensor", device_class="power")),
        _opc(CONF_HAZ, r): EntitySelector(EntitySelectorConfig(domain="sensor", device_class="power")),
        vol.Required(CONF_FAZIS, default=str(r.get(CONF_FAZIS, "1"))): SelectSelector(SelectSelectorConfig(
            options=["1", "3"], mode=SelectSelectorMode.LIST, translation_key="fazis")),
        vol.Required(CONF_AMPER, default=r.get(CONF_AMPER, 0)): _szam(0, 125, 1, "A"),
        vol.Required(CONF_ALAP_KW, default=r.get(CONF_ALAP_KW, 0.5)): _szam(0, 30, 0.1, "kW"),
        _opc(CONF_VETEL, r): EntitySelector(EntitySelectorConfig(domain="sensor", device_class="power")),
        **{_opc(k, r): EntitySelector(EntitySelectorConfig(domain="sensor", device_class="power")) for k in CONF_HAZ_L},
        **{_opc(k, r): EntitySelector(EntitySelectorConfig(domain="sensor", device_class="current")) for k in CONF_HAZ_I},
        vol.Required(CONF_TARTALEK, default=r.get(CONF_TARTALEK, 0)): _szam(0, 30, 1, "%"),
        vol.Required(CONF_ELAVULT, default=r.get(CONF_ELAVULT, ELAVULT_PERC)): _szam(0, 120, 1, "perc"),
        vol.Required(CONF_OPTIMALIZAL, default=r.get(CONF_OPTIMALIZAL, True)): BooleanSelector(),
        vol.Required(CONF_PROFIL, default=r.get(CONF_PROFIL, True)): BooleanSelector(),
        _opc(CONF_PV_ELORE, r): EntitySelector(EntitySelectorConfig(domain="sensor")),
        vol.Required(CONF_PV_SZORZO, default=r.get(CONF_PV_SZORZO, 80)): _szam(10, 100, 5, "%"),
        _opc(CONF_PV_TELJ, r): EntitySelector(EntitySelectorConfig(domain="sensor", device_class="power")),
        _opc(CONF_AKKU_TELJ, r): EntitySelector(EntitySelectorConfig(domain="sensor", device_class="power")),
        vol.Required(CONF_AKKU_TOLT_POZ, default=r.get(CONF_AKKU_TOLT_POZ, True)): BooleanSelector(),
        vol.Required(CONF_TANULAS, default=r.get(CONF_TANULAS, True)): BooleanSelector(),
        vol.Required(CONF_EGZAKT, default=r.get(CONF_EGZAKT, False)): BooleanSelector(),
    })


def _tisztit(adat: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in adat.items() if v not in (None, "")}


class UtemezoFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1
    MINOR_VERSION = 2  # 1.0.0: az új beállítások alapértékei kiírva (async_migrate_entry)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            nev = user_input.pop("nev", None) or "Energia-ütemező"
            return self.async_create_entry(title=nev, data=_tisztit(user_input))
        sema = vol.Schema({vol.Required("nev", default="Energia-ütemező"): TextSelector()}).extend(_fo_sema({}).schema)
        return self.async_show_form(step_id="user", data_schema=sema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return UtemezoOptions()

    @classmethod
    @callback
    def async_get_supported_subentry_types(cls, config_entry: ConfigEntry) -> dict[str, type[ConfigSubentryFlow]]:
        return {ESZKOZ: EszkozFlow}


class UtemezoOptions(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            # a kitörölt választható mező az opciókban üresen marad: a data-beli régit is felülírja
            return self.async_create_entry(data={CONF_TOBBLET: "", CONF_HAZ: "", CONF_VETEL: "", **dict.fromkeys(CONF_HAZ_L, ""), **dict.fromkeys(CONF_HAZ_I, ""), CONF_PV_ELORE: "",
                                                  CONF_PV_TELJ: "", CONF_AKKU_TELJ: ""}
                                           | _tisztit(user_input))
        r = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(step_id="init", data_schema=_fo_sema(r))


class EszkozFlow(ConfigSubentryFlow):
    """Egy ütemezett eszköz: előbb név és típus, aztán a típus mezői."""

    def __init__(self) -> None:
        super().__init__()
        self._nev = ""
        self._tipus = "auto"

    def _nev_hiba(self, nev: str) -> dict[str, str]:
        """0.4.6: két eszköz nem kaphatja ugyanazt a nevet (a `terv` válasza és a kártya név szerint keres)."""
        sajat = self._get_reconfigure_subentry().subentry_id if self.source == "reconfigure" else None
        if not nev:
            return {"nev": "nev_ures"}
        if any(s.title.strip().casefold() == nev.casefold() for sid, s in self._get_entry().subentries.items()
               if s.subentry_type == ESZKOZ and sid != sajat):
            return {"nev": "nev_foglalt"}
        return {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        hibak: dict[str, str] = {}
        if user_input is not None:
            nev = str(user_input["nev"]).strip()  # 0.4.6: a név eleji/végi szóköz nélkül
            if not (hibak := self._nev_hiba(nev)):
                self._nev, self._tipus = nev, user_input[CONF_TIPUS]
                return await self.async_step_reszletek()
        return self.async_show_form(step_id="user", errors=hibak, data_schema=vol.Schema({
            vol.Required("nev"): TextSelector(),
            vol.Required(CONF_TIPUS, default="auto"): SelectSelector(SelectSelectorConfig(
                options=list(TIPUSOK), mode=SelectSelectorMode.LIST, translation_key="tipus")),
        }))

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        regi = self._get_reconfigure_subentry()
        self._nev, self._tipus = regi.title, regi.data.get(CONF_TIPUS, "fogyaszto")
        return await self.async_step_reszletek()

    def _kapcsolo_hiba(self, adat: dict[str, Any]) -> dict[str, str]:
        """A töltőáram-number csak akkor lehet egyben a be/ki kapcsoló, ha 0-ra is állítható (különben nem áll le)."""
        kap, aram = adat.get(CONF_KAPCSOLO), adat.get(CONF_ARAM)
        if aram and (not kap or kap.split(".")[0] in ("number", "input_number")):
            return {CONF_ARAM: "aram_kapcsolo"}
        if adat.get(CONF_SZABALYOZO) and (not kap or kap.split(".")[0] in ("number", "input_number")):
            return {CONF_SZABALYOZO: "szabalyozo_kapcsolo"}
        if kap and kap.split(".")[0] in ("number", "input_number") and (st := self.hass.states.get(kap)) is not None:
            try:
                if float(st.attributes.get("min") or 0) > 0:
                    return {CONF_KAPCSOLO: "aram_min"}
            except (TypeError, ValueError):
                pass
        return {}

    async def async_step_reszletek(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        hibak: dict[str, str] = {}
        szerk = self.source == "reconfigure"
        r: dict[str, Any] = dict(self._get_reconfigure_subentry().data) if szerk else {}
        if user_input is not None:
            adat = {CONF_TIPUS: self._tipus} | _tisztit(user_input)
            nev = str(adat.pop("nev", self._nev)).strip()
            hibak.update(self._nev_hiba(nev) if szerk else {})
            soc_ok = all(adat.get(k) for k in ((CONF_HOMERO, CONF_LITER, CONF_CEL_C) if self._tipus == "bojler"
                                               else (CONF_SOC, CONF_KAPACITAS, CONF_CEL_SOC)))
            hibak.update(self._kapcsolo_hiba(adat))
            if adat.get(CONF_KOMFORT_C) and adat.get(CONF_CEL_C) and float(adat[CONF_KOMFORT_C]) >= float(adat[CONF_CEL_C]):
                hibak[CONF_KOMFORT_C] = "komfort"
            if not soc_ok and not adat.get(CONF_KWH):
                hibak["base"] = "nincs_igeny"
            elif not hibak:
                if szerk:
                    return self.async_update_and_abort(self._get_entry(), self._get_reconfigure_subentry(), title=nev, data=adat)
                return self.async_create_entry(title=nev, data=adat)
            r = adat
        t = self._tipus
        mezok: dict[Any, Any] = {}
        if szerk:
            mezok[vol.Required("nev", default=self._nev)] = TextSelector()
        mezok[vol.Required(CONF_KW, default=r.get(CONF_KW, {"auto": 7.4, "akku": 3.0}.get(t, 2.0)))] = _szam(0.1, 50, 0.1, "kW")
        if t in ("auto", "akku"):
            mezok[_opc(CONF_SOC, r)] = EntitySelector(EntitySelectorConfig(domain=["sensor", "input_number", "number"]))
            mezok[vol.Optional(CONF_KAPACITAS, default=r.get(CONF_KAPACITAS, 60 if t == "auto" else 10))] = _szam(1, 200, 0.5, "kWh")
            mezok[vol.Optional(CONF_CEL_SOC, default=r.get(CONF_CEL_SOC, 80 if t == "auto" else 100))] = _szam(10, 100, 5, "%")
        if t == "bojler":
            mezok[_opc(CONF_HOMERO, r)] = EntitySelector(EntitySelectorConfig(domain=["sensor", "input_number", "number"]))
            mezok[vol.Optional(CONF_LITER, default=r.get(CONF_LITER, 80))] = _szam(10, 1000, 5, "l")
            mezok[vol.Optional(CONF_CEL_C, default=r.get(CONF_CEL_C, 55))] = _szam(30, 75, 1, "°C")
            mezok[vol.Optional(CONF_HISZT, default=r.get(CONF_HISZT, 5))] = _szam(1, 20, 1, "°C")
            mezok[vol.Optional(CONF_LEGIO, default=r.get(CONF_LEGIO, True))] = BooleanSelector()
            mezok[vol.Optional(CONF_LEGIO_C, default=r.get(CONF_LEGIO_C, 65))] = _szam(55, 75, 1, "°C")
            mezok[vol.Optional(CONF_COP, default=r.get(CONF_COP, 1.0))] = _szam(1, 6, 0.1)
            mezok[_opc(CONF_KOMFORT_C, r)] = _szam(20, 70, 1, "°C")
        if t == "akku":
            mezok[vol.Optional(CONF_MIN_SOC, default=r.get(CONF_MIN_SOC, 10))] = _szam(0, 90, 5, "%")
            mezok[vol.Optional(CONF_KORHATASFOK, default=r.get(CONF_KORHATASFOK, 90))] = _szam(50, 100, 1, "%")
            mezok[vol.Optional(CONF_KOPAS, default=r.get(CONF_KOPAS, 20))] = _szam(0, 200, 1, "Ft/kWh")
            mezok[_opc(CONF_KISUTO_KW, r)] = _szam(0.1, 50, 0.1, "kW")
            mezok[_opc(CONF_TOLT_HATASFOK, r)] = _szam(50, 100, 1, "%")
            mezok[_opc(CONF_KISUT_HATASFOK, r)] = _szam(50, 100, 1, "%")
        mezok[_opc(CONF_KWH, r)] = _szam(0.1, 200, 0.1, "kWh")
        mezok[vol.Optional(CONF_HATARIDO, default=r.get(CONF_HATARIDO, "17:00:00" if t == "bojler" else "07:00:00"))] = TimeSelector()
        mezok[vol.Optional(CONF_DARABOLHATO, default=r.get(CONF_DARABOLHATO, t != "fogyaszto"))] = BooleanSelector()
        mezok[vol.Optional(CONF_FONTOSSAG, default=r.get(CONF_FONTOSSAG, 3))] = _szam(1, 5, 1)
        mezok[vol.Optional(CONF_RUGALMASSAG, default=r.get(CONF_RUGALMASSAG, "nagy"))] = SelectSelector(SelectSelectorConfig(
            options=list(RUGALMASSAG), mode=SelectSelectorMode.LIST, translation_key="rugalmassag"))
        if t != "fogyaszto" or r.get(CONF_DARABOLHATO):
            mezok[vol.Optional(CONF_INDITAS_FT, default=r.get(CONF_INDITAS_FT, INDITAS_FT.get(t, 0.0)))] = _szam(0, 100, 1, "Ft")
        mezok[_opc(CONF_KAPCSOLO, r)] = EntitySelector(EntitySelectorConfig(domain=["switch", "input_boolean", "number", "input_number", "button", "input_button"]))
        mezok[_opc(CONF_MERES, r)] = EntitySelector(EntitySelectorConfig(domain="sensor", device_class="power"))
        fo = {**self._get_entry().data, **self._get_entry().options}
        if str(fo.get(CONF_FAZIS, "1")) == "3":
            mezok[vol.Optional(CONF_ESZK_FAZIS, default=r.get(CONF_ESZK_FAZIS, "3f" if t == "auto" else "l1"))] = SelectSelector(
                SelectSelectorConfig(options=list(ESZK_FAZIS), mode=SelectSelectorMode.LIST, translation_key="eszkoz_fazis"))
        if t == "auto":
            mezok[_opc(CONF_ARAM, r)] = EntitySelector(EntitySelectorConfig(domain=["number", "input_number"]))
            mezok[vol.Optional(CONF_KIMELO, default=r.get(CONF_KIMELO, True))] = BooleanSelector()  # 1.7.0
        else:  # 1.1.0: általános teljesítményszabályozó
            mezok[_opc(CONF_SZABALYOZO, r)] = EntitySelector(EntitySelectorConfig(domain=["number", "input_number"]))
        mezok[_opc(CONF_MIN_KW, r)] = _szam(0.1, 50, 0.1, "kW")
        return self.async_show_form(step_id="reszletek", data_schema=vol.Schema(mezok), errors=hibak,
                                    description_placeholders={"nev": self._nev})
