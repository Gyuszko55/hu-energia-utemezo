"""1.1.0: általános teljesítményszabályozás, az energiatároló külön töltési/merítési adatai, egységes energiamérleg."""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hu_energia_utemezo"))
from motor import elore as EL  # noqa: E402
from motor.korlat import fazis_teher, tuske  # noqa: E402
from motor.merleg import energiamerleg  # noqa: E402
from motor.vegrehajt import szabalyozo_ertek, szabalyozo_min_kw  # noqa: E402


@pytest.mark.parametrize("kw, egys, fazis, lo, hi, lep, v", [
    (2.3, "A", 1, 6, 16, 1, 10.0),
    (2.3, "A", 3, 6, 16, 1, 6.0),  # háromfázisú: 3,33 A → a minimumra fog
    (1.234, "W", 1, 0, 3000, 100, 1200.0),  # lefelé a lépésközre: a korlátot nem lépi át
    (5.0, "W", 1, 0, 3000, 100, 3000.0),  # a maximumra fog
    (1.5, "kW", 1, 0.5, 3, 0.25, 1.5),
    (1.5, "%", 1, 10, 100, 5, 50.0),  # 3 kW névlegesből
    (0.1, "W", 1, 500, 3000, 100, 500.0),
])
def test_szabalyozo_ertek(kw, egys, fazis, lo, hi, lep, v):
    assert szabalyozo_ertek(kw, egyseg=egys, fazis=fazis, nevleges_kw=3.0, lo=lo, hi=hi, lepes=lep) == v


def test_szabalyozo_min_kw():
    assert szabalyozo_min_kw(egyseg="A", fazis=1, nevleges_kw=7.4, lo=6) == 1.38
    assert szabalyozo_min_kw(egyseg="W", fazis=1, nevleges_kw=3, lo=500) == 0.5
    assert szabalyozo_min_kw(egyseg="%", fazis=1, nevleges_kw=3, lo=20) == 0.6
    assert szabalyozo_min_kw(egyseg="W", fazis=1, nevleges_kw=3, lo=0) is None


def test_tuske_es_fazis_teher():
    assert tuske(1.1, tul_elozo=False, van_elozo=True, tures=1.2)
    assert not tuske(1.1, tul_elozo=True, van_elozo=True, tures=1.2)
    assert not tuske(1.3, tul_elozo=False, van_elozo=True, tures=1.2)
    assert not tuske(1.1, tul_elozo=False, van_elozo=False, tures=1.2)
    assert fazis_teher(3.0, 0) == [1.0, 1.0, 1.0] and fazis_teher(2.0, 2) == [0, 2.0, 0] and fazis_teher(1.0, None) == [1.0] * 3


# --- energiamérleg ---

def test_merleg_hianyzo_tag_szamolva():
    m = energiamerleg(pv_kw=4.0, akku_kw=1.0, halozat_kw=-0.5, haz_kw=None, utemezett_kw=1.5, van_pv=True, van_akku=True)
    assert m["haz_kw"] == 2.5 and m["szamolt"] == "haz_kw" and m["egyeb_kw"] == 1.0 and m["onellatas_szazalek"] == 100.0


def test_merleg_elteres_minden_merve():
    m = energiamerleg(pv_kw=4.0, akku_kw=1.0, halozat_kw=0.0, haz_kw=2.8, van_pv=True, van_akku=True)
    assert m["elteres_kw"] == 0.2 and m["szamolt"] is None and m["teljes"]


def test_merleg_napelem_nelkul():
    m = energiamerleg(pv_kw=None, akku_kw=None, halozat_kw=1.2, haz_kw=None)
    assert m["haz_kw"] == 1.2 and m["pv_kw"] == 0.0 and m["onellatas_szazalek"] == 0.0


def test_merleg_hiányos():
    m = energiamerleg(pv_kw=None, akku_kw=None, halozat_kw=None, haz_kw=None, van_pv=True)
    assert not m["teljes"] and m["haz_kw"] is None and m["egyeb_kw"] is None


# --- energiatároló ---

T0 = datetime(2026, 12, 22, 0, 0, tzinfo=timezone.utc)


def _arak(lista):
    return {T0 + timedelta(minutes=15 * i): a for i, a in enumerate(lista)}


def test_akku_merites_teljesitmeny_korlat():
    # 3 kW-os alapterhelés, de az inverter csak 1 kW-tal merít: a 0,6 kWh hasznos energia 2,4 negyedre elég (nem 0,8-ra)
    arak = _arak([90, 95, 99, 20])
    kw = dict(soc=16, min_soc=10, kapacitas_kwh=10, alap={}, alap_kw=3.0, tobblet={}, tobblet_ar=None, hatasfok=1.0,
              kopas_ft=0, kisut_hatasfok=1.0)
    assert EL.akku_dontes(arak, T0, **kw)[0] == "tartas"  # korlát nélkül a két legdrágább negyedre jut
    assert EL.akku_dontes(arak, T0, kisuto_kw=1.0, **kw)[0] == "onfogyasztas"  # 1 kW-tal mindhárom drágára jut


def test_akku_merites_hatasfok():
    # 0,5 kWh tárolt, 50 % merítési hatásfokkal 0,25 kWh jut a házba: csak a legdrágább negyedre (1 kW-os alap)
    arak = _arak([95, 99, 20, 20])
    kw = dict(soc=15, min_soc=10, kapacitas_kwh=10, alap={}, alap_kw=1.0, tobblet={}, tobblet_ar=None, hatasfok=1.0, kopas_ft=0)
    assert EL.akku_dontes(arak, T0, kisut_hatasfok=1.0, **kw)[0] == "onfogyasztas"
    assert EL.akku_dontes(arak, T0, kisut_hatasfok=0.5, **kw)[0] == "tartas"


pytest.importorskip("homeassistant")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_biztonsag_054 import ES, MOST, St, arak, frissit, koord  # noqa: E402
import test_koordinator_vezerles as V  # noqa: E402

from custom_components.hu_energia_utemezo.koordinator import UtemezoKoordinator  # noqa: E402
from custom_components.hu_energia_utemezo.motor.terv import Terv  # noqa: E402
from custom_components.hu_energia_utemezo.motor.vegrehajt import Allapot  # noqa: E402


def test_altalanos_szabalyozo_wattban():
    allapot = {"switch.p": St("off"), "number.p": St("3000", min=500, max=3000, step=100, unit_of_measurement="W")}
    k = V.koord({"kapcsolo": "switch.p", "szabalyozo_entitas": "number.p", "teljesitmeny_kw": 3.0}, allapot, {"s": True})
    k.allapot["s"] = Allapot()
    V.fut(k, Terv("s", [V.MOST], most=True, ok="legolcsobb", kw_negyed=[1.77]))
    assert k.hass.hivasok[:2] == [("number", "set_value", 1700.0), ("switch", "turn_on", None)]


def test_altalanos_szabalyozo_kis_valtozasra_nem_allit():
    allapot = {"switch.p": St("on"), "number.p": St("1700", min=500, max=3000, step=100, unit_of_measurement="W")}
    k = V.koord({"kapcsolo": "switch.p", "szabalyozo_entitas": "number.p", "teljesitmeny_kw": 3.0}, allapot, {"s": True})
    V.fut(k, Terv("s", [V.MOST], most=True, ok="legolcsobb", kw_negyed=[1.75]))  # 1700 W: ugyanaz a lépés
    assert k.hass.hivasok == []
    V.fut(k, Terv("s", [V.MOST], most=True, ok="legolcsobb", kw_negyed=[2.25]))
    assert k.hass.hivasok == [("number", "set_value", 2200.0)]


def test_auto_egy_fazison_haromfazisu_hazban():
    # 3 fázisú ház, az autó az L1-re kötve: 2,3 kW = 10 A (korábban a ház fázisszámával 3,33 A → 6 A lett volna)
    allapot = {"switch.t": St("off"), "number.aram": St("16", min=6, max=16, unit_of_measurement="A")}
    k = V.koord({"kapcsolo": "switch.t", "aram_entitas": "number.aram", "teljesitmeny_kw": 3.7, "eszkoz_fazis": "l1"},
                allapot, {"s": True})
    k.config_entry.data["fazis"] = "3"
    k.allapot["s"] = Allapot()
    V.fut(k, Terv("s", [V.MOST], most=True, ok="legolcsobb", kw_negyed=[2.3]))
    assert k.hass.hivasok[0] == ("number", "set_value", 10)


def test_min_kw_szabalyozobol():
    allapot = {"sensor.ar": arak(), "number.p": St("3000", min=500, max=3000, step=100, unit_of_measurement="W")}
    k = koord({}, {"x": ES}, allapot)
    assert k._min_kw({"szabalyozo_entitas": "number.p", "teljesitmeny_kw": 3}, "bojler") == 0.5
    assert k._min_kw({"min_kw": 2.0}, "auto") == 2.0 and k._min_kw({}, "auto") == 1.38 and k._min_kw({}, "fogyaszto") is None


def test_korhatasfok_kulon_adatokbol():
    assert UtemezoKoordinator._korhatasfok({"tolt_hatasfok": 95, "kisut_hatasfok": 90}) == pytest.approx(0.855)
    assert UtemezoKoordinator._korhatasfok({"kor_hatasfok": 88}) == pytest.approx(0.88)


def test_koordinator_energiamerleg():
    W = {"unit_of_measurement": "W"}
    fo = {"haz_teljesitmeny": "sensor.haz", "vetel": "sensor.v", "pv_teljesitmeny": "sensor.pv",
          "akku_teljesitmeny": "sensor.ak", "akku_tolt_pozitiv": False}
    allapot = {"sensor.ar": arak(), "sensor.haz": St(2000, **W), "sensor.v": St(500, **W), "sensor.pv": St(3000, **W),
               "sensor.ak": St(-1500, **W)}  # a mérő merítéskor pozitív: −1,5 = töltés 1,5 kW
    k = koord(fo, {"x": ES}, allapot)
    d = frissit(k)
    m = d["merleg"]
    assert m["akku_kw"] == 1.5 and m["halozat_kw"] == 0.5 and m["elteres_kw"] == 0.0 and m["onellatas_szazalek"] == 75.0
