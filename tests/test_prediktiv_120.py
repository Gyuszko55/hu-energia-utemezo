"""1.2.0: előretekintő energiatároló-stratégia, 24 órás töltöttség-előrejelzés, előrejelzés–tény összevetés,
hétköznapi/hétvégi profil."""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hu_energia_utemezo"))
from motor import elore as EL  # noqa: E402
from motor import osszevetes as O  # noqa: E402
from motor.akku import akku_strategia  # noqa: E402

T0 = datetime(2026, 12, 22, 0, 0, tzinfo=timezone.utc)
BP = ZoneInfo("Europe/Budapest")


def Q(i):
    return T0 + timedelta(minutes=15 * i)


def _arak(lista):
    return {Q(i): a for i, a in enumerate(lista)}


ALAP = dict(min_soc=10, kapacitas_kwh=10, alap={}, alap_kw=1.0, tobblet_ar=5.0, hatasfok=1.0, kopas_ft=0,
            kisut_hatasfok=1.0, tolt_hatasfok=1.0)


def test_napelem_visszatoltes_elott_is_merit():
    # 0,5 kWh tárolt (soc 15 %); 4 drága negyed (1 kWh kellene), utána a napelem visszatölt. A korábbi modell a
    # visszatöltést nem látta: csak a 2 legdrágábbra osztott. Most: a 2. negyed után 4 kW többlet jön → mindre jut.
    arak = _arak([90, 95, 20, 20, 92, 93] + [20] * 10)
    nap = {Q(2): 4.0, Q(3): 4.0}
    kw = ALAP | {"kopas_ft": 50}  # küszöb: 5 (napelem) + 50 = 55, napelem nélkül 20 + 50 = 70 Ft/kWh
    s = akku_strategia(arak, T0, soc=15, tobblet=nap, **kw)
    assert set(s.merites) == {Q(0), Q(1), Q(4), Q(5)} and s.mod == "onfogyasztas"
    s2 = akku_strategia(arak, T0, soc=15, tobblet={}, **kw)  # napelem nélkül: csak a két legdrágább
    assert set(s2.merites) == {Q(1), Q(5)} and s2.mod == "tartas"


def test_toltottseg_soha_nem_megy_a_minimum_ala():
    arak = _arak([99, 98, 97, 96, 95, 94, 93, 92] * 4)
    s = akku_strategia(arak, T0, soc=30, tobblet={}, **ALAP | {"alap_kw": 3.0})
    assert min(v for _, v in s.palya) >= 10 - 1e-6
    assert s.merites_kwh == pytest.approx(2.0, abs=0.01)  # (30 − 10) % × 10 kWh


def test_napelem_altal_fedezett_negyedben_nem_merit():
    arak = _arak([90, 90, 90, 90])
    s = akku_strategia(arak, T0, soc=80, tobblet={Q(0): 2.0}, **ALAP)
    assert Q(0) not in s.merites and s.mod == "onfogyasztas" and "napelem" in s.miert


def test_tervezett_halozati_toltes_negyedeben_nem_merit_es_tolt():
    arak = _arak([20, 20, 90, 90])
    s = akku_strategia(arak, T0, soc=10, tobblet={}, tolt_terv={Q(0): 4.0, Q(1): 4.0}, **ALAP)
    assert Q(0) not in s.merites and set(s.merites) == {Q(2), Q(3)}
    assert s.palya[1][1] == pytest.approx(30.0)  # 10 % + 2 × 1 kWh


def test_merites_teljesitmeny_es_kapacitas():
    arak = _arak([90] * 8)
    s = akku_strategia(arak, T0, soc=100, tobblet={}, kisuto_kw=0.5, **ALAP | {"alap_kw": 3.0})
    assert all(v == pytest.approx(0.125) for v in s.merites.values())  # 0,5 kW × ¼ óra
    s = akku_strategia(_arak([20, 20, 90]), T0, soc=95, tobblet={Q(0): 10.0}, tolto_kw=3.0, **ALAP)
    assert max(v for _, v in s.palya) == 100.0  # a kapacitásig tölt


def test_orankenti_palya():
    s = akku_strategia(_arak([90] * 96), T0, soc=50, tobblet={}, **ALAP)
    o = s.orankent()
    assert len(o) == 24 and o[0][0] == T0 + timedelta(hours=1)


# --- összevetés ---

def test_elore_befagyasztva_es_teny():
    rek: dict = {}
    most = T0 + timedelta(minutes=50)
    elore = {T0 + timedelta(hours=1, minutes=15 * i): 2.0 for i in range(4)}
    O.elore_rogzit(rek, elore, most)
    O.elore_rogzit(rek, {k: 9.0 for k in elore}, most)  # később érkező előrejelzés nem írja felül
    assert rek == {"2026-12-22T01": [2.0, None]}
    for p in range(60):
        O.teny_hozzaad(rek, T0 + timedelta(hours=1, minutes=p), 1.5, 60)
    assert rek["2026-12-22T01"][1] == pytest.approx(1.5)
    st = O.statisztika(rek, T0 + timedelta(hours=3))
    assert st["arany"] == 0.75 and st["torzitas_szazalek"] == 25.0 and st["mae_szazalek"] == 25.0 and st["orak"] == 1


def test_teny_hosszu_kiesest_nem_potol_es_tisztit():
    rek = {"2026-12-22T01": [1.0, None]}
    O.teny_hozzaad(rek, T0 + timedelta(hours=1), 2.0, 3600)
    assert rek["2026-12-22T01"][1] is None
    rek["2026-10-01T01"] = [1.0, 1.0]
    O.tisztit(rek, T0)
    assert list(rek) == ["2026-12-22T01"]


def test_orankenti_arany():
    rek = {}
    for d in range(6):
        k = O.kulcs(T0 - timedelta(days=d + 1) + timedelta(hours=11))
        rek[k] = [2.0, 1.6]
    assert O.orankenti_arany(rek, T0, timezone.utc) == {11: 0.8}


def test_profil_napfajta():
    pontok = []
    for d in range(14):
        t = datetime(2026, 12, 7, 12, tzinfo=BP) + timedelta(days=d)  # 12-07 hétfő
        pontok.append((t, 2.0 if t.weekday() >= 5 else 0.5))
    nf = EL.profil_napfajta(pontok, BP)
    assert nf["hetkoznap"][12] == 0.5 and nf["hetvege"][12] == 2.0
    szombat = datetime(2026, 12, 26, 12, tzinfo=BP)
    q = EL.alap_negyedek({12: 1.0, 13: 0.7}, [szombat, szombat + timedelta(hours=1)], BP, nf)
    assert q == {szombat: 2.0, szombat + timedelta(hours=1): 0.7}


pytest.importorskip("homeassistant")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_biztonsag_054 import ES, MOST, St, arak, frissit, koord  # noqa: E402


def test_koordinator_akku_palya_es_osszevetes():
    es = {"tipus": "akku", "teljesitmeny_kw": 3.0, "soc_entitas": "sensor.soc", "kapacitas_kwh": 10, "cel_soc": 80,
          "min_soc": 10, "hatarido": "20:00:00"}
    t0 = MOST.replace(minute=0)
    pv = {"detailedForecast": [{"period_start": (t0 + timedelta(hours=h)).isoformat(), "pv_estimate": 3.0} for h in range(1, 4)]}
    W = {"unit_of_measurement": "W"}
    fo = {"pv_elorejelzes": "sensor.pvf", "pv_teljesitmeny": "sensor.pv", "haz_teljesitmeny": "sensor.haz", "vetel": "sensor.v"}
    allapot = {"sensor.ar": arak(), "sensor.soc": St(60), "sensor.pvf": St("1", **pv), "sensor.pv": St(1000, **W),
               "sensor.haz": St(800, **W), "sensor.v": St(0, **W)}
    k = koord(fo, {"a": es}, allapot)
    d = frissit(k)
    st = d["eszkozok"]["a"]["akku_strategia"]
    assert len(st["soc_elore"]) == 10 and st["soc_min_24h"] >= 10  # a görbe 40 negyed = 10 óra
    assert "2026-12-17T13" in k._ossz["pv"] and k._ossz["pv"]["2026-12-17T13"][0] == pytest.approx(3.0)
    assert k._adat()["osszevetes"]["pv"]
    k._profil = {h: 0.6 for h in range(24)}
    frissit(k, MOST + timedelta(minutes=1))
    assert k._ossz["alap"]["2026-12-17T13"] == [0.6, None]
