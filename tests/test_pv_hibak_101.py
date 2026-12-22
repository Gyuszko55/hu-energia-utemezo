"""1.0.1: a napelem-előrejelzés hibái – ismétlődő, átfedő, képtelen, lejárt, régen frissült."""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hu_energia_utemezo"))
from motor import elore as EL  # noqa: E402

T = datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc)


def _sc(*pontok):
    return {"detailedForecast": [{"period_start": t.isoformat(), "pv_estimate": v} for t, v in pontok]}


def test_azonos_idopont_atlag():
    p = EL.pv_pontok(_sc((T, 2.0), (T, 4.0), (T + timedelta(minutes=30), 1.0)))
    assert p == [(T, 3.0), (T + timedelta(minutes=30), 1.0)]


def test_kepetlen_es_nan_kimarad():
    p = EL.pv_pontok(_sc((T, "nan"), (T + timedelta(minutes=30), 5000), (T + timedelta(hours=1), -1)))
    assert p == [(T + timedelta(hours=1), 0.0)]
    assert EL.pv_pontok({"watts": {T.isoformat(): "inf", (T + timedelta(hours=1)).isoformat(): 2000}}) == \
        [(T + timedelta(hours=1), 2.0)]


def test_atfedo_pontok_egyszer_szamitanak():
    # 30 perces és 60 perces lépésű pontok keverve: minden negyed egyszer kap értéket, az időarány szerint
    p = EL.pv_pontok(_sc((T, 2.0), (T + timedelta(minutes=30), 4.0), (T + timedelta(minutes=30), 4.0),
                         (T + timedelta(hours=1), 0.0)))
    q = EL.pv_negyedek(p)
    assert q[T] == 2.0 and q[T + timedelta(minutes=45)] == 4.0 and len([x for x in q if x < T + timedelta(hours=1)]) == 4


@pytest.mark.parametrize("pontok, frissitve, v", [
    ([], None, "nincs"),
    ([(T - timedelta(hours=3), 1.0)], None, "lejart"),
    ([(T + timedelta(hours=3), 1.0)], T - timedelta(hours=40), "elavult"),
    ([(T + timedelta(hours=3), 1.0)], T - timedelta(hours=2), "ok"),
    ([(T - timedelta(minutes=30), 1.0)], None, "ok"),
])
def test_frissesseg(pontok, frissitve, v):
    assert EL.pv_friss(pontok, T, frissitve) == v


pytest.importorskip("homeassistant")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from types import SimpleNamespace  # noqa: E402

from homeassistant.util import dt as dt_util  # noqa: E402
from test_biztonsag_054 import ES, MOST, St, arak, frissit, koord  # noqa: E402


def _k(pv_state):
    k = koord({"pv_elorejelzes": "sensor.pv", "pv_szorzo": 100, "alap_kw": 0.5},
              {"x": ES | {"hatarido": "20:00:00"}}, {"sensor.ar": arak(), "sensor.pv": pv_state})
    k._hibak = {}
    return k


def test_koordinator_lejart_elorejelzes_nem_szamit():
    t0 = MOST.replace(minute=0)
    pv = St("1", detailedForecast=[{"period_start": (t0 - timedelta(hours=5)).isoformat(), "pv_estimate": 4.0}])
    d = frissit(_k(pv))
    assert d["diag"]["pv_elore"] == "lejart" and d["diag"]["pv_tobblet_kwh_24h"] == 0
    assert d["diag"]["allapot"] == "figyelmeztetes"


def test_koordinator_regen_frissult_elorejelzes_nem_szamit():
    t0 = MOST.replace(minute=0)
    pv = St("1", detailedForecast=[{"period_start": (t0 + timedelta(hours=2)).isoformat(), "pv_estimate": 4.0}])
    pv.last_updated = dt_util.as_utc(MOST) - timedelta(days=3)
    d = frissit(_k(pv))
    assert d["diag"]["pv_elore"] == "elavult" and d["diag"]["pv_tobblet_kwh_24h"] == 0


def test_koordinator_nem_elerheto_elorejelzes():
    d = frissit(_k(St("unavailable")))
    assert d["diag"]["pv_elore"] == "nincs"
