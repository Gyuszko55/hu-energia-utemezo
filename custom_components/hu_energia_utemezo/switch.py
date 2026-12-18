"""Eszközönként „Azonnal”: felhasználói kényszer – a terv most, a korlátig indítaná. Újraindítás után megmarad."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import ESZKOZ
from .entitas import EszkozEntitas


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    for sid, sub in entry.subentries.items():
        if sub.subentry_type == ESZKOZ:
            async_add_entities([Azonnal(entry.runtime_data, sid, "azonnal"), Vezerles(entry.runtime_data, sid, "vezerles")],
                               config_subentry_id=sid)


class Azonnal(EszkozEntitas, SwitchEntity, RestoreEntity):
    _attr_icon = "mdi:lightning-bolt"

    @property
    def available(self) -> bool:
        return True

    @property
    def _tar(self) -> dict[str, bool]:
        return self.coordinator.azonnal

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # mindig beírja (ki is): a koordinátor ebből tudja, hogy az állapot már visszaállt – addig a `sajat` jelzőhöz
        # nem nyúl (különben indulás után a bekapcsolt eszközt kéziként kezelné, és nem kapcsolná ki)
        r = await self.async_get_last_state()
        self._tar[self.sid] = r is not None and r.state == "on"
        await self.coordinator.async_request_refresh()

    @property
    def is_on(self) -> bool:
        return self._tar.get(self.sid, False)

    async def _allit(self, ertek: bool) -> None:
        self._tar[self.sid] = ertek
        self.async_write_ha_state()
        await self.coordinator.async_refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._allit(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._allit(False)


class Vezerles(Azonnal):
    """0.2: valódi kapcsolás ennél az eszköznél (alapból ki: árnyéküzem). Csak beállított kapcsolónál van hatása."""

    _attr_icon = "mdi:robot"
    _attr_entity_category = EntityCategory.CONFIG

    @property
    def _tar(self) -> dict[str, bool]:
        return self.coordinator.vezerles
