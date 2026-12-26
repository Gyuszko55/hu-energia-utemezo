"""1.7.0: autótöltés – 6 A alsó határ (fázisszám szerint) és kímélő töltés (rövid szünetre nem kapcsol ki)."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hu_energia_utemezo"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from motor.terv import Ar, Eszkoz, indoklas, tervez  # noqa: E402
import test_koordinator_045 as K45  # noqa: E402
from test_koordinator_045 import MOST, St, arak, dt_util, frissit, koord  # noqa: E402
from custom_components.hu_energia_utemezo.motor.vegrehajt import Allapot  # noqa: E402

T0 = datetime(2026, 12, 17, 20, 0)
Q = lambda i: T0 + timedelta(minutes=15 * i)  # noqa: E731
SZ = timedelta(minutes=60)


def g(arak_):
    return [Ar(Q(i), a) for i, a in enumerate(arak_)]


def auto(**kw):
    alap = dict(azon="ev", nev="Autó", tipus="auto", kw=7.0, igeny_kwh=3.5, min_kw=1.38, most_megy_kw=7.0)
    return Eszkoz(**(alap | kw))


def test_rovid_szunetre_6_a_en_tart():
    # most drága, 30 perc múlva olcsó: kímélővel nem áll le, a legkisebb teljesítményen megy tovább
    t = tervez(g([50, 50, 20, 20, 20, 50, 50, 50]), T0, [auto(tart_szunet=SZ)])[0]
    assert t.most and t.ok == "kimelo" and t.kw_negyed[0] == 1.38 and t.negyedek[1] == Q(2)
    assert "kímélő töltés" in indoklas(t, "Autó")


def test_kimelo_nelkul_leall():
    t = tervez(g([50, 50, 20, 20, 20, 50, 50, 50]), T0, [auto()])[0]
    assert not t.most


def test_hosszu_szunetnel_leall():
    t = tervez(g([50] * 6 + [20] * 4), T0, [auto(tart_szunet=SZ)])[0]  # a következő töltés 90 perc múlva
    assert not t.most


def test_korlat_elobbre_valo():
    # a minimum (1,38 kW) sem fér bele: nem tartja, kikapcsol
    t = tervez(g([50, 50, 20, 20, 20, 50]), T0, [auto(tart_szunet=SZ)], korlat_kw=7.36, alap_kw=1.0, most_haz_kw=13.0)[0]
    assert not t.most


def test_nem_sajat_futast_nem_tart():
    t = tervez(g([50, 50, 20, 20, 20, 50]), T0, [auto(tart_szunet=SZ, most_megy_kw=0.0)])[0]
    assert not t.most


ES = {"tipus": "auto", "teljesitmeny_kw": 3.0, "igeny_kwh": 6.0, "hatarido": "20:00:00", "darabolhato": True}


def test_koordinator_kimelo_alapbol_be():
    fo = {"tobblet": "sensor.tobblet", "vetel": "sensor.vetel"}
    ar = arak()
    ar.attributes["pontok"][0]["ar"] = 60.0
    allapot = {"sensor.ar": ar, "sensor.tobblet": St(0, unit_of_measurement="kW", betap_ar=10.0),
               "sensor.vetel": St(3500, unit_of_measurement="W"), "switch.a": St("on")}
    k = koord(fo, {"a": ES | {"kapcsolo": "switch.a"}}, allapot, vezerles={"a": True})
    k.allapot["a"] = Allapot(sajat=True, latta_be=True, valtas=dt_util.as_utc(MOST - timedelta(hours=1)), valtas_be=True)
    k._kw_most = {"a": 3.0}
    i = frissit(k)["eszkozok"]["a"]
    assert i["terv"].most and i["terv"].ok == "kimelo" and i["terv"].kw_negyed[0] == 1.38
    assert not any(h[1] == "turn_off" for h in k.hivasok)


def test_min_kw_fazisszam_szerint():
    k = koord({"fazis": "3"}, {}, {"sensor.ar": arak()})
    assert k._min_kw({"eszkoz_fazis": "3f"}, "auto") == 4.14  # háromfázisú töltő: 3 × 6 A
    assert k._min_kw({"eszkoz_fazis": "l2"}, "auto") == 1.38
    assert k._min_kw({"eszkoz_fazis": "3f", "min_kw": 2.0}, "auto") == 4.14  # a beírt érték nem mehet 6 A alá
    assert k._min_kw({"eszkoz_fazis": "3f", "min_kw": 5.0}, "auto") == 5.0


def test_aram_sosem_6_a_ala():
    allapot = {"number.aram": St("10", min=0, max=16, unit_of_measurement="A")}
    k = koord({}, {}, allapot)
    hiv = []

    async def h(dom, szolg, adat, blocking=False):
        hiv.append(adat["value"])
    k.hass.services.async_call = h
    import asyncio
    asyncio.run(k._aram("number.aram", 0.5, True, {"tipus": "auto", "aram_entitas": "number.aram"}))
    assert hiv == [6]
    asyncio.run(k._aram("number.aram", 0.5, True, {"tipus": "bojler"}))  # nem autó: az entitás minimuma
    assert hiv[-1] == 2


def test_kimelo_minido_15_perc():
    allapot = {"sensor.ar": arak(), "switch.a": St("off")}
    k = koord({}, {"a": ES | {"kapcsolo": "switch.a"}}, allapot, vezerles={"a": True})
    k.allapot["a"] = Allapot(sajat=False, valtas=dt_util.as_utc(MOST - timedelta(minutes=10)), valtas_be=False)
    i = frissit(k)["eszkozok"]["a"]
    assert i["minido"] == "ki" and i["minido_perc"] == 15 and not i["terv"].most  # 10 perce kapcsolt ki: még áll
    k2 = koord({}, {"a": ES | {"kapcsolo": "switch.a", "kimelo_toltes": False}}, allapot, vezerles={"a": True})
    k2.allapot["a"] = Allapot(sajat=False, valtas=dt_util.as_utc(MOST - timedelta(minutes=10)), valtas_be=False)
    assert frissit(k2)["eszkozok"]["a"]["minido"] is None  # kímélő nélkül az 5 perc már letelt
