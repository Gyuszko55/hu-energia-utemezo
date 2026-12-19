"""Energia-ütemező – autótöltő, házi akku és átidőzíthető fogyasztók terve a Rezsikövető árgörbéjéből.

0.1: árnyéküzem. 0.2: eszközönként bekapcsolható valódi kapcsolás (Vezérlés), alapból ki.
0.4: az integráció hozza és betölti a „Ház és rezsi” irányítópult-kártyát (tervező, eszköz-űrlap)."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, PLATFORMS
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
    await kartya_regisztral(hass)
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
    if hass.is_running:
        entry.async_create_background_task(hass, koord.visszatolt(), "ütemező futásnapló visszatöltése")
    else:
        entry.async_on_unload(hass.bus.async_listen_once(
            EVENT_HOMEASSISTANT_STARTED,
            lambda _e: entry.async_create_background_task(hass, koord.visszatolt(), "ütemező futásnapló visszatöltése")))
    return True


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
