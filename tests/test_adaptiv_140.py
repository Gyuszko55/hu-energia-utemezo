"""1.4.0: tanulás az előrejelzés és a tény összevetéséből, napló-archívum, gazdaságossági elemzés."""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hu_energia_utemezo"))
from motor import naplo as N  # noqa: E402
from motor import osszevetes as O  # noqa: E402

UTC = timezone.utc


def F(nap, kwh, ft, atlag, ki="utemezo", terv=None):
    t = datetime(2026, 1, 1, 10, tzinfo=UTC) + timedelta(days=nap)
    return N.Futas(t, t + timedelta(hours=1), kwh, None, ft, "perc", ki, atlag, terv)


def test_honap_agg_es_kiir():
    fl = [F(0, 1.0, 30.0, 40.0), F(1, 2.0, 70.0, 40.0, "kezi"), F(40, 1.0, None, None)]
    h = N.honap_agg(fl, UTC)
    assert set(h) == {"2026-01", "2026-02"}
    x = N.agg_kiir(h["2026-01"])
    assert x["kwh"] == 3.0 and x["ft"] == 100 and x["atlag_ar"] == pytest.approx(33.3, abs=0.1)
    assert x["napi_atlag_ar"] == 40.0 and x["megtakaritas_ft"] == 20 and x["megtakaritas_szazalek"] == pytest.approx(16.7, abs=0.1)
    assert x["utemezo_szazalek"] == 33


def test_gazdasagossag_evek():
    fl = [F(0, 1.0, 30.0, 40.0), F(-30, 1.0, 35.0, 40.0), F(-400, 1.0, 20.0, 40.0)]
    g = N.gazdasagossag(N.honap_agg(fl, UTC), "2026-03")
    assert g["idei"]["megtakaritas_ft"] == 10 and g["tavalyi"]["megtakaritas_ft"] == 5 and g["osszes"]["megtakaritas_ft"] == 35
    assert g["kezdete"] == "2024-11" and len(g["honapok"]) == 3


def test_reszben_ismert_ar_nem_ad_teljes_koltseget():
    fl = [F(0, 1.0, 3.0, None)] + [F(i, 5.0, None, None) for i in range(1, 10)]
    x = N.agg_kiir(N.honap_agg(fl, UTC)["2026-01"])
    assert x["ft"] is None and x["ismert_ar_ft"] == 3 and x["ismert_ar_kwh"] == 1.0 and x["kwh"] == 46.0
    assert x["atlag_ar"] == 3.0  # az ismert árú részből


def test_ures_gazdasagossag():
    g = N.gazdasagossag({}, "2026-03")
    assert g["idei"]["db"] == 0 and g["idei"]["megtakaritas_ft"] is None and g["kezdete"] is None


pytest.importorskip("homeassistant")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_biztonsag_054 import ES, MOST, St, arak, frissit, koord  # noqa: E402
from homeassistant.util import dt as dt_util  # noqa: E402

MOST_U = dt_util.as_utc(MOST)


def _rek(ertek_e, ertek_t, orak, napok=7):
    rek = {}
    for d in range(1, napok + 1):
        for h in orak:
            rek[O.kulcs(MOST_U.replace(hour=h) - timedelta(days=d))] = [ertek_e, ertek_t]
    return rek


def test_archiv_megorzi_a_kieso_futasokat():
    k = koord({}, {"x": ES}, {"sensor.ar": arak()})
    regi = [F(i, 1.0, 30.0, 40.0) for i in range(5)]
    k.naplo = {"x": regi}
    k._naplo_ir("x", regi[2:] + [F(10, 1.0, 30.0, 40.0)])
    assert sum(x["db"] for x in k._archiv["x"].values()) == 2
    g = k.gazdasagossag("x")
    assert g["osszes"]["db"] == 6 and g["osszes"]["megtakaritas_ft"] == 60


def test_tanulas_pv_csak_csokkent():
    t0 = MOST.replace(minute=0)
    pv = {"detailedForecast": [{"period_start": (t0 + timedelta(hours=h)).isoformat(), "pv_estimate": 4.0} for h in range(1, 4)]}
    fo = {"pv_elorejelzes": "sensor.pvf", "pv_szorzo": 100, "alap_kw": 0.0}
    k = koord(fo, {"x": ES}, {"sensor.ar": arak(), "sensor.pvf": St("1", **pv)})
    k._ossz = {"pv": _rek(4.0, 2.0, range(24))}  # rendszeresen a fele termelt
    d = frissit(k)
    assert d["diag"]["tanulas"]["pv_szorzo"][13] == 0.5
    assert d["diag"]["pv_tobblet_kwh_24h"] == pytest.approx(6.0)  # 3 óra × 4 kW × 0,5
    k._ossz = {"pv": _rek(4.0, 6.0, range(24))}  # többet termelt: nem emeli 1 fölé
    d = frissit(k)
    assert d["diag"]["tanulas"]["pv_szorzo"][13] == 1.0 and d["diag"]["pv_tobblet_kwh_24h"] == pytest.approx(12.0)


def test_tanulas_profil_csak_emel_es_kikapcsolhato():
    k = koord({"alap_kw": 0.5}, {"x": ES}, {"sensor.ar": arak()})
    k._profil = {h: 1.0 for h in range(24)}
    k._ossz = {"alap": _rek(1.0, 1.3, range(24))}
    d = frissit(k)
    assert d["diag"]["tanulas"]["profil_szorzo"][13] == 1.3
    k._ossz = {"alap": _rek(1.0, 0.5, range(24))}  # kevesebbet fogyasztott: nem csökkenti
    d = frissit(k)
    assert d["diag"]["tanulas"]["profil_szorzo"][13] == 1.0
    k2 = koord({"alap_kw": 0.5, "tanulas": False}, {"x": ES}, {"sensor.ar": arak()})
    k2._profil = {h: 1.0 for h in range(24)}
    k2._ossz = {"alap": _rek(1.0, 1.3, range(24))}
    assert "tanulas" not in frissit(k2)["diag"]


def test_tanulas_keves_adatnal_nem():
    k = koord({}, {"x": ES}, {"sensor.ar": arak()})
    k._profil = {h: 1.0 for h in range(24)}
    k._ossz = {"alap": _rek(1.0, 1.3, range(24), napok=3)}
    assert "tanulas" not in frissit(k)["diag"]


def test_alap_osszevetes_nyers_profilt_rogzit():
    W = {"unit_of_measurement": "W"}
    k = koord({"haz_teljesitmeny": "sensor.haz"}, {"x": ES}, {"sensor.ar": arak(), "sensor.haz": St(800, **W)})
    k._profil = {h: 1.0 for h in range(24)}
    k._ossz = {"alap": _rek(1.0, 1.4, range(24))}
    frissit(k)
    jovo = [v for kk, v in k._ossz["alap"].items() if O.ora_kezdet(kk) > MOST_U]
    assert jovo and all(v[0] == pytest.approx(1.0) for v in jovo)  # nem a korrigált 1,4
