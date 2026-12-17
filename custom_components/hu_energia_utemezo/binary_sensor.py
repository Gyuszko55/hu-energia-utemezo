"""Eszközönként „Most menne”: a terv szerint ebben a negyedórában menne. Árnyéküzem: nem kapcsol."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import ESZKOZ
from .entitas import EszkozEntitas


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    for sid, sub in entry.subentries.items():
        if sub.subentry_type == ESZKOZ:
            async_add_entities([MostMenne(entry.runtime_data, sid, "most_menne")], config_subentry_id=sid)


class MostMenne(EszkozEntitas, BinarySensorEntity):
    _attr_icon = "mdi:clock-check-outline"

    @property
    def is_on(self) -> bool:
        return self.i["terv"].most

    @property
    def extra_state_attributes(self) -> dict:
        return {"ok": self.i["terv"].ok, "arnyekuzem": not self.i.get("vezerles", False)}
