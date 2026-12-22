"""1.0.1: a bemenetek ellenőrzése – Home Assistant nélkül, tiszta függvények.

Minden szám, ami kívülről jön (mérő, árgörbe, előrejelzés, töltöttség, beállítás), ezen megy át: a „nan”, „inf”
szöveg a Pythonban számmá alakul, és tönkretenné a rendezést és a költségszámítást. A negatív ár érvényes (dinamikus
tarifán előfordul), ezért az árnál csak a nyilvánvalóan hibás nagyságrendet szűri.
"""

from __future__ import annotations

import math
from typing import Any

# Ésszerű tartományok: ezen kívül a mérés hibás (rossz mértékegység, szenzorhiba), nem számol vele
TELJESITMENY_KW = (-500.0, 500.0)  # ház, fázis, többlet, vétel (a negatív: visszatáplálás)
ARAM_A = (0.0, 1000.0)  # áramerősség nagysága (a kétirányú mérő előjelét elhagyja)
SOC = (0.0, 100.0)  # töltöttség, %
VIZ_C = (-30.0, 130.0)  # bojler vízhőfoka
AR_FT = (-10000.0, 10000.0)  # Ft/kWh – ennél nagyobb nagyságrend biztosan hibás adat
PV_KW = (0.0, 1000.0)  # előre jelzett termelés


def szam(x: Any, alap: float | None = None) -> float | None:
    """Véges szám, vagy `alap` (szöveg, None, nan, inf, logikai érték esetén)."""
    if isinstance(x, bool):
        return alap
    try:
        v = float(x)
    except (TypeError, ValueError, OverflowError):
        return alap
    return v if math.isfinite(v) else alap


def tartomany(x: Any, hatar: tuple[float, float]) -> float | None:
    """Véges szám a megadott tartományon belül, különben None."""
    v = szam(x)
    return v if v is not None and hatar[0] <= v <= hatar[1] else None


def beall(x: Any, alap: float) -> float:
    """Beállításból szám – a korábbi `float(x or alap)` jelentéssel (üres vagy 0: az alapérték), de a hibás érték
    (szöveg, nan, inf) sem dob kivételt: az alapérték lesz."""
    v = szam(x)
    return v if v else alap
