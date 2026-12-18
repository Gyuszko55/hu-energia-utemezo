"""A tervező: legolcsóbb negyedórák a határidő előtt, összefüggő futás, korlát, többlet, azonnal, akku."""

from datetime import datetime, timedelta

import pytest

from motor.terv import NEGYED, Ar, Eszkoz, akku_mod, negyed_szam, tervez

T0 = datetime(2026, 12, 17, 20, 0)
Q = lambda i: T0 + timedelta(minutes=15 * i)


def gorbe(arak):
    return [Ar(Q(i), a) for i, a in enumerate(arak)]


# 20:00-tól: 4 drága (40), 8 olcsó (30), 4 drága (40), 4 nagyon olcsó (20)
G = gorbe([40] * 4 + [30] * 8 + [40] * 4 + [20] * 4)


def test_negyed_szam():
    assert negyed_szam(7.0, 7.0) == 4 and negyed_szam(7.1, 7.0) == 5 and negyed_szam(0, 7) == 0


def test_darabolhato_a_legolcsobb_negyedekbe():
    t = tervez(G, T0, [Eszkoz("ev", "Autó", "auto", 7.0, 14.0)])[0]  # 8 negyed
    assert t.ok == "legolcsobb" and len(t.negyedek) == 8
    assert set(t.negyedek) == {Q(i) for i in range(16, 20)} | {Q(i) for i in range(4, 8)}
    assert t.koltseg_ft == pytest.approx(7 * 20 + 7 * 30) and not t.most and t.atlag_ar == 25.0
    assert t.most_koltseg_ft == pytest.approx(7 * 40 + 7 * 30)


def test_hatarido_elott():
    t = tervez(G, T0, [Eszkoz("ev", "Autó", "auto", 7.0, 7.0, hatarido=Q(12))])[0]
    assert t.negyedek == [Q(4), Q(5), Q(6), Q(7)] and t.ok == "legolcsobb"


def test_osszefuggo_futas():
    t = tervez(G, T0, [Eszkoz("mos", "Mosógép", "fogyaszto", 2.0, 3.0, darabolhato=False)])[0]  # 6 negyed egyben
    assert t.negyedek == [Q(i) for i in range(14, 20)]  # 40,40,20,20,20,20 = 160 < hat 30-as = 180


def test_nem_fer_bele():
    t = tervez(G, T0, [Eszkoz("ev", "Autó", "auto", 7.0, 21.0, hatarido=Q(2))])[0]
    assert t.ok == "nem_fer" and len(t.negyedek) == 2 and t.hiany_kwh == pytest.approx(17.5) and t.most


def test_azonnal_most_kezd():
    t = tervez(G, T0 + timedelta(minutes=5), [Eszkoz("ev", "Autó", "auto", 7.0, 7.0, azonnal=True)])[0]
    assert t.ok == "azonnal" and t.most and t.negyedek[0] == T0


def test_kismegszakito_korlat():
    # 32 A, 1 fázis ≈ 7,36 kW; alap 1 kW: egy 7 kW-os töltő nem fér el, egy 5 kW-os igen; két 3 kW-os egymás mellett nem
    assert tervez(G, T0, [Eszkoz("ev", "Autó", "auto", 7.0, 7.0)], korlat_kw=7.36, alap_kw=1.0)[0].ok == "nem_fer"
    a, b = tervez(G, T0, [Eszkoz("a", "A", "fogyaszto", 3.0, 3.0), Eszkoz("b", "B", "fogyaszto", 3.0, 3.0)],
                  korlat_kw=7.36, alap_kw=2.0)
    assert not set(a.negyedek) & set(b.negyedek)  # 2 + 3 + 3 > 7,36: nem egyszerre
    assert len(a.negyedek) == len(b.negyedek) == 4


def test_most_hazfogyasztas_foglal():
    t = tervez(G, T0, [Eszkoz("ev", "Autó", "auto", 5.0, 5.0, azonnal=True)], korlat_kw=7.36, alap_kw=1.0, most_haz_kw=4.0)[0]
    assert not t.most and t.negyedek[0] == Q(1)  # most a ház 4 kW-ot vesz: a töltő csak a következő negyedtől


def test_napelem_tobblet_most():
    gorbe2 = gorbe([30] * 4 + [25] * 12)
    t = tervez(gorbe2, T0, [Eszkoz("ev", "Autó", "auto", 4.0, 1.0)], tobblet_kw=4.0, tobblet_ar=5.25)[0]
    assert t.most and t.ok == "tobblet" and t.koltseg_ft == pytest.approx(5.25)


def test_nincs_ar_es_nincs_igeny():
    assert tervez([], T0, [Eszkoz("ev", "Autó", "auto", 7.0, 7.0)])[0].ok == "nincs_ar"
    assert tervez(G, T0, [Eszkoz("ev", "Autó", "auto", 7.0, 0.0)])[0].ok == "nincs_igeny"


def test_azonnal_es_hatarido_elobb_kap_kapacitast():
    ev = Eszkoz("ev", "Autó", "auto", 5.0, 5.0)
    sur = Eszkoz("sur", "Sürgős", "fogyaszto", 5.0, 5.0, hatarido=Q(8))
    a, b = tervez(G, T0, [ev, sur], korlat_kw=7.36, alap_kw=1.0)
    assert a.azon == "sur" and a.negyedek == [Q(4), Q(5), Q(6), Q(7)] and not set(b.negyedek) & set(a.negyedek)


def test_akku_mod():
    tolt = tervez(G, Q(16), [Eszkoz("akku", "Akku", "akku", 3.0, 3.0)])[0]
    assert akku_mod(G, Q(16), 30, 10, tolt)[0] == "toltes"
    assert akku_mod(G, T0, 10, 10, None)[0] == "tartas"
    assert akku_mod(G, T0, 50, 10, None, tobblet_kw=2)[0] == "onfogyasztas"
    assert akku_mod(G, Q(4), 50, 10, None)[0] == "tartas"  # olcsó sávban tartogat a drágára
    assert akku_mod(G, T0, 50, 10, None)[0] == "onfogyasztas"  # drága most: merít


def test_hatarido_igeny_indoklas():
    from motor.terv import igeny_kwh, indoklas, kovetkezo_hatarido
    assert kovetkezo_hatarido(T0, 7) == datetime(2026, 12, 18, 7, 0)
    assert kovetkezo_hatarido(T0, 22) == datetime(2026, 12, 17, 22, 0)
    assert igeny_kwh("auto", soc=40, cel_soc=80, kapacitas=60, fix_kwh=None, hatasfok=0.9) == pytest.approx(26.667)
    assert igeny_kwh("fogyaszto", soc=None, cel_soc=None, kapacitas=None, fix_kwh=1.2) == 1.2
    assert igeny_kwh("auto", soc=None, cel_soc=80, kapacitas=60, fix_kwh=None) is None
    t = tervez(G, T0, [Eszkoz("ev", "Autó", "auto", 7.0, 14.0)])[0]
    s = indoklas(t, "Autó", Q(20))
    assert s.startswith("Autó: vár 21:00-ig") and "350 Ft" in s and "140 Ft-tal olcsóbb" in s


def test_autotolto_visszaveszi_az_aramot():
    # 7,4 kW-os töltő, 32 A × 230 V = 7,36 kW, alap 1 kW: 6,36 kW-tal tölt (min. 1,4 kW = 6 A)
    t = tervez(G, T0, [Eszkoz("ev", "Autó", "auto", 7.4, 6.36, min_kw=1.4)], korlat_kw=7.36, alap_kw=1.0)[0]
    assert t.ok == "legolcsobb" and t.kw_negyed == [6.36] * 4 and t.hiany_kwh == 0
    assert set(t.negyedek) == {Q(i) for i in range(16, 20)}


def test_tobblet_csak_egyszer_osztodik_ki():
    gorbe2 = gorbe([30] * 4 + [25] * 12)
    a, b = tervez(gorbe2, T0, [Eszkoz("a", "A", "fogyaszto", 3.0, 0.75), Eszkoz("b", "B", "fogyaszto", 2.0, 0.5)],
                  tobblet_kw=3.0, tobblet_ar=5.0)
    assert a.ok == "tobblet" and a.koltseg_ft == pytest.approx(3.75)
    assert b.ok == "legolcsobb" and not b.most  # a többletet az A már elvitte: B a 25-ös sávra vár



def test_hatarido_nelkuli_es_hatarideju_vegyesen():
    # 0.4.6: időzónás határidő mellett a határidő nélküli eszköz nem állítja le a rendezést
    from datetime import timezone
    t0 = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
    ki = tervez([Ar(t0 + NEGYED * k, 50.0) for k in range(8)], t0,
                [Eszkoz("b", "B", "fogyaszto", 1.0, 0.5), Eszkoz("a", "A", "fogyaszto", 1.0, 0.5, hatarido=t0 + NEGYED * 8)])
    assert [t.azon for t in ki] == ["a", "b"]
