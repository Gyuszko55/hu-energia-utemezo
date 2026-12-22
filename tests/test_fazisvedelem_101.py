"""1.0.1: fázisonkénti túlterhelés – a házmérő mellett is a fázisok is számítanak."""

import sys
from datetime import timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hu_energia_utemezo"))
from motor.korlat import terheles_arany  # noqa: E402


def test_audit_pelda_l1_tulterhelt_osszesen_nem():
    # 3 × 16 A: L1 18 A, L2 8 A, L3 8 A – összesen 34 A < 48 A, de L1 > 16 A
    kw = lambda a: a * 230 / 1000  # noqa: E731
    arany = terheles_arany(kw(34), kw(48), [kw(18), kw(8), kw(8)], kw(16))
    assert arany == pytest.approx(18 / 16)


@pytest.mark.parametrize("haz, korlat, f, fk, v", [
    (5.0, 10.0, [], None, 0.5),
    (None, 10.0, [1.0, 4.0, 2.0], 3.68, 4.0 / 3.68),
    (None, None, [], None, 0.0),
    (12.0, 10.0, [1.0, 1.0, 1.0], 3.68, 1.2),
    (1.0, 10.0, [None, 4.0, None], 3.68, 4.0 / 3.68),
])
def test_terheles_arany(haz, korlat, f, fk, v):
    assert terheles_arany(haz, korlat, f, fk) == pytest.approx(v)


pytest.importorskip("homeassistant")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_biztonsag_054 import ES, MOST, MOST_U, St, arak, frissit, koord  # noqa: E402

from custom_components.hu_energia_utemezo.motor.vegrehajt import Allapot  # noqa: E402

W = {"unit_of_measurement": "W"}
FO = {"fazis": "3", "amper": 16, "haz_teljesitmeny": "sensor.haz",
      "haz_l1": "sensor.l1", "haz_l2": "sensor.l2", "haz_l3": "sensor.l3"}


def _allapot(l1):
    return {"sensor.ar": arak(), "sensor.haz": St(l1 + 2000, **W), "sensor.l1": St(l1, **W),
            "sensor.l2": St(1000, **W), "sensor.l3": St(1000, **W), "switch.x": St("on")}


def _k(allapot):
    k = koord(FO, {"x": ES | {"teljesitmeny_kw": 2.0, "eszkoz_fazis": "l1", "kapcsolo": "switch.x"}}, allapot,
              vezerles={"x": True})
    k._hibak = {}
    k.allapot["x"] = Allapot(sajat=True, latta_be=True, valtas=MOST_U - timedelta(minutes=30), valtas_be=True)
    k._kw_most = {"x": 2.0}
    return k


def test_fazis_tulterheles_hazmero_mellett_is_latszik():
    # L1 4,6 kW (20 A) > 3,68 kW; a ház összesen 6,6 kW < 11,04 kW – korábban „rendben” lett volna
    allapot = _allapot(4600)
    k = _k(allapot)
    d = frissit(k)  # első perc: > 120 %, nem tüske
    assert d["diag"]["terheles_arany"] == pytest.approx(4.6 / 3.68, abs=1e-3)
    assert d["diag"]["tulterheles"] and d["diag"]["allapot"] == "hiba"


def test_fazis_tuske_elso_percben_tures():
    allapot = _allapot(1500)
    k = _k(allapot)
    frissit(k)
    allapot["sensor.l1"] = St(4000, **W)  # 108 %: tüske
    allapot["sensor.haz"] = St(6000, **W)
    d = frissit(k, MOST + timedelta(minutes=1))
    assert d["diag"]["tuske"] and not d["diag"]["tulterheles"]
    d = frissit(k, MOST + timedelta(minutes=2))  # tart: valódi túlterhelés
    assert d["diag"]["tulterheles"] and not d["diag"]["tuske"]


def test_fazis_tulterhelesnel_a_sajat_eszkoz_visszavesz():
    # L1 a saját 2 kW-tal együtt 5 kW: nélküle 3 kW, a 2 kW-os eszköz nem fér vissza (0,68 kW szabad)
    k = _k(_allapot(5000))
    frissit(k)
    d = frissit(k, MOST + timedelta(minutes=1))
    assert not d["eszkozok"]["x"]["terv"].most
