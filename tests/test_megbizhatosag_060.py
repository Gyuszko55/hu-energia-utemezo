"""0.6.0: árammérés, biztonsági tartalék, rövid túlterhelési csúcs, állapot (diagnosztika), kapcsolási hiba."""

import asyncio
import sys
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("homeassistant")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_biztonsag_054 import ES, MOST, MOST_U, St, arak, frissit, koord  # noqa: E402

from custom_components.hu_energia_utemezo import diagnostics as D  # noqa: E402
from custom_components.hu_energia_utemezo.motor.terv import Terv  # noqa: E402
from custom_components.hu_energia_utemezo.motor.vegrehajt import Allapot  # noqa: E402

W = {"unit_of_measurement": "W"}
A = {"unit_of_measurement": "A"}
NAGY = ES | {"teljesitmeny_kw": 3.0}


def k2(fo, es, allapot, **kw):
    k = koord(fo, es, allapot, **kw)
    k._hibak = {}
    return k


# --- árammérés ---

def test_egyfazis_aram_szigorubb_mint_a_teljesitmeny():
    # 32 A → 7,36 kW korlát; a teljesítménymérő 3 kW-ot mutat, de az áram 25 A (rossz cos φ): 5,75 kW foglalt
    fo = {"amper": 32, "haz_teljesitmeny": "sensor.haz", "haz_i1": "sensor.i"}
    allapot = {"sensor.ar": arak(), "sensor.haz": St(3000, **W), "sensor.i": St(25, **A)}
    d = frissit(k2(fo, {"x": NAGY}, allapot))
    assert d["haz_kw"] == pytest.approx(5.75) and not d["eszkozok"]["x"]["terv"].most
    allapot["sensor.i"] = St(13000, unit_of_measurement="mA")  # 13 A = 2,99 kW < 3 kW: a teljesítmény a nagyobb
    d = frissit(k2(fo, {"x": NAGY}, allapot))
    assert d["haz_kw"] == pytest.approx(3.0) and d["eszkozok"]["x"]["terv"].most


def test_haromfazis_arammal():
    fo = {"fazis": "3", "amper": 16, "haz_i1": "sensor.i1", "haz_i2": "sensor.i2", "haz_i3": "sensor.i3"}
    es = {"x": NAGY | {"eszkoz_fazis": "l1"}, "y": NAGY | {"eszkoz_fazis": "l2"}}
    allapot = {"sensor.ar": arak(), "sensor.i1": St(12, **A), "sensor.i2": St(2, **A), "sensor.i3": St(2, **A)}
    d = frissit(k2(fo, es, allapot))
    # L1: 16 A − 12 A = 4 A ≈ 0,92 kW szabad (3 kW nem fér); L2: 14 A ≈ 3,2 kW
    assert not d["eszkozok"]["x"]["terv"].most and d["eszkozok"]["y"]["terv"].most


def test_haromfazis_hianyzo_arammero_nem_indit():
    fo = {"fazis": "3", "amper": 16, "haz_i1": "sensor.i1", "haz_i2": "sensor.i2", "haz_i3": "sensor.i3"}
    allapot = {"sensor.ar": arak(), "sensor.i1": St(1, **A), "sensor.i2": St(1, **A), "sensor.i3": St("unavailable")}
    d = frissit(k2(fo, {"x": NAGY | {"eszkoz_fazis": "l1"}}, allapot))
    assert not d["eszkozok"]["x"]["terv"].most and "sensor.i3" in d["diag"]["vak"] and d["diag"]["allapot"] == "hiba"


# --- biztonsági tartalék ---

def test_tartalek_csokkenti_a_korlatot():
    fo = {"amper": 32, "haz_teljesitmeny": "sensor.haz", "tartalek_szazalek": 10}
    allapot = {"sensor.ar": arak(), "sensor.haz": St(3800, **W)}
    k = k2(fo, {"x": NAGY}, allapot)
    assert k.korlat_kw() == pytest.approx(6.62)
    assert not frissit(k)["eszkozok"]["x"]["terv"].most  # 6,62 − 3,8 = 2,82 < 3 kW
    assert frissit(k2(fo | {"tartalek_szazalek": 0}, {"x": NAGY}, allapot))["eszkozok"]["x"]["terv"].most


# --- rövid túlterhelési csúcs ---

def _menő(fo, allapot):
    k = k2(fo, {"x": NAGY | {"kapcsolo": "switch.x"}, "y": NAGY}, allapot, vezerles={"x": True, "y": False})
    k.allapot["x"] = Allapot(sajat=True, latta_be=True, valtas=MOST_U - timedelta(minutes=30), valtas_be=True)
    k._kw_most = {"x": 3.0}
    return k


def test_egyperces_tuske_nem_allitja_le_a_menot_de_ujat_nem_indit():
    fo = {"amper": 32, "haz_teljesitmeny": "sensor.haz"}
    allapot = {"sensor.ar": arak(), "sensor.haz": St(4000, **W), "switch.x": St("on")}
    k = _menő(fo, allapot)
    d = frissit(k)
    assert d["eszkozok"]["x"]["terv"].most and d["diag"]["allapot"] == "rendben"
    allapot["sensor.haz"] = St(8000, **W)  # vízforraló: 8 kW > 7,36 kW, de < 120 %
    d = frissit(k, MOST + timedelta(minutes=1))
    assert d["diag"]["tuske"] and not d["diag"]["tulterheles"]
    assert d["eszkozok"]["x"]["terv"].most  # a saját menő marad
    assert not d["eszkozok"]["y"]["terv"].most and "túlterhelési csúcs" in d["eszkozok"]["y"]["miert"]
    d = frissit(k, MOST + timedelta(minutes=2))  # tart: már valódi túlterhelés
    assert d["diag"]["tulterheles"] and not d["diag"]["tuske"] and d["diag"]["allapot"] == "hiba"
    assert not d["eszkozok"]["x"]["terv"].most


def test_nagy_tullepes_azonnal_szamit():
    fo = {"amper": 32, "haz_teljesitmeny": "sensor.haz"}
    allapot = {"sensor.ar": arak(), "sensor.haz": St(4000, **W), "switch.x": St("on")}
    k = _menő(fo, allapot)
    frissit(k)
    allapot["sensor.haz"] = St(9500, **W)  # 129 %
    d = frissit(k, MOST + timedelta(minutes=1))
    assert d["diag"]["tulterheles"] and not d["eszkozok"]["x"]["terv"].most


def test_tuske_utan_visszaall():
    fo = {"amper": 32, "haz_teljesitmeny": "sensor.haz"}
    allapot = {"sensor.ar": arak(), "sensor.haz": St(2000, **W), "switch.x": St("on")}
    k = _menő(fo, allapot)
    frissit(k)
    allapot["sensor.haz"] = St(8000, **W)
    frissit(k, MOST + timedelta(minutes=1))
    allapot["sensor.haz"] = St(2000, **W)
    d = frissit(k, MOST + timedelta(minutes=2))
    assert not d["diag"]["tuske"] and not d["diag"]["tulterheles"] and d["eszkozok"]["y"]["terv"].most


# --- állapot, kapcsolási hiba ---

def test_allapot_figyelmeztetes_arorbe_nelkul():
    d = frissit(k2({}, {"x": ES}, {}))
    assert d["diag"]["allapot"] == "figyelmeztetes" and not d["diag"]["van_ar"]


def test_kapcsolasi_hiba_rogzul_es_torlodik():
    allapot = {"switch.x": St("off")}
    k = k2({}, {"x": ES | {"kapcsolo": "switch.x"}}, allapot, vezerles={"x": True})
    k.allapot["x"] = Allapot()

    async def rossz(*_a, **_k):
        raise RuntimeError("nem válaszol")

    jo = k.hass.services.async_call
    k.hass.services.async_call = rossz
    i = {"nev": "x", "tipus": "fogyaszto"}
    asyncio.run(k._vegrehajt("x", i, Terv("x", [MOST_U], most=True, ok="legolcsobb"), MOST_U, 60.0, True))
    assert k._hibak["x"]["uzenet"] == "nem válaszol" and k._hibak["x"]["parancs"] == "be"
    k.hass.services.async_call = jo
    k.allapot["x"] = Allapot()
    asyncio.run(k._vegrehajt("x", i, Terv("x", [MOST_U], most=True, ok="legolcsobb"), MOST_U, 60.0, True))
    assert "x" not in k._hibak


def test_allapot_hiba_kapcsolasi_hibanal():
    allapot = {"sensor.ar": arak()}
    k = k2({}, {"x": ES}, allapot)
    k._hibak = {"x": {"uzenet": "hiba"}}
    d = frissit(k)
    assert d["diag"]["allapot"] == "hiba" and d["diag"]["kapcsolasi_hiba"] == {"x": {"uzenet": "hiba"}}
    assert d["eszkozok"]["x"]["hiba"] == {"uzenet": "hiba"}


def test_diagnosztika():
    allapot = {"sensor.ar": arak()}
    k = k2({}, {"x": ES}, allapot)
    k.data = frissit(k)
    k.valasz = lambda: {"x": 1}
    entry = SimpleNamespace(runtime_data=k, data={"argorbe": "sensor.ar"}, options={"amper": 32},
                            subentries={"s": SimpleNamespace(title="x", data={"tipus": "fogyaszto"})})
    d = asyncio.run(D.async_get_config_entry_diagnostics(None, entry))
    assert d["beallitas"] == {"argorbe": "sensor.ar", "amper": 32} and d["eszkozok"] == {"x": {"tipus": "fogyaszto"}}
    assert d["allapot"]["allapot"] == "rendben" and d["terv"] == {"x": 1}


# --- 0.7.0: a koordinátor átadja a fontosságot, és az összevetés a diagnosztikába kerül ---

def test_koordinator_fontossag_es_optimalizalas():
    fo = {"amper": 16, "haz_teljesitmeny": "sensor.haz"}  # 3,68 kW: egyszerre csak egy 3 kW-os fér el
    es = {"a": NAGY | {"fontossag": 5, "hatarido": "12:15:00"}, "b": NAGY | {"fontossag": 1, "hatarido": "12:15:00"}}
    allapot = {"sensor.ar": arak(), "sensor.haz": St(0, **W)}
    d = frissit(k2(fo, es, allapot))
    assert d["eszkozok"]["b"]["terv"].most and not d["eszkozok"]["a"]["terv"].most
    assert d["diag"]["optimalizalas"]["proba"] >= 2
    d = frissit(k2(fo | {"optimalizalas": False}, es, allapot))
    assert d["diag"]["optimalizalas"]["proba"] == 1 and d["eszkozok"]["b"]["terv"].most
