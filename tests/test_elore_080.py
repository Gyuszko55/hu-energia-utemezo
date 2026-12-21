"""0.8.0: napelem-előrejelzés, fogyasztási profil, gazdaságos energiatároló, és ezek a tervezőben."""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hu_energia_utemezo"))
from motor import elore as EL  # noqa: E402
from motor.terv import NEGYED, Ar, Eszkoz, indoklas, tervez  # noqa: E402

T0 = datetime(2026, 6, 22, 6, 0, tzinfo=timezone.utc)
BP = ZoneInfo("Europe/Budapest")


def Q(i):
    return T0 + NEGYED * i


# --- napelem-előrejelzés beolvasása ---

def test_solcast():
    attr = {"detailedForecast": [{"period_start": "2026-06-22T06:00:00+00:00", "pv_estimate": 2.0},
                                 {"period_start": "2026-06-22T06:30:00+00:00", "pv_estimate": 4.0}]}
    pv = EL.pv_negyedek(EL.pv_pontok(attr))
    assert pv == {Q(0): 2.0, Q(1): 2.0, Q(2): 4.0, Q(3): 4.0}


def test_watts_es_szorzo():
    attr = {"watts": {"2026-06-22T08:00:00+02:00": 3000, "2026-06-22T09:00:00+02:00": 1000}}
    pv = EL.pv_negyedek(EL.pv_pontok(attr), 0.5)
    assert pv[Q(0)] == 1.5 and pv[Q(3)] == 1.5 and pv[Q(4)] == 0.5 and Q(8) not in pv


def test_altalanos_es_hibas_pontok():
    attr = {"forecast": [{"datetime": "2026-06-22T06:00:00Z", "watts": 1500}, {"datetime": "rossz", "kw": 1},
                         {"datetime": "2026-06-22T06:15:00", "kw": 1}, {"t": "2026-06-22T06:15:00+00:00", "kw": "nan"}]}
    assert EL.pv_pontok(attr) == [(Q(0), 1.5)]  # időzóna nélküli és nem szám kimarad
    assert EL.pv_pontok({}) == [] and EL.pv_negyedek([]) == {}


def test_hezag_nem_nyulik():
    p = [(Q(0), 2.0), (Q(0) + timedelta(hours=5), 2.0)]
    pv = EL.pv_negyedek(p)
    assert Q(3) in pv and Q(4) not in pv


def test_tobblet_elore():
    pv = {Q(0): 3.0, Q(1): 3.0, Q(2): 0.2}
    assert EL.tobblet_elore(pv, {Q(1): 1.0}, 0.5, Q(0)) == {Q(1): 2.0}  # a mostani negyed és a hiány kimarad


# --- fogyasztási profil ---

def test_profil_felso_negyed_es_min_nap():
    pontok = []
    for nap in range(4):
        t = datetime(2026, 12, 10 + nap, 17, 0, tzinfo=timezone.utc)  # helyi 18 óra
        pontok.append((t, [0.4, 0.6, 0.8, 2.0][nap]))
    pontok.append((datetime(2026, 12, 10, 3, 0, tzinfo=timezone.utc), 0.3))  # csak egy nap: kimarad
    pr = EL.profil(pontok, BP)
    assert pr == {18: 1.1}  # 0,4 0,6 0,8 2,0 → 75 %: 0,8 + (2,0−0,8)·0,25 = 1,1


def test_alap_negyedek():
    q = [datetime(2026, 12, 10, 17, 0, tzinfo=timezone.utc), datetime(2026, 12, 10, 18, 0, tzinfo=timezone.utc)]
    assert EL.alap_negyedek({18: 1.1}, q, BP) == {q[0]: 1.1}


# --- tervező: profil és előrejelzés ---

def test_profil_a_korlatban():
    g = [Ar(Q(i), 50.0 - i) for i in range(4)]  # a későbbi az olcsóbb
    e = Eszkoz("a", "A", "fogyaszto", 3.0, 0.75, hatarido=Q(4))
    t = tervez(g, T0, [e], korlat_kw=4.0, alap_kw=0.5, most_haz_kw=0.5)[0]
    assert t.negyedek == [Q(3)]
    t = tervez(g, T0, [e], korlat_kw=4.0, alap_kw=0.5, most_haz_kw=0.5, alap_q={Q(3): 2.0})[0]
    assert t.negyedek == [Q(2)]  # a 3. negyedben a profil szerint nem fér el


def test_elore_a_napos_negyedekre_tesz():
    g = [Ar(Q(i), 60.0) for i in range(8)]
    g[1] = Ar(Q(1), 40.0)
    e = Eszkoz("b", "Bojler", "bojler", 2.0, 1.0, hatarido=Q(8))  # 2 negyed
    t = tervez(g, T0, [e])[0]
    assert Q(1) in t.negyedek and t.nap_kwh == 0
    t = tervez(g, T0, [e], elore={Q(5): 2.5, Q(6): 1.0}, tobblet_ar=8.0)[0]
    assert t.negyedek == [Q(5), Q(6)] and t.nap_kwh == 0.75  # Q5: 8 Ft, Q6: félig napos 34 Ft < Q1 40 Ft
    assert "napelemről" in indoklas(t, "Bojler", Q(8), timezone.utc)


def test_elore_osztoznak():
    g = [Ar(Q(i), 60.0) for i in range(4)]
    es = [Eszkoz("a", "A", "fogyaszto", 2.0, 0.5, hatarido=Q(4)), Eszkoz("b", "B", "fogyaszto", 2.0, 0.5, hatarido=Q(4))]
    t = {x.azon: x for x in tervez(g, T0, es, elore={Q(2): 2.0}, tobblet_ar=0.0)}
    assert (t["a"].negyedek == [Q(2)]) != (t["b"].negyedek == [Q(2)])  # csak egyiknek jut a napos negyed
    assert round(t["a"].nap_kwh + t["b"].nap_kwh, 3) == 0.5


# --- energiatároló ---

def _arak(lista):
    return {Q(i): a for i, a in enumerate(lista)}


def test_akku_drágában_merit():
    m, why = EL.akku_dontes(_arak([90, 30, 30, 30]), T0, soc=80, min_soc=10, kapacitas_kwh=10, alap={}, alap_kw=0.5,
                            tobblet={}, tobblet_ar=None, hatasfok=0.9, kopas_ft=20)
    assert m == "onfogyasztas" and "megéri" in why  # küszöb 30/0,9+20 = 53 < 90


def test_akku_nem_eri_meg():
    m, why = EL.akku_dontes(_arak([50, 30, 30, 30]), T0, soc=80, min_soc=10, kapacitas_kwh=10, alap={}, alap_kw=0.5,
                            tobblet={}, tobblet_ar=None, hatasfok=0.9, kopas_ft=20)
    assert m == "tartas" and "nem éri meg" in why


def test_akku_a_dragabbra_tartogat():
    # kevés energia (0,5 kWh ≈ 2 negyed 1 kW-os alapterhelésnél): a két legdrágább negyedre jut, a mostanira nem
    m, why = EL.akku_dontes(_arak([70, 95, 99, 20]), T0, soc=15, min_soc=10, kapacitas_kwh=10, alap={}, alap_kw=1.0,
                            tobblet={}, tobblet_ar=None, hatasfok=0.9, kopas_ft=0)
    assert m == "tartas" and "drágább" in why


def test_akku_napelem_olcso_visszatoltes():
    # holnap délben várható többlet (átvételi ár 5 Ft): a tárolt energia olcsón visszatölthető → 50 Ft-nál is merít
    m, _ = EL.akku_dontes(_arak([50, 45, 45, 45]), T0, soc=80, min_soc=10, kapacitas_kwh=10, alap={}, alap_kw=0.5,
                          tobblet={Q(2): 3.0}, tobblet_ar=5.0, hatasfok=0.9, kopas_ft=20)
    assert m == "onfogyasztas"
