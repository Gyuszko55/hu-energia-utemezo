"""0.4.5: a koordinátor egész frissítése (Home Assistant kell hozzá; anélkül kihagyva) – Azonnal visszaállása, bojler
komfort-alsóhatár, fázisonkénti korlát és vétel-mérés bekötése."""

import asyncio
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
from custom_components.hu_energia_utemezo.motor.vegrehajt import Allapot  # noqa: E402

MOST = datetime(2026, 12, 17, 12, 0, tzinfo=dt_util.get_default_time_zone())


def St(state, **attr):
    return SimpleNamespace(state=str(state), attributes=attr)


def koord(fo, eszkozok, allapotok, azonnal=None, vezerles=None):
    k = object.__new__(K.UtemezoKoordinator)
    hivasok = []

    async def hiv(dom, szolg, adat, blocking=False):
        hivasok.append((dom, szolg, adat.get("entity_id")))

    k.hass = SimpleNamespace(states=SimpleNamespace(get=lambda e: allapotok.get(e)), services=SimpleNamespace(async_call=hiv))
    k.hivasok = hivasok
    subs = {sid: SimpleNamespace(subentry_type="eszkoz", data=d, title=sid) for sid, d in eszkozok.items()}
    k.config_entry = SimpleNamespace(subentries=subs, data={"argorbe": "sensor.ar"} | fo, options={})
    k.allapot, k.azonnal, k.vezerles = {}, azonnal or {}, vezerles or {sid: False for sid in eszkozok}
    k._kw_most, k._figyelmeztetve, k._sikertelen, k._utolso, k._elavult = {}, set(), set(), None, set()
    k._hibak = {}
    k.naplo, k._visszatoltve = {}, {}
    k._tar = SimpleNamespace(async_delay_save=lambda *_: None)
    return k


def arak(n=40):
    t0 = MOST.replace(minute=0)
    return St("x", pontok=[{"t": (t0 + timedelta(minutes=15 * i)).isoformat(), "ar": 50.0} for i in range(n)])


def frissit(k):
    with patch.object(K.dt_util, "utcnow", return_value=dt_util.as_utc(MOST)):
        return asyncio.run(k._async_update_data())


def test_azonnal_visszaall_ha_elerte_a_celt():
    k = koord({}, {"a": {"tipus": "auto", "teljesitmeny_kw": 7.4, "soc_entitas": "sensor.soc", "kapacitas_kwh": 60,
                         "cel_soc": 80, "hatarido": "20:00:00"}},
              {"sensor.ar": arak(), "sensor.soc": St(80)}, azonnal={"a": True})
    d = frissit(k)
    assert d["eszkozok"]["a"]["terv"].ok == "nincs_igeny" and k.azonnal["a"] is False


def test_azonnal_marad_amig_van_igeny():
    k = koord({}, {"a": {"tipus": "auto", "teljesitmeny_kw": 7.4, "soc_entitas": "sensor.soc", "kapacitas_kwh": 60,
                         "cel_soc": 80, "hatarido": "20:00:00"}},
              {"sensor.ar": arak(), "sensor.soc": St(50)}, azonnal={"a": True})
    d = frissit(k)
    assert d["eszkozok"]["a"]["terv"].ok == "azonnal" and k.azonnal["a"] is True


BOJLER = {"tipus": "bojler", "teljesitmeny_kw": 2.0, "homero": "sensor.viz", "liter": 80, "cel_c": 55, "hiszterezis": 5,
          "legionella": False, "hatarido": "17:00:00", "darabolhato": True}


def test_bojler_komfort_alatt_azonnal_fut():
    k = koord({}, {"b": BOJLER | {"komfort_c": 40}}, {"sensor.ar": arak(), "sensor.viz": St(35)})
    i = frissit(k)["eszkozok"]["b"]
    assert i["terv"].most and i["komfort"] and "komfort-alsóhatár (40 °C)" in i["miert"]


def test_bojler_komfort_felett_ar_szerint():
    k = koord({}, {"b": BOJLER | {"komfort_c": 40}}, {"sensor.ar": arak(), "sensor.viz": St(45)})
    i = frissit(k)["eszkozok"]["b"]
    assert not i["komfort"] and i["terv"].ok != "azonnal"


def test_fazisonkenti_korlat_bekotve():
    fo = {"fazis": "3", "amper": 16, "haz_teljesitmeny": "sensor.haz", "haz_l1": "sensor.l1", "haz_l2": "sensor.l2",
          "haz_l3": "sensor.l3"}
    es = {"teljesitmeny_kw": 3.0, "igeny_kwh": 0.75, "hatarido": "20:00:00", "darabolhato": True, "tipus": "fogyaszto"}
    allapot = {"sensor.ar": arak(), "sensor.haz": St(4500, unit_of_measurement="W"),
               "sensor.l1": St(3000, unit_of_measurement="W"), "sensor.l2": St(500, unit_of_measurement="W"),
               "sensor.l3": St(1000, unit_of_measurement="W")}
    d = frissit(koord(fo, {"x": es | {"eszkoz_fazis": "l1"}, "y": es | {"eszkoz_fazis": "l2"}}, allapot))
    assert not d["eszkozok"]["x"]["terv"].most and d["eszkozok"]["y"]["terv"].most  # L1: 0,68 kW szabad, L2: 3,18 kW
    allapot.pop("sensor.l3")  # 0.5.4: egy megadott fázismérő nem ad adatot – nem tudni a szabad teljesítményt: nem indít
    d = frissit(koord(fo, {"x": es | {"eszkoz_fazis": "l1"}}, allapot))
    assert not d["eszkozok"]["x"]["terv"].most and "nem ad friss adatot" in d["eszkozok"]["x"]["miert"]
    fo.pop("haz_l3")  # nincs is megadva: csak az összesített korlát marad
    d = frissit(koord(fo, {"x": es | {"eszkoz_fazis": "l1"}}, allapot))
    assert d["eszkozok"]["x"]["terv"].most


def test_vetel_bekotve():
    fo = {"tobblet": "sensor.tobblet", "vetel": "sensor.vetel"}
    # 1.7.0: a régi viselkedés kímélő töltés nélkül (azzal 6 A-en maradna – lásd test_kimelo_170)
    es = {"tipus": "auto", "teljesitmeny_kw": 3.0, "igeny_kwh": 6.0, "hatarido": "20:00:00", "darabolhato": True,
          "kimelo_toltes": False}
    ar = arak()
    ar.attributes["pontok"][0]["ar"] = 60.0
    allapot = {"sensor.ar": ar, "sensor.tobblet": St(0, unit_of_measurement="kW", betap_ar=10.0),
               "sensor.vetel": St(1000, unit_of_measurement="W")}
    k = koord(fo, {"a": es}, allapot, vezerles={"a": True})
    k.allapot["a"] = Allapot(sajat=True, latta_be=True, valtas=dt_util.as_utc(MOST - timedelta(hours=1)), valtas_be=True)
    allapot["switch.a"] = St("on")
    assert frissit(k)["eszkozok"]["a"]["terv"].most  # 2 kW a napból: bent marad
    allapot["sensor.vetel"] = St(3500, unit_of_measurement="W")
    k._kw_most = {"a": 3.0}
    assert not frissit(k)["eszkozok"]["a"]["terv"].most  # mindent a hálózatból vesz: a drága negyedben nem megy
