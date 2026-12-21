"""0.6.0: Diagnosztika letöltése (Beállítások → Eszközök és szolgáltatások → Energia-ütemező → ⋮ → Diagnosztika)."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import VERZIO


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    koord = entry.runtime_data
    d = koord.data or {}
    return {
        "verzio": VERZIO,
        "beallitas": {**entry.data, **entry.options},
        "eszkozok": {s.title: dict(s.data) for s in entry.subentries.values()},
        "allapot": d.get("diag"),
        "korlat_kw": d.get("korlat_kw"), "haz_kw": d.get("haz_kw"), "tobblet_kw": d.get("tobblet_kw"),
        "terv": koord.valasz(),
        "vezerles": dict(koord.vezerles), "azonnal": dict(koord.azonnal),
    }
