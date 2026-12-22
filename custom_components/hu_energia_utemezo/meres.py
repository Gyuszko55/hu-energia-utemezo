"""1.1.0: a mérők olvasása (Home Assistant-állapotokból) – a koordinátorból kiemelve.

Minden érték az `ervenyes` ellenőrzésén megy át; a teljesítmény kW-ban, az áram amperben jön vissza, a képtelen érték
None (a koordinátor ezt a nem számot adó mérőhöz hasonlóan kezeli).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .motor import ervenyes as E


def _szam(hass: HomeAssistant, eid: str | None) -> float | None:
    if not eid or (s := hass.states.get(eid)) is None:
        return None
    return E.szam(s.state)  # 0.5.4/1.0.1: a „nan”, „inf” szöveg is számnak látszana


def _kw(hass: HomeAssistant, eid: str | None) -> float | None:
    v = _szam(hass, eid)
    if v is None:
        return None
    egys = (hass.states.get(eid).attributes.get("unit_of_measurement") or "").lower()
    v = v / 1000 if egys == "w" else v * 1000 if egys == "mw" else v
    return E.tartomany(v, E.TELJESITMENY_KW)  # 1.0.1: a képtelen érték (rossz mértékegység, szenzorhiba) nem számít


def _amper(hass: HomeAssistant, eid: str | None) -> float | None:
    """0.6.0: áramerősség amperben (A vagy mA)."""
    v = _szam(hass, eid)
    if v is None:
        return None
    egys = (hass.states.get(eid).attributes.get("unit_of_measurement") or "").lower()
    return E.tartomany(abs(v / 1000 if egys == "ma" else v), E.ARAM_A)  # 1.0.1: a kétirányú mérő előjele nem számít


def _kor_perc(s: Any, most: datetime) -> float | None:
    """0.5.4: hány perce jelentett utoljára a szenzor (last_reported: változatlan értéknél is frissül); None: nem tudni."""
    t = getattr(s, "last_reported", None) or getattr(s, "last_updated", None)
    if not isinstance(t, datetime):
        return None
    return (most - dt_util.as_utc(t)).total_seconds() / 60
