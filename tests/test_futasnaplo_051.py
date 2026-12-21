"""0.5.1: futásnapló – futások a mért és az óránkénti adatból, összefésülés, lezárás a követésből."""

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hu_energia_utemezo"))
from motor import naplo as N  # noqa: E402
from motor.vegrehajt import Allapot, kulso_lepes  # noqa: E402

T = datetime(2026, 12, 19, 4, 30, tzinfo=UTC)
P = lambda perc: T + timedelta(minutes=perc)  # noqa: E731


def test_meresbol_szunettel_egy_futas_hosszabb_szunettel_ketto():
    pontok = [(P(0), 0.001), (P(2), 2.4), (P(20), 0.1), (P(34), 0.0), (P(45), 0.5), (P(91), 0.001),  # 11 perc szünet
              (P(200), 2.0), (P(230), 0.0)]
    f = N.futasok_meresbol(pontok, P(300))
    assert [(x.tol, x.ig) for x in f] == [(P(2), P(91)), (P(200), P(230))]
    assert f[0].kwh == pytest.approx(2.4 * 18 / 60 + 0.1 * 14 / 60 + 0.5 * 46 / 60) and f[0].max_kw == 2.4
    assert f[1].kwh == pytest.approx(1.0)


def test_meresbol_tuske_es_nem_elerheto_kimarad():
    f = N.futasok_meresbol([(P(0), 2.0), (P(0.2), 0.0), (P(10), None), (P(20), 0.0)], P(30))
    assert f == []  # 12 másodperc 2 kW = 0,007 kWh: tüske


def test_meresbol_tarto_futas_vege_most():
    f = N.futasok_meresbol([(P(0), 2.0)], P(30))
    assert f[0].ig == P(30) and f[0].kwh == pytest.approx(1.0)


def test_orasbol_egy_ures_ora_nem_szakit():
    H = lambda h: T.replace(minute=0) + timedelta(hours=h)  # noqa: E731
    f = N.futasok_orasbol([(H(0), 0.4), (H(1), 0.003), (H(2), 0.3), (H(3), 0.0), (H(4), 0.0), (H(5), 0.5), (H(9), 0.05)])
    assert [(x.tol, x.ig, round(x.kwh, 2), x.felbontas) for x in f] == [(H(0), H(3), 0.7, "ora"), (H(5), H(6), 0.5, "ora")]


def test_hozzaad_pontosabb_marad_es_idorend():
    ora = N.Futas(P(0), P(120), 0.9, felbontas="ora")
    perc = N.Futas(P(2), P(91), 0.87, 2.4, inditotta=None)
    elo = N.Futas(P(2), P(95), 0.88, 2.4, 30.0, inditotta="kezi")
    regi = N.Futas(P(-2000), P(-1900), 0.7, felbontas="ora")
    n = N.hozzaad([ora], [perc, regi])
    assert n == [regi, perc]
    n = N.hozzaad(n, [elo])  # a követésből jött (teljesebb, ismert indító, költség)
    assert n[-1] is elo
    n2 = N.hozzaad(n, [N.Futas(P(5), P(90), 0.8, felbontas="ora")])  # órás nem írja felül a percest
    assert n2 == n
    assert len(N.hozzaad([], [N.Futas(P(i * 300), P(i * 300 + 10), 0.1) for i in range(10)], max_db=4)) == 4


def test_havonta_es_mentes():
    from datetime import timezone

    tz = timezone(timedelta(hours=1))
    a = N.Futas(datetime(2026, 11, 30, 23, 30, tzinfo=UTC), datetime(2026, 12, 1, 1, 0, tzinfo=UTC), 0.8, ft=30.0)
    b = N.Futas(datetime(2026, 12, 5, 8, 0, tzinfo=UTC), datetime(2026, 12, 5, 9, 0, tzinfo=UTC), 0.7)
    assert N.havonta([a, b], tz) == [{"honap": "2026-12", "db": 2, "kwh": 1.5, "ft": None, "megtakaritas_ft": None,
                                      "terv_ft": None, "teny_ft": None}]  # helyi idő: december
    assert N.Futas.betolt(a.adat()) == a


def test_kovetes_lezarja_a_futast():
    a = Allapot()
    assert kulso_lepes(a, P(0), True, 2.0, 50.0, 0) is None
    kulso_lepes(a, P(1), True, 2.4, 50.0, 60, sajat=True)
    kulso_lepes(a, P(5), False, 0.0, 50.0, 240)
    assert kulso_lepes(a, P(15), False, 0.0, 50.0, 600) is None  # 14 perc szünet: még tart
    kesz = kulso_lepes(a, P(17), False, 0.0, 50.0, 120)
    assert kesz["tol"] == P(0) and kesz["ig"] == P(1) and kesz["max_kw"] == 2.4 and kesz["sajat"] is True
    assert kesz["kwh"] == pytest.approx(0.04) and a.kulso_tol is None and a.kulso_sajat is False


def test_uj_futas_hosszu_szunet_utan_az_elozot_lezarja():
    a = Allapot()
    kulso_lepes(a, P(0), True, 2.0, None, 0)
    kulso_lepes(a, P(1), True, 2.0, None, 60)
    kesz = kulso_lepes(a, P(30), True, 2.0, None, 60)  # a frissítés kimaradt, 29 perc múlva újra megy
    assert kesz["tol"] == P(0) and a.kulso_tol == P(30)


# --- a koordinátorban (Home Assistant kell): lezárt futás a naplóba és a válaszba


def test_koordinator_naploz_es_valaszol():
    pytest.importorskip("homeassistant")
    from test_kulso_futas_050 import ARAK, ES, St, _frissit, _koord

    allap = {"sensor.ar": ARAK, "switch.plug": St("on"), "sensor.plug_w": St(1900, unit_of_measurement="W")}
    K, k = _koord(dict(ES), allap)
    t = datetime(2026, 12, 19, 13, 0, tzinfo=UTC)
    for perc in range(0, 31, 5):  # ötpercenként frissül, 1,9 kW
        _frissit(K, k, t + timedelta(minutes=perc))
    allap["sensor.plug_w"] = St(0.5, unit_of_measurement="W")
    _frissit(K, k, t + timedelta(minutes=31))
    i = _frissit(K, k, t + timedelta(minutes=47))
    assert "kulso" not in i and len(k.naplo["m"]) == 1
    f = k.naplo["m"][0]
    assert f.inditotta == "kezi" and f.kwh == pytest.approx(0.95) and f.ft == pytest.approx(57.0)
    K.dt_util.set_default_time_zone(K.dt_util.get_time_zone("Europe/Budapest"))
    try:
        v = k.valasz()["eszkozok"]["Mosógép"]
    finally:
        K.dt_util.set_default_time_zone(UTC)
    assert v["utolso_futas"]["tol"] == "2026-12-19T14:00:00+01:00" and v["utolso_futas"]["perc"] == 30
    assert {k: v["havonta"][0][k] for k in ("honap", "db", "kwh", "ft")} == {"honap": "2026-12", "db": 1, "kwh": 0.95, "ft": 57}


def test_visszatoltes_reszletes_es_oras():
    pytest.importorskip("homeassistant")
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import patch

    from homeassistant.components import recorder as R
    from homeassistant.components.recorder import history, statistics
    from test_kulso_futas_050 import ARAK, ES, St, _koord

    most = datetime(2026, 12, 19, 14, 0, tzinfo=UTC)
    allap = {"sensor.ar": ARAK, "switch.plug": St("on"), "sensor.plug_w": St(0.5, unit_of_measurement="W")}
    K, k = _koord(dict(ES), allap)
    allapotok = [SimpleNamespace(last_changed=most - timedelta(days=7), state="0.5"),
                 SimpleNamespace(last_changed=most - timedelta(hours=3), state="2000"),
                 SimpleNamespace(last_changed=most - timedelta(hours=2, minutes=30), state="unavailable"),
                 SimpleNamespace(last_changed=most - timedelta(hours=2), state="0.5")]
    h0 = (most - timedelta(days=20)).replace(minute=0)
    stat = [{"start": (h0 + timedelta(hours=i)).timestamp(), "mean": m} for i, m in enumerate([0.5, 600, 300, 0.5, 0.5])]
    stat.append({"start": (most - timedelta(days=7)).timestamp(), "mean": 900.0})  # a részletes időszakban: kimarad

    class Inst:
        async def async_add_executor_job(self, fn, *args):
            return fn(*args)

    with patch.object(R, "get_instance", lambda h: Inst()), \
         patch.object(history, "state_changes_during_period", lambda *a, **kw: {"sensor.plug_w": allapotok}), \
         patch.object(statistics, "statistics_during_period", lambda *a, **kw: {"sensor.plug_w": stat}), \
         patch.object(K.dt_util, "utcnow", return_value=most):
        k.async_update_listeners = lambda: None
        asyncio.run(k.visszatolt())
        n = list(k.naplo["m"])
        asyncio.run(k.visszatolt())  # másodszor nem tölti újra
    assert [(f.felbontas, round(f.kwh, 2)) for f in n] == [("ora", 0.9), ("perc", 1.0)]
    assert n[1].tol == most - timedelta(hours=3) and n[1].ig == most - timedelta(hours=2, minutes=30)
    assert k._visszatoltve == {"m": "sensor.plug_w"} and k.naplo["m"] == n


def test_inditaskor_az_esemenyhurokban_fut():
    pytest.importorskip("homeassistant")
    from types import SimpleNamespace

    from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
    from homeassistant.core import is_callback

    import custom_components.hu_energia_utemezo as I

    hivas, figyelo = [], {}

    def listen_once(esemeny, f):
        figyelo[esemeny] = f
        return lambda: None

    hass = SimpleNamespace(is_running=False, bus=SimpleNamespace(async_listen_once=listen_once))
    I.inditaskor(hass, lambda: hivas.append(1))
    f = figyelo[EVENT_HOMEASSISTANT_STARTED]
    assert hivas == [] and is_callback(f)  # jelölt: az eseményhurokban fut, nem háttérszálon
    f(None)
    assert hivas == [1]
    I.inditaskor(SimpleNamespace(is_running=True), lambda: hivas.append(2))
    assert hivas == [1, 2]
