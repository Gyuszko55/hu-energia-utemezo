"""0.5.0: ütemezésen kívüli futás – kezdet, teljesítmény, fogyasztás, költség (a koordinátoros részhez HA kell)."""

import asyncio
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hu_energia_utemezo"))
from motor.vegrehajt import KULSO_SZUNET, Allapot, kulso_lepes  # noqa: E402

T = datetime(2026, 12, 19, 13, 0, tzinfo=UTC)


def test_kulso_lepes_kezdet_fogyasztas_koltseg():
    a = Allapot()
    kulso_lepes(a, T, True, 2.0, 50.0, 0)
    assert a.kulso_tol == T and a.kulso_kwh == 0 and a.kulso_ft is None
    kulso_lepes(a, T + timedelta(minutes=1), True, 2.0, 50.0, 60)
    assert a.kulso_kwh == pytest.approx(2.0 / 60) and a.kulso_ft == pytest.approx(50.0 / 30)
    kulso_lepes(a, T + timedelta(minutes=2), True, 2.0, None, 60)  # árgörbe nélkül: a költség nem nő
    assert a.kulso_kwh == pytest.approx(4.0 / 60) and a.kulso_ft == pytest.approx(50.0 / 30)


def test_kulso_lepes_rovid_szunet_nem_szakit_hosszu_igen():
    a = Allapot()
    kulso_lepes(a, T, True, 2.0, 50.0, 0)
    kulso_lepes(a, T + timedelta(minutes=5), False, 0.0, 50.0, 300)
    assert a.kulso_tol == T  # 5 perc szünet (áztatás): ugyanaz a futás
    kulso_lepes(a, T + timedelta(minutes=8), True, 2.0, 50.0, 180)
    assert a.kulso_tol == T
    kulso_lepes(a, T + timedelta(minutes=8) + KULSO_SZUNET + timedelta(seconds=1), False, 0.0, 50.0, 60)
    assert a.kulso_tol is None and a.kulso_kwh == 0


def test_kulso_lepes_kimaradt_frissites_legfeljebb_negyedora():
    a = Allapot()
    kulso_lepes(a, T, True, 2.0, None, 0)
    kulso_lepes(a, T + timedelta(minutes=5), True, 2.0, None, 3600)
    assert a.kulso_kwh == pytest.approx(0.5)


def test_mentes_visszatoltes():
    a = Allapot(kulso_tol=T, kulso_kwh=0.42, kulso_ft=13.5, kulso_utolso=T + timedelta(minutes=20))
    b = Allapot.betolt(a.adat())
    assert (b.kulso_tol, b.kulso_kwh, b.kulso_ft, b.kulso_utolso) == (a.kulso_tol, 0.42, 13.5, a.kulso_utolso)
    assert Allapot.betolt({"sajat": False}).kulso_tol is None  # régi mentés


# --- a koordinátorban (Home Assistant kell)


def _koord(eszk, allapotok, sajat=False):
    pytest.importorskip("homeassistant")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from custom_components.hu_energia_utemezo import koordinator as K

    k = object.__new__(K.UtemezoKoordinator)
    k.hass = SimpleNamespace(states=SimpleNamespace(get=lambda e: allapotok.get(e)), services=None)
    k.config_entry = SimpleNamespace(subentries={"m": SimpleNamespace(subentry_type="eszkoz", data=eszk, title="Mosógép")},
                                     data={"argorbe": "sensor.ar"}, options={})
    k.allapot = {"m": Allapot(sajat=sajat, latta_be=sajat)}
    k.azonnal, k.vezerles = {}, {"m": sajat}
    k._kw_most, k._figyelmeztetve, k._sikertelen, k._utolso, k._elavult = {}, set(), set(), None, set()
    k._hibak = {}
    k.naplo, k._visszatoltve = {}, {}
    k._tar = SimpleNamespace(async_delay_save=lambda *_: None)
    return K, k


def _frissit(K, k, most):
    regi = K.dt_util.get_default_time_zone()
    K.dt_util.set_default_time_zone(K.dt_util.get_time_zone("Europe/Budapest"))
    try:
        with patch.object(K.dt_util, "utcnow", return_value=most):
            k.data = asyncio.run(k._async_update_data())
    finally:
        K.dt_util.set_default_time_zone(regi)
    return k.data["eszkozok"]["m"]


def St(state, **attr):
    return SimpleNamespace(state=str(state), attributes=attr)


ARAK = St("x", pontok=[{"t": (T + timedelta(minutes=15 * i)).isoformat(), "ar": 60.0} for i in range(96)])
ES = {"tipus": "fogyaszto", "teljesitmeny_kw": 2.0, "igeny_kwh": 0.8, "hatarido": "07:00:00", "darabolhato": False,
      "kapcsolo": "switch.plug", "teljesitmeny_szenzor": "sensor.plug_w"}


def test_mert_futas_megjelenik_es_szamol():
    allap = {"sensor.ar": ARAK, "switch.plug": St("on"), "sensor.plug_w": St(1900, unit_of_measurement="W")}
    K, k = _koord(dict(ES), allap)
    i = _frissit(K, k, T)
    assert i["kulso"]["kw"] == 1.9 and i["kulso"]["kwh"] == 0 and i["kulso"]["mert"] is True
    assert i["kulso"]["kezdes"] == "2026-12-19T14:00:00+01:00"
    i = _frissit(K, k, T + timedelta(minutes=6))
    assert i["kulso"]["kwh"] == pytest.approx(0.19) and i["kulso"]["koltseg_ft"] == pytest.approx(11.4) and i["kulso"]["perc"] == 6
    K.dt_util.set_default_time_zone(K.dt_util.get_time_zone("Europe/Budapest"))
    assert "Ütemezésen kívül megy 14:00 óta, most 1,90 kW, eddig 0,19 kWh, 11 Ft." in i["miert"]
    assert k.valasz()["eszkozok"]["Mosógép"]["kulso"]["kwh"] == pytest.approx(0.19)
    K.dt_util.set_default_time_zone(UTC)


def test_bekapcsolt_konnektor_keszenleten_nem_futas():
    allap = {"sensor.ar": ARAK, "switch.plug": St("on"), "sensor.plug_w": St(0.8, unit_of_measurement="W")}
    K, k = _koord(dict(ES), allap)
    assert "kulso" not in _frissit(K, k, T)


def test_meres_nelkul_a_kapcsolo_es_a_nevleges():
    es = {x: y for x, y in ES.items() if x != "teljesitmeny_szenzor"}
    K, k = _koord(es, {"sensor.ar": ARAK, "switch.plug": St("on")})
    i = _frissit(K, k, T)
    assert i["kulso"]["kw"] == 2.0 and i["kulso"]["mert"] is False
    K, k = _koord(dict(es), {"sensor.ar": ARAK, "switch.plug": St("off")})
    assert "kulso" not in _frissit(K, k, T)


def test_az_utemezo_sajat_futasa_nem_kulso():
    allap = {"sensor.ar": ARAK, "switch.plug": St("on"), "sensor.plug_w": St(1900, unit_of_measurement="W")}
    K, k = _koord(dict(ES), allap, sajat=True)
    assert "kulso" not in _frissit(K, k, T)
