"""Energia-ütemező – autótöltő, házi akku és átidőzíthető fogyasztók terve a Rezsikövető árgörbéjéből.

0.1: árnyéküzem. 0.2: eszközönként bekapcsolható valódi kapcsolás (Vezérlés), alapból ki.
0.4: az integráció hozza és betölti a „Ház és rezsi” irányítópult-kártyát (tervező, eszköz-űrlap)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import Event, HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
import voluptuous as vol
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .const import ALAPERTEK_AKKU, ALAPERTEK_ESZKOZ, ALAPERTEK_FO, DOMAIN, ESZKOZ, PLATFORMS
from .kartya import kartya_eltavolit, kartya_regisztral, kartya_ujra
from .koordinator import UtemezoKoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type UtemezoEntry = ConfigEntry[UtemezoKoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async def _terv(call: ServiceCall) -> ServiceResponse:
        ki = {}
        for entry in hass.config_entries.async_loaded_entries(DOMAIN):
            koord: UtemezoKoordinator = entry.runtime_data
            ki[entry.title] = koord.valasz()
        return {"utemezok": ki}

    hass.services.async_register(DOMAIN, "terv", _terv, supports_response=SupportsResponse.ONLY)

    async def _napelem(call: ServiceCall) -> ServiceResponse:
        """1.5.0: napelemes szimuláció az első betöltött ütemező házmérőjével."""
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="nincs_utemezo")
        try:
            return await entries[0].runtime_data.napelem_szimulacio(dict(call.data))
        except ValueError as err:
            kulcs = str(err) if str(err) in ("nincs_hazmero", "keves_adat") else "szimulacio_hiba"
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key=kulcs) from err

    szam = vol.Coerce(float)
    hass.services.async_register(DOMAIN, "napelem_szimulacio", _napelem, supports_response=SupportsResponse.ONLY,
                                 schema=vol.Schema({vol.Optional(k): szam for k in (
                                     "kwp", "irany", "doles", "akku_kwh", "export_kw", "rezsi_ar", "piaci_ar", "napi_keret",
                                     "atveteli_ar", "kwp_ar", "akku_ar", "tamogatas", "aremelkedes", "inverter_ar_kwp", "akku_csere_szazalek",
                                     "csere_ev")} | {vol.Optional("kelet_nyugat"): cv.boolean}))
    await kartya_regisztral(hass)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """1.0.0: az 1.0 előtti (1.1-es) bejegyzés beállításaiba kiírja az azóta bejött mezők alapértékét (a viselkedés nem
    változik – eddig is ezekkel futott –, de az űrlap és a diagnosztika már a tényleges értéket mutatja). Újabb
    változatról (visszalépés után) nem tölt be."""
    if entry.version > 1:
        return False
    if entry.minor_version < 2:
        r = {**entry.data, **entry.options}
        hass.config_entries.async_update_entry(entry, options={**entry.options, **{k: v for k, v in ALAPERTEK_FO.items() if k not in r}},
                                               minor_version=2)
        for sub in list(entry.subentries.values()):
            if sub.subentry_type != ESZKOZ:
                continue
            uj = {**ALAPERTEK_ESZKOZ, **(ALAPERTEK_AKKU if sub.data.get("tipus") == "akku" else {})}
            if hianyzo := {k: v for k, v in uj.items() if k not in sub.data}:
                hass.config_entries.async_update_subentry(entry, sub, data={**sub.data, **hianyzo})
    return True


async def async_setup_entry(hass: HomeAssistant, entry: UtemezoEntry) -> bool:
    koord = UtemezoKoordinator(hass, entry)
    await koord.betolt()
    await koord.async_config_entry_first_refresh()
    koord.figyel()
    entry.runtime_data = koord
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_ujratolt))
    await kartya_ujra(hass)  # eltávolítás utáni újrafelvételnél az erőforrás is visszajön
    # 0.5.1: a korábbi futások visszatöltése a háttérben (a recorder addigra fut; indításkor a HA elindulása után)
    entry.async_on_unload(inditaskor(hass, lambda: entry.async_create_background_task(
        hass, koord.visszatolt(), "ütemező futásnapló visszatöltése")))
    # 0.8.0: napszakos fogyasztási profil – induláskor és 6 óránként, a háttérben
    entry.async_on_unload(inditaskor(hass, lambda: entry.async_create_background_task(
        hass, koord.profil_frissit(), "ütemező fogyasztási profil")))

    async def _profil(_most: datetime) -> None:
        await koord.profil_frissit()

    entry.async_on_unload(async_track_time_interval(hass, _profil, timedelta(hours=6)))
    return True


def inditaskor(hass: HomeAssistant, fn: Callable[[], Any]) -> Callable[[], None]:
    """`fn` most (ha a HA már fut), vagy a HA elindulása után – mindig az eseményhurokban (0.5.2: a jelöletlen figyelő
    háttérszálon futott, ott a háttérfeladat nem indulhatott). Visszaadja a leiratkozót."""
    if hass.is_running:
        fn()
        return lambda: None

    @callback
    def _elindult(_esemeny: Event) -> None:
        fn()

    return hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _elindult)


async def _ujratolt(hass: HomeAssistant, entry: UtemezoEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_remove_entry(hass: HomeAssistant, entry: UtemezoEntry) -> None:
    """0.4.6: a mentett eszközállapot törlődik; ha ez volt az utolsó ütemező, a kártya Lovelace-erőforrása is megy (az
    oldalba töltött modul a következő újraindításig marad)."""
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()  # a mentett eszközállapot is megy
    if not [e for e in hass.config_entries.async_entries(DOMAIN) if e.entry_id != entry.entry_id]:
        await kartya_eltavolit(hass)


async def async_unload_entry(hass: HomeAssistant, entry: UtemezoEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        await entry.runtime_data.ment_most()
    return ok
