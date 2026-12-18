"""A „Ház és rezsi” irányítópult-kártya (custom:haz-es-rezsi-kartya) kiszolgálása és betöltése.

Az integráció a saját frontend/ mappájából szolgálja ki (/hu_energia_utemezo/...), minden oldalon betölti, és
storage módú irányítópultnál Lovelace-erőforrásként is felveszi: a mobilalkalmazás HA-újraindítás után nem tölti újra
az oldalt, az irányítópult erőforrásait viszont igen. Új változatnál az erőforrás URL-jét frissíti."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

MAPPA = Path(__file__).parent / "frontend"
STATIC_URL = f"/{DOMAIN}"
KARTYA = "haz-es-rezsi-kartya.js"


async def kartya_regisztral(hass: HomeAssistant) -> None:
    """Egyszer, az integráció betöltésekor."""
    if hass.data.setdefault(DOMAIN, {}).get("kartya"):
        return
    hass.data[DOMAIN]["kartya"] = True
    await hass.http.async_register_static_paths([StaticPathConfig(STATIC_URL, str(MAPPA), cache_headers=False)])
    verzio = await hass.async_add_executor_job(lambda: (MAPPA / KARTYA).stat().st_mtime_ns)
    url = f"{STATIC_URL}/{KARTYA}?v={verzio}"
    hass.data[DOMAIN]["kartya_url"] = url
    frontend.add_extra_js_url(hass, url)

    async def _eroforras(_esemeny: Any = None) -> None:
        await _lovelace_eroforras(hass, url)

    if hass.is_running:
        hass.async_create_task(_eroforras())
    else:
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _eroforras)


async def kartya_ujra(hass: HomeAssistant) -> None:
    """0.4.6: ütemező felvételekor (futó HA mellett) az erőforrást újra felveszi, ha közben egy eltávolítás törölte."""
    url = hass.data.get(DOMAIN, {}).get("kartya_url")
    if url and hass.is_running:
        await _lovelace_eroforras(hass, url)


async def kartya_eltavolit(hass: HomeAssistant) -> None:
    """0.4.6: az utolsó ütemező eltávolításakor a kártya Lovelace-erőforrását is törli (storage módban)."""
    try:
        from homeassistant.components.lovelace.const import LOVELACE_DATA  # noqa: PLC0415

        lv = hass.data.get(LOVELACE_DATA)
        res = getattr(lv, "resources", None)
        if lv is None or getattr(lv, "resource_mode", "storage") != "storage" or not hasattr(res, "async_delete_item"):
            return
        await res.async_get_info()
        alap = f"{STATIC_URL}/{KARTYA}"
        for elem in list(res.async_items()):
            if str(elem.get("url", "")).split("?")[0] == alap:
                await res.async_delete_item(elem["id"])
    except Exception:  # noqa: BLE001 – az eltávolítást nem akadályozza
        _LOGGER.warning("A Ház és rezsi kártya Lovelace-erőforrása nem törölhető", exc_info=True)


async def _lovelace_eroforras(hass: HomeAssistant, url: str) -> None:
    """Felveszi, vagy új változatnál frissíti a kártya Lovelace-erőforrását (csak storage módban)."""
    try:
        from homeassistant.components.lovelace.const import LOVELACE_DATA  # noqa: PLC0415

        lv = hass.data.get(LOVELACE_DATA)
        res = getattr(lv, "resources", None)
        if lv is None or getattr(lv, "resource_mode", "storage") != "storage" or not hasattr(res, "async_create_item"):
            return  # YAML-módú erőforrások: marad a minden oldalon betöltött modul
        await res.async_get_info()
        alap = url.split("?")[0]
        for elem in res.async_items():
            if str(elem.get("url", "")).split("?")[0] == alap:
                if elem["url"] != url:
                    await res.async_update_item(elem["id"], {"res_type": "module", "url": url})
                return
        await res.async_create_item({"res_type": "module", "url": url})
    except Exception:  # noqa: BLE001 – az erőforrás hiánya nem akadályozza az integrációt
        _LOGGER.warning("A Ház és rezsi kártya Lovelace-erőforrása nem vehető fel", exc_info=True)
