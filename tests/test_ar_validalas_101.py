"""1.0.1: bemenetek ellenőrzése – ár, átvételi ár, beállítás, töltöttség, vízhőfok, képtelen mérés."""

import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hu_energia_utemezo"))
from motor import ervenyes as E  # noqa: E402


@pytest.mark.parametrize("x", ["nan", "inf", "-inf", float("nan"), math.inf, None, "", "abc", True, [1], {}])
def test_szam_ervenytelen(x):
    assert E.szam(x) is None and E.szam(x, 7.0) == 7.0


@pytest.mark.parametrize("x, v", [("1.5", 1.5), (2, 2.0), ("-3", -3.0), (0, 0.0), ("1e3", 1000.0)])
def test_szam_ervenyes(x, v):
    assert E.szam(x) == v


def test_negativ_ar_ervenyes_kepetlen_nem():
    assert E.tartomany(-12.5, E.AR_FT) == -12.5
    assert E.tartomany(1e6, E.AR_FT) is None and E.tartomany("nan", E.AR_FT) is None


def test_beall_regi_jelentes():
    assert E.beall(None, 80) == 80 and E.beall(0, 80) == 80 and E.beall("", 3) == 3
    assert E.beall("nan", 80) == 80 and E.beall("inf", 1) == 1 and E.beall(55, 80) == 55


pytest.importorskip("homeassistant")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from datetime import timedelta  # noqa: E402

from test_biztonsag_054 import ES, MOST, St, arak, frissit, koord  # noqa: E402


def k2(fo, es, allapot, **kw):
    k = koord(fo, es, allapot, **kw)
    k._hibak = {}
    return k


def _gorbe(arlista):
    t0 = MOST.replace(minute=0)
    return St("x", pontok=[{"t": (t0 + timedelta(minutes=15 * i)).isoformat(), "ar": a} for i, a in enumerate(arlista)])


def test_arak_nan_inf_kepetlen_kimarad_negativ_marad():
    ki, _ = k2({}, {}, {"sensor.ar": _gorbe([10, "nan", float("inf"), -5, 1e9, None, "x", 20])}).arak()
    assert [p.ar for p in ki] == [10.0, -5.0, None, 20.0]


def test_arak_azonos_negyed_egyszer():
    t = MOST.replace(minute=0).isoformat()
    ki, _ = k2({}, {}, {"sensor.ar": St("x", pontok=[{"t": t, "ar": 30}, {"t": t, "ar": 40}, {"t": t, "ar": None}])}).arak()
    assert [p.ar for p in ki] == [40.0]


def test_nan_aras_gorbe_nem_rontja_a_tervet():
    # a „nan” ár korábban a rendezést elrontotta: most egyszerűen kimarad, a legolcsóbb negyed a 10 Ft-os
    gorbe = _gorbe([50, "nan", 50, 10] + [50] * 30)
    d = frissit(k2({}, {"x": ES | {"teljesitmeny_kw": 2.0, "igeny_kwh": 0.5}}, {"sensor.ar": gorbe}))
    t = d["eszkozok"]["x"]["terv"]
    assert t.koltseg_ft == pytest.approx(5.0) and not t.most


def test_betap_ar_nan_nincs_ertek():
    allapot = {"sensor.ar": arak(), "sensor.t": St("0", betap_ar="nan", unit_of_measurement="kW")}
    d = frissit(k2({"tobblet": "sensor.t"}, {"x": ES}, allapot))
    assert d["tobblet_ar"] is None


@pytest.mark.parametrize("soc", ["120", "-5", "nan"])
def test_kepetlen_toltottseg_nem_szamit(soc):
    es = {"x": ES | {"tipus": "auto", "soc_entitas": "sensor.soc", "cel_soc": 80, "kapacitas_kwh": 50,
                     "igeny_kwh": None}}
    d = frissit(k2({}, es, {"sensor.ar": arak(), "sensor.soc": St(soc)}))
    assert d["eszkozok"]["x"]["soc"] is None


def test_kepetlen_hazmero_vak():
    # 900 MW: rossz mértékegység vagy szenzorhiba – nem szám, korlát mellett nem indít
    allapot = {"sensor.ar": arak(), "sensor.haz": St(900000, unit_of_measurement="kW")}
    d = frissit(k2({"amper": 32, "haz_teljesitmeny": "sensor.haz"}, {"x": ES}, allapot))
    assert "sensor.haz" in d["diag"]["vak"] and not d["eszkozok"]["x"]["terv"].most


def test_hibas_beallitas_alapertekkel_fut():
    fo = {"amper": 32, "tartalek_szazalek": "nan", "elavult_perc": "x", "pv_szorzo": "inf"}
    k = k2(fo, {"x": ES | {"teljesitmeny_kw": "nan"}}, {"sensor.ar": arak()})
    assert k.korlat_kw() == pytest.approx(7.36)
    frissit(k)
