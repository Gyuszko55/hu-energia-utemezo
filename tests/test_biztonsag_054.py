"""0.5.4: biztonsági javítások – NaN/végtelen mérés, elavult fő mérő, ismeretlen kapcsolóállapot, árváltás a futás
költségében (Home Assistant kell hozzá; anélkül kihagyva)."""

import asyncio
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

pytest.importorskip("homeassistant")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from homeassistant.util import dt as dt_util  # noqa: E402

from custom_components.hu_energia_utemezo import koordinator as K  # noqa: E402
from custom_components.hu_energia_utemezo.motor.terv import Ar, Terv  # noqa: E402
from custom_components.hu_energia_utemezo.motor.vegrehajt import Allapot  # noqa: E402

MOST = datetime(2026, 12, 17, 12, 0, tzinfo=dt_util.get_default_time_zone())
MOST_U = dt_util.as_utc(MOST)


def St(state, perce=None, **attr):
    s = SimpleNamespace(state=str(state), attributes=attr)
    if perce is not None:
        s.last_reported = MOST_U - timedelta(minutes=perce)
    return s


def koord(fo, eszkozok, allapotok, vezerles=None):
    k = object.__new__(K.UtemezoKoordinator)
    hivasok = []

    async def hiv(dom, szolg, adat, blocking=False):
        hivasok.append((dom, szolg, adat.get("entity_id")))

    k.hass = SimpleNamespace(states=SimpleNamespace(get=lambda e: allapotok.get(e)), services=SimpleNamespace(async_call=hiv))
    k.hivasok = hivasok
    subs = {sid: SimpleNamespace(subentry_type="eszkoz", data=d, title=sid) for sid, d in eszkozok.items()}
    k.config_entry = SimpleNamespace(subentries=subs, data={"argorbe": "sensor.ar"} | fo, options={})
    k.allapot, k.azonnal, k.vezerles = {}, {}, vezerles or {sid: False for sid in eszkozok}
    k._kw_most, k._figyelmeztetve, k._sikertelen, k._utolso, k._elavult = {}, set(), set(), None, set()
    k._hibak = {}
    k.naplo, k._visszatoltve = {}, {}
    k._tar = SimpleNamespace(async_delay_save=lambda *_: None)
    return k


def arak(n=40):
    t0 = MOST.replace(minute=0)
    return St("x", pontok=[{"t": (t0 + timedelta(minutes=15 * i)).isoformat(), "ar": 50.0} for i in range(n)])


def frissit(k, most=MOST):
    with patch.object(K.dt_util, "utcnow", return_value=dt_util.as_utc(most)):
        return asyncio.run(k._async_update_data())


ES = {"teljesitmeny_kw": 2.0, "igeny_kwh": 0.5, "hatarido": "20:00:00", "darabolhato": True, "tipus": "fogyaszto"}
FO = {"amper": 32, "haz_teljesitmeny": "sensor.haz"}


# --- NaN, végtelen ---

@pytest.mark.parametrize("ertek", ["nan", "NaN", "inf", "-inf", "Infinity"])
def test_nan_es_vegtelen_nem_szam(ertek):
    h = SimpleNamespace(states=SimpleNamespace(get=lambda e: St(ertek, unit_of_measurement="W")))
    assert K._szam(h, "sensor.x") is None and K._kw(h, "sensor.x") is None


def test_rendes_szam_marad():
    h = SimpleNamespace(states=SimpleNamespace(get=lambda e: St("1500", unit_of_measurement="W")))
    assert K._kw(h, "sensor.x") == 1.5


def test_nan_hazmero_korlatnal_nem_indit():
    d = frissit(koord(FO, {"x": ES}, {"sensor.ar": arak(), "sensor.haz": St("nan", unit_of_measurement="W")}))
    assert not d["eszkozok"]["x"]["terv"].most and d["elavult"] == ["sensor.haz"]


# --- elavult fő mérő ---

def test_friss_hazmero_indit():
    d = frissit(koord(FO, {"x": ES}, {"sensor.ar": arak(), "sensor.haz": St(500, perce=1, unit_of_measurement="W")}))
    assert d["eszkozok"]["x"]["terv"].most and d["elavult"] == []


def test_elavult_hazmero_korlatnal_nem_indit_es_egyszer_szol(caplog):
    allapot = {"sensor.ar": arak(), "sensor.haz": St(500, perce=30, unit_of_measurement="W")}
    k = koord(FO, {"x": ES}, allapot)
    with caplog.at_level(logging.WARNING):
        d = frissit(k)
        frissit(k, MOST + timedelta(minutes=1))
    i = d["eszkozok"]["x"]
    assert not i["terv"].most and "sensor.haz" in i["miert"] and "nem ad friss adatot" in i["miert"]
    assert d["elavult"] == ["sensor.haz"]
    assert sum("elavultnak veszi" in r.message for r in caplog.records) == 1
    allapot["sensor.haz"] = St(500, perce=0, unit_of_measurement="W")  # visszajött
    d = frissit(k, MOST + timedelta(minutes=2))
    assert d["eszkozok"]["x"]["terv"].most and d["elavult"] == []


def test_elavult_hazmero_a_meno_eszkozt_nem_allitja_le():
    allapot = {"sensor.ar": arak(), "sensor.haz": St(2500, perce=30, unit_of_measurement="W"), "switch.x": St("on")}
    k = koord(FO, {"x": ES | {"kapcsolo": "switch.x"}}, allapot, vezerles={"x": True})
    k.allapot["x"] = Allapot(sajat=True, latta_be=True, valtas=MOST_U - timedelta(minutes=30), valtas_be=True)
    d = frissit(k)
    assert d["eszkozok"]["x"]["terv"].most and ("switch", "turn_off", "switch.x") not in k.hivasok


def test_elavult_hazmero_korlat_nelkul_csak_alapterheles():
    d = frissit(koord({"haz_teljesitmeny": "sensor.haz"}, {"x": ES},
                      {"sensor.ar": arak(), "sensor.haz": St(500, perce=30, unit_of_measurement="W")}))
    assert d["eszkozok"]["x"]["terv"].most and d["haz_kw"] is None


def test_elavulas_kikapcsolhato():
    d = frissit(koord(FO | {"elavult_perc": 0}, {"x": ES},
                      {"sensor.ar": arak(), "sensor.haz": St(500, perce=300, unit_of_measurement="W")}))
    assert d["eszkozok"]["x"]["terv"].most and d["elavult"] == []


def test_elavult_hatar_allithato():
    allapot = {"sensor.ar": arak(), "sensor.haz": St(500, perce=20, unit_of_measurement="W")}
    assert frissit(koord(FO | {"elavult_perc": 30}, {"x": ES}, allapot))["elavult"] == []
    assert frissit(koord(FO | {"elavult_perc": 15}, {"x": ES}, allapot))["elavult"] == ["sensor.haz"]


def test_elavult_tobblet_nulla():
    fo = {"tobblet": "sensor.tobblet"}
    d = frissit(koord(fo, {"x": ES}, {"sensor.ar": arak(), "sensor.tobblet": St(3, perce=60, unit_of_measurement="kW")}))
    assert d["tobblet_kw"] == 0.0 and d["elavult"] == ["sensor.tobblet"]


def test_elavult_fazismero_nem_indit():
    fo = {"fazis": "3", "amper": 16, "haz_l1": "sensor.l1", "haz_l2": "sensor.l2", "haz_l3": "sensor.l3"}
    allapot = {"sensor.ar": arak(), "sensor.l1": St(500, perce=1, unit_of_measurement="W"),
               "sensor.l2": St(500, perce=1, unit_of_measurement="W"), "sensor.l3": St(500, perce=45, unit_of_measurement="W")}
    d = frissit(koord(fo, {"x": ES | {"eszkoz_fazis": "l1"}}, allapot))
    assert not d["eszkozok"]["x"]["terv"].most and d["elavult"] == ["sensor.l3"]


def test_kor_perc_last_updated_tartalek():
    s = SimpleNamespace(state="1", attributes={}, last_updated=MOST_U - timedelta(minutes=12))
    assert round(K._kor_perc(s, MOST_U)) == 12
    assert K._kor_perc(SimpleNamespace(state="1", attributes={}), MOST_U) is None


# --- ismeretlen kapcsolóállapot ---

def test_unknown_kapcsolot_nem_kapcsolja():
    allapot = {"switch.x": St("unknown")}
    k = koord({}, {"x": ES | {"kapcsolo": "switch.x"}}, allapot, vezerles={"x": True})
    k.allapot["x"] = Allapot()
    asyncio.run(k._vegrehajt("x", {"nev": "x", "tipus": "fogyaszto"}, Terv("x", [MOST_U], most=True, ok="legolcsobb"),
                             MOST_U, 60.0, True))
    assert k.hivasok == [] and not k.allapot["x"].sajat
    k.allapot["x"] = Allapot(sajat=True, latta_be=True, valtas=MOST_U - timedelta(hours=1), valtas_be=True)
    asyncio.run(k._vegrehajt("x", {"nev": "x", "tipus": "fogyaszto"}, Terv("x", most=False), MOST_U, 60.0, True))
    assert k.hivasok == []  # kikapcsolni sem próbál


def test_unknown_utan_ujra_kapcsol():
    allapot = {"switch.x": St("off")}
    k = koord({}, {"x": ES | {"kapcsolo": "switch.x"}}, allapot, vezerles={"x": True})
    k.allapot["x"] = Allapot()
    asyncio.run(k._vegrehajt("x", {"nev": "x", "tipus": "fogyaszto"}, Terv("x", [MOST_U], most=True, ok="legolcsobb"),
                             MOST_U, 60.0, True))
    assert k.hivasok == [("switch", "turn_on", "switch.x")]


# --- árváltás egy frissítésen belül ---

def test_ar_atlag_negyedora_hataron():
    t0 = MOST_U
    ar = [Ar(t0 - timedelta(minutes=15), 40.0), Ar(t0, 100.0)]
    # 12:00:30-kor, 60 mp-es lépés: 30 mp a régi (40), 30 mp az új (100) áron
    assert K._ar_atlag(ar, t0 - timedelta(seconds=30), t0 + timedelta(seconds=30)) == pytest.approx(70.0)
    assert K._ar_atlag(ar, t0 + timedelta(seconds=10), t0 + timedelta(seconds=70)) == pytest.approx(100.0)
    assert K._ar_atlag([Ar(t0, None)], t0, t0 + timedelta(minutes=1)) is None
    # az ár nélküli részt kihagyja
    assert K._ar_atlag([Ar(t0 - timedelta(minutes=15), None), Ar(t0, 80.0)], t0 - timedelta(seconds=30),
                       t0 + timedelta(seconds=30)) == pytest.approx(80.0)


def test_futas_koltsege_arvaltaskor_ket_aron():
    t0 = MOST.replace(minute=0)
    pontok = [{"t": (t0 + timedelta(minutes=15 * i)).isoformat(), "ar": 40.0 if i == 0 else 100.0} for i in range(40)]
    allapot = {"sensor.ar": St("x", pontok=pontok), "sensor.m": St(6000, unit_of_measurement="W")}
    k = koord({}, {"m": ES | {"teljesitmeny_szenzor": "sensor.m"}}, allapot)
    frissit(k, t0 + timedelta(minutes=14, seconds=30))
    frissit(k, t0 + timedelta(minutes=15, seconds=30))  # 30 mp 40 Ft-on, 30 mp 100 Ft-on: 0,1 kWh → 7 Ft
    assert k.allapot["m"].kulso_ft == pytest.approx(7.0)
