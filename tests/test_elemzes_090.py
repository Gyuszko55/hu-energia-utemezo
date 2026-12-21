"""0.9.0: megtakarítás a napi átlagárhoz képest, tervezett és tényleges költség, napi és havi összesítés."""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hu_energia_utemezo"))
from motor import naplo as N  # noqa: E402
from motor.terv import NEGYED, Ar  # noqa: E402
from motor.vegrehajt import Allapot  # noqa: E402

BP = ZoneInfo("Europe/Budapest")
T = datetime(2026, 12, 20, 1, 0, tzinfo=timezone.utc)  # helyi 02:00


def test_megtakaritas():
    f = N.Futas(T, T + timedelta(hours=1), 2.0, 2.0, 50.0, atlag_ar=40.0)
    assert f.megtakaritas == 30.0
    assert N.Futas(T, T, 1.0, ft=50.0, atlag_ar=40.0).megtakaritas == -10.0
    assert N.Futas(T, T, 1.0, ft=None, atlag_ar=40.0).megtakaritas is None


def test_mentes_visszatoltes():
    f = N.Futas(T, T + timedelta(hours=1), 2.0, 2.0, 50.0, "perc", "utemezo", 40.0, 48.0)
    d = f.adat()
    assert d["atlag_ar"] == 40.0 and d["terv_ft"] == 48.0 and d["megtakaritas_ft"] == 30.0
    assert N.Futas.betolt(d) == f
    regi = {k: v for k, v in d.items() if k not in ("atlag_ar", "terv_ft", "megtakaritas_ft")}
    assert N.Futas.betolt(regi).atlag_ar is None


def test_havonta_naponta():
    fl = [N.Futas(T, T + timedelta(hours=1), 2.0, ft=50.0, atlag_ar=40.0, terv_ft=48.0, inditotta="utemezo"),
          N.Futas(T + timedelta(days=1), T + timedelta(days=1, hours=1), 1.0, ft=60.0, atlag_ar=40.0, inditotta="kezi"),
          N.Futas(T + timedelta(days=1, hours=3), T + timedelta(days=1, hours=4), 1.0)]  # visszatöltött: ár nélkül
    h = N.havonta(fl, BP)
    assert h == [{"honap": "2026-12", "db": 3, "kwh": 4.0, "ft": None, "megtakaritas_ft": 10, "terv_ft": 48, "teny_ft": 50}]
    n = N.naponta(fl, BP)
    assert [x["nap"] for x in n] == ["2026-12-20", "2026-12-21"]
    assert n[0]["megtakaritas_ft"] == 30 and n[1]["megtakaritas_ft"] == -20 and n[1]["ft"] is None


def test_napi_atlag():
    t0 = datetime(2026, 12, 19, 23, 0, tzinfo=timezone.utc)  # helyi 12-20 00:00
    arak = [Ar(t0 + NEGYED * i, 30.0 + (i % 2) * 20) for i in range(96)]
    assert N.napi_atlag(arak, "2026-12-20", BP) == 40.0
    assert N.napi_atlag(arak[:40], "2026-12-20", BP) is None  # a nap felénél kevesebb
    assert N.napi_atlag(arak, "2026-12-21", BP) is None


def test_allapot_terv_ft_mentes():
    a = Allapot(terv_ft=12.5)
    assert Allapot.betolt(a.adat()).terv_ft == 12.5 and Allapot.betolt({}).terv_ft is None


# --- a koordinátor: naplózás a napi átlagárral és a tervezett költséggel ---

def test_koordinator_naploz():
    pytest.importorskip("homeassistant")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_biztonsag_054 import ES, koord  # noqa: PLC0415

    k = koord({}, {"x": ES}, {})
    k.allapot["x"] = Allapot(terv_ft=20.0)
    t0 = datetime(2026, 12, 19, 23, 0, tzinfo=timezone.utc)
    arak = [Ar(t0 + NEGYED * i, 40.0) for i in range(96)]
    kesz = {"tol": T, "ig": T + timedelta(hours=1), "kwh": 1.0, "ft": 25.0, "max_kw": 1.0, "sajat": True}
    with pytest.MonkeyPatch.context() as mp:
        from homeassistant.util import dt as dt_util  # noqa: PLC0415
        mp.setattr(dt_util, "get_default_time_zone", lambda: BP)
        k._naploz("x", kesz, arak)
    f = k.naplo["x"][-1]
    assert f.atlag_ar == 40.0 and f.terv_ft == 20.0 and f.megtakaritas == 15.0 and k.allapot["x"].terv_ft is None
    k.allapot["x"].terv_ft = 9.0
    k._naploz("x", kesz | {"sajat": False, "tol": T + timedelta(hours=2), "ig": T + timedelta(hours=3)}, arak)
    assert k.naplo["x"][-1].terv_ft is None and k.allapot["x"].terv_ft is None  # kézi futáshoz nem tartozik terv


def test_koordinator_honap_es_inditaskori_terv():
    pytest.importorskip("homeassistant")
    import asyncio  # noqa: PLC0415

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from homeassistant.util import dt as dt_util  # noqa: PLC0415
    from test_biztonsag_054 import ES, St, koord  # noqa: PLC0415

    from custom_components.hu_energia_utemezo.motor.terv import Terv  # noqa: PLC0415

    k = koord({}, {"x": ES | {"kapcsolo": "switch.x"}}, {"switch.x": St("off")}, vezerles={"x": True})
    k._hibak = {}
    most = dt_util.utcnow()
    k.naplo["x"] = [N.Futas(most - timedelta(minutes=90), most - timedelta(minutes=30), 1.0, ft=30.0, atlag_ar=40.0),
                    N.Futas(most - timedelta(days=40), most - timedelta(days=40), 5.0, ft=99.0, atlag_ar=10.0)]
    h = k.honap_adat("x")
    if (most - timedelta(minutes=90)).astimezone(dt_util.get_default_time_zone()).day == dt_util.now().day:
        assert h["db"] == 1 and h["ft_ismert"] == 30.0 and h["megtakaritas_ft"] == 10
    k.allapot["x"] = Allapot()
    asyncio.run(k._vegrehajt("x", {"nev": "x", "tipus": "fogyaszto"},
                             Terv("x", [most], most=True, ok="legolcsobb", koltseg_ft=17.5), most, 60.0, True))
    assert k.allapot["x"].sajat and k.allapot["x"].terv_ft == 17.5
