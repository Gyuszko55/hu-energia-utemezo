"""Közös alap: eszközönként egy HA-eszköz (alfiók), az ütemező maga is egy."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .koordinator import UtemezoKoordinator


class EszkozEntitas(CoordinatorEntity[UtemezoKoordinator]):
    _attr_has_entity_name = True

    def __init__(self, koord: UtemezoKoordinator, sid: str, kulcs: str) -> None:
        super().__init__(koord)
        self.sid = sid
        sub = koord.config_entry.subentries[sid]
        self._attr_translation_key = kulcs
        self._attr_unique_id = f"{koord.config_entry.entry_id}_{sid}_{kulcs}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, f"{koord.config_entry.entry_id}_{sid}")},
                                            name=sub.title, manufacturer="Energia-ütemező",
                                            model={"auto": "Autótöltő", "akku": "Energiatároló", "bojler": "Bojler (melegvíz)"}.get(
                                                sub.data.get("tipus"), "Átidőzíthető fogyasztó"),
                                            entry_type=DeviceEntryType.SERVICE)

    @property
    def i(self) -> dict[str, Any] | None:
        return ((self.coordinator.data or {}).get("eszkozok") or {}).get(self.sid)

    @property
    def available(self) -> bool:
        return super().available and self.i is not None


class UtemezoEntitas(CoordinatorEntity[UtemezoKoordinator]):
    _attr_has_entity_name = True

    def __init__(self, koord: UtemezoKoordinator, kulcs: str) -> None:
        super().__init__(koord)
        e = koord.config_entry
        self._attr_translation_key = kulcs
        self._attr_unique_id = f"{e.entry_id}_{kulcs}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, e.entry_id)}, name=e.title,
                                            manufacturer="Energia-ütemező", model="Ütemező",
                                            entry_type=DeviceEntryType.SERVICE)
