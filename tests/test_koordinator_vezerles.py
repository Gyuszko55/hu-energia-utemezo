"""0.4.1: a koordinátor kapcsolása (Home Assistant kell hozzá; anélkül kihagyva)."""

import asyncio
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("homeassistant")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from custom_components.hu_energia_utemezo.koordinator import UtemezoKoordinator  # noqa: E402
from custom_components.hu_energia_utemezo.motor.terv import Terv  # noqa: E402
from custom_components.hu_energia_utemezo.motor.vegrehajt import Allapot  # noqa: E402

MOST = datetime(2026, 12, 17, 22, 0)


class Hass:
    def __init__(self, allapotok):
        self.hivasok = []
        self.states = SimpleNamespace(get=lambda e: allapotok.get(e))
        self.services = SimpleNamespace(async_call=self._hiv)

    async def _hiv(self, dom, szolg, adat, blocking=False):
        self.hivasok.append((dom, szolg, adat.get("value")))


def St(state, **attr):
    return SimpleNamespace(state=state, attributes=attr)


def koord(adat, allapotok, vezerles):
    k = object.__new__(UtemezoKoordinator)
    k.hass = Hass(allapotok)
    sub = SimpleNamespace(subentry_type="eszkoz", data=adat, title="Autó")
    k.config_entry = SimpleNamespace(subentries={"s": sub}, data={"fazis": 1}, options={})
    k.vezerles, k.allapot, k._kw_most, k._figyelmeztetve = vezerles, {"s": Allapot(sajat=True, latta_be=True)}, {}, set()
    k.azonnal, k._sikertelen, k._elavult = {}, set(), set()
    k._hibak = {}
    return k


def fut(k, terv):
    asyncio.run(k._vegrehajt("s", {"nev": "Autó", "tipus": "auto"}, terv, MOST, 60.0, True))


def test_vezerles_visszaallasa_elott_a_sajat_megmarad():
    k = koord({"kapcsolo": "switch.t", "teljesitmeny_kw": 7.4}, {"switch.t": St("on")}, {})
    fut(k, Terv("s", most=False))
    assert k.allapot["s"].sajat and k.hass.hivasok == []
    k.vezerles["s"] = True  # visszaállt: a terv szerint kikapcsolja, amit ő kapcsolt be
    fut(k, Terv("s", most=False))
    assert k.hass.hivasok == [("switch", "turn_off", None)] and not k.allapot["s"].sajat


def test_aram_minimum_felett_nem_kezi_kozbenyulas_es_figyelmeztet(caplog):
    allapot = {"number.aram": St("6", min=6, max=16)}
    k = koord({"kapcsolo": "number.aram", "teljesitmeny_kw": 7.4}, allapot, {"s": True})
    fut(k, Terv("s", [MOST], most=True, ok="legolcsobb", kw_negyed=[1.4]))
    assert k.allapot["s"].sajat and not k.allapot["s"].felulirva  # 6 A-en tölt: nem „kikapcsolták”
    with caplog.at_level(logging.WARNING):
        fut(k, Terv("s", most=False))
        fut(k, Terv("s", most=False))
    assert sum("nem áll le" in r.message for r in caplog.records) == 1


def test_kulon_toltoaram_kapcsoloval():
    allapot = {"switch.t": St("off"), "number.aram": St("16", min=6, max=16)}
    k = koord({"kapcsolo": "switch.t", "aram_entitas": "number.aram", "teljesitmeny_kw": 7.4}, allapot, {"s": True})
    k.allapot["s"] = Allapot()
    fut(k, Terv("s", [MOST], most=True, ok="legolcsobb", kw_negyed=[2.3]))
    assert k.hass.hivasok == [("number", "set_value", 10), ("switch", "turn_on", None)]  # 0.4.2: előbb az áram
    allapot["switch.t"] = St("on")
    k.hass.hivasok.clear()
    k.allapot["s"].valtas -= timedelta(minutes=10)  # a minimális bekapcsolt idő letelt
    fut(k, Terv("s", most=False))
    assert k.hass.hivasok == [("switch", "turn_off", None)]  # a kapcsoló állítja le, nem az áram


def test_ismeretlen_number_nem_dob_hibat(caplog):
    k = koord({"kapcsolo": "number.aram", "teljesitmeny_kw": 7.4}, {"number.aram": St("unknown", min=0, max=16)}, {"s": True})
    with caplog.at_level(logging.WARNING):
        fut(k, Terv("s", [MOST], most=True, ok="legolcsobb", kw_negyed=[2.3]))
    assert k.hass.hivasok == [] and not caplog.records  # ismeretlen állapotnál nem állít, és nem ír hibát a naplóba


def test_kulon_toltoaram_menet_kozben_koveti_a_korlatot():
    allapot = {"switch.t": St("on"), "number.aram": St("16", min=6, max=16)}
    k = koord({"kapcsolo": "switch.t", "aram_entitas": "number.aram", "teljesitmeny_kw": 7.4}, allapot, {"s": True})
    fut(k, Terv("s", [MOST], most=True, ok="legolcsobb", kw_negyed=[1.4]))  # már az övé, megy: csak az áramot állítja
    assert k.hass.hivasok == [("number", "set_value", 6)]


def test_sikertelen_bekapcsolas_figyelmeztet_es_nem_kezi(caplog):
    allapot = {"switch.t": St("off")}
    k = koord({"kapcsolo": "switch.t", "teljesitmeny_kw": 2.0}, allapot, {"s": True})
    k.allapot["s"] = Allapot()
    fut(k, Terv("s", [MOST], most=True, ok="legolcsobb", kw_negyed=[2.0]))
    assert k.hass.hivasok == [("switch", "turn_on", None)] and k.allapot["s"].sajat
    k.allapot["s"].valtas -= timedelta(minutes=3)  # a türelmi idő letelt, a kapcsoló még mindig ki
    i = {"nev": "Autó", "tipus": "auto", "miert": "x"}
    with caplog.at_level(logging.WARNING):
        asyncio.run(k._vegrehajt("s", i, Terv("s", [MOST], most=True, ok="legolcsobb", kw_negyed=[2.0]), MOST, 60.0, True))
    a = k.allapot["s"]
    assert not a.sajat and not a.felulirva and "nem sikerült" in i["miert"]
    assert sum("nem jelzett vissza" in r.message for r in caplog.records) == 1


def test_kezi_kikapcsolas_rogton_a_bekapcsolas_utan_kozbenyulas():
    # 0.4.4: a parancs után visszaolvassa a kapcsolót – ha már „be”, a későbbi „ki” kézi közbenyúlás, nem sikertelen parancs
    allapot = {"switch.t": St("off")}
    k = koord({"kapcsolo": "switch.t", "teljesitmeny_kw": 2.0}, allapot, {"s": True})
    k.allapot["s"] = Allapot()

    async def hiv(dom, szolg, adat, blocking=False):
        k.hass.hivasok.append((dom, szolg, adat.get("value")))
        allapot["switch.t"] = St("on" if szolg == "turn_on" else "off")  # a kapcsoló azonnal visszajelez

    k.hass.services.async_call = hiv
    terv = Terv("s", [MOST], most=True, ok="legolcsobb", kw_negyed=[2.0])
    fut(k, terv)
    assert k.hass.hivasok == [("switch", "turn_on", None)] and k.allapot["s"].latta_be
    allapot["switch.t"] = St("off")  # a felhasználó fél perc múlva kikapcsolja
    k.hass.hivasok.clear()
    fut(k, terv)
    a = k.allapot["s"]
    assert a.felulirva and not a.sajat and a.uzenet is None and k.hass.hivasok == []


def test_lassan_visszajelzo_kapcsolo_tovabbra_is_turelmet_kap():
    allapot = {"switch.t": St("off")}  # a parancs után még „ki”-t mutat
    k = koord({"kapcsolo": "switch.t", "teljesitmeny_kw": 2.0}, allapot, {"s": True})
    k.allapot["s"] = Allapot()
    terv = Terv("s", [MOST], most=True, ok="legolcsobb", kw_negyed=[2.0])
    fut(k, terv)
    assert not k.allapot["s"].latta_be
    fut(k, terv)
    a = k.allapot["s"]
    assert a.sajat and not a.felulirva and a.uzenet == "turelem"


def test_halott_kapcsolo_csak_egyszer_figyelmeztet_a_kovetkezo_sikerig(caplog):
    allapot = {"switch.t": St("off")}
    k = koord({"kapcsolo": "switch.t", "teljesitmeny_kw": 2.0}, allapot, {"s": True})
    k.allapot["s"] = Allapot()
    menj = Terv("s", [MOST], most=True, ok="legolcsobb", kw_negyed=[2.0])

    def kor(perc):  # egy próbálkozás: bekapcsol, a türelmi idő után sikertelen
        a = k.allapot["s"]
        a.valtas = None
        asyncio.run(k._vegrehajt("s", {"nev": "Autó", "tipus": "auto", "miert": ""}, menj, MOST, 60.0, True))
        a.valtas -= timedelta(minutes=3)
        asyncio.run(k._vegrehajt("s", {"nev": "Autó", "tipus": "auto", "miert": ""}, menj, MOST, 60.0, True))

    with caplog.at_level(logging.WARNING):
        for p in range(5):
            kor(p)
    assert sum("nem jelzett vissza" in r.message for r in caplog.records) == 1  # óránként ~9 helyett egyszer
    k.allapot["s"].valtas = None  # megjavult: bekapcsol, és a kapcsoló visszajelez
    asyncio.run(k._vegrehajt("s", {"nev": "Autó", "tipus": "auto", "miert": ""}, menj, MOST, 60.0, True))
    allapot["switch.t"] = St("on")
    asyncio.run(k._vegrehajt("s", {"nev": "Autó", "tipus": "auto", "miert": ""}, menj, MOST, 60.0, True))
    assert k.allapot["s"].latta_be and "s" not in k._sikertelen
    allapot["switch.t"] = St("off")
    k.allapot["s"] = Allapot()
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        kor(9)
    assert sum("nem jelzett vissza" in r.message for r in caplog.records) == 1  # újabb hiba: ismét szól
