"""0.4.4: a menő eszköz visszakapja a saját fogyasztását a mért napelem-többletből (nem kapcsol ki-be)."""

from datetime import datetime, timedelta

from motor.terv import NEGYED, Ar, Eszkoz, tervez
from motor.vegrehajt import Allapot, lepes, minido

T = datetime(2026, 12, 18, 12, 0)
H = T + timedelta(hours=14)
# most drága (60), este olcsó (20): többlet nélkül az este a legolcsóbb, többlettel (5 Ft átvételi ár) a mostani
ARAK = [Ar(T + NEGYED * i, 60.0 if i < 8 else 20.0) for i in range(60)]


def bojler(**kw):
    return Eszkoz("b", "Bojler", "bojler", 2.0, 4.0, hatarido=H, **kw)


def test_meno_eszkoz_bent_marad_amig_van_mert_tobblet():
    # 3 kW többlet volt, a bojler (2 kW) megy: a mérő már csak 1 kW-ot mutat
    t = tervez(ARAK, T, [bojler()], tobblet_kw=1.0, tobblet_ar=5.0)[0]
    assert not t.most  # visszaadás nélkül a fele hálózatból menne: az este olcsóbb → kikapcsolna
    t = tervez(ARAK, T, [bojler(most_megy_kw=2.0)], tobblet_kw=1.0, tobblet_ar=5.0)[0]
    assert t.most and t.ok == "tobblet"


def test_nulla_mert_tobbletnel_nincs_visszaadas():
    t = tervez(ARAK, T, [bojler(most_megy_kw=2.0)], tobblet_kw=0.0, tobblet_ar=5.0)[0]
    assert not t.most  # nem tudni, mennyit fedez a nap: a terv szerint kikapcsol


def test_a_visszaadas_csak_a_sajat_eszkoze():
    # a bojler megy (2 kW), a mérő 1 kW többletet mutat: a másik eszköznek csak ez az 1 kW jut
    masik = Eszkoz("a", "Akku", "akku", 2.0, 4.0, hatarido=H)
    t = {x.azon: x for x in tervez(ARAK, T, [bojler(most_megy_kw=2.0), masik], tobblet_kw=1.0, tobblet_ar=5.0)}
    assert t["b"].most and not t["a"].most
    # a sorrend sem számít: ha a másik kerül előre (korábbi határidő), a bojler akkor is megtartja a sajátját
    masik2 = Eszkoz("a", "Akku", "akku", 1.0, 4.0, hatarido=H - timedelta(hours=1))
    t = {x.azon: x for x in tervez(ARAK, T, [bojler(most_megy_kw=2.0), masik2], tobblet_kw=1.0, tobblet_ar=5.0)}
    assert t["a"].most and t["b"].most


def test_tobblet_nem_leng_fel_orat():
    # a nap 3 kW többletet ad; a bekapcsolt bojler 2 kW-ot megeszik belőle (a mérő 1 kW-ot mutat)
    a, be, valtasok = Allapot(), False, []
    for perc in range(31):
        most = T + timedelta(minutes=perc)
        kell, tilos = minido(a, most)
        e = bojler(most_kell=kell, most_tilos=tilos, most_megy_kw=2.0 if a.sajat else 0.0)
        terv = tervez(ARAK, most, [e], tobblet_kw=1.0 if be else 3.0, tobblet_ar=5.0)[0]
        p = lepes(a, most, terv_most=terv.most, kw_most=2.0, darabolhato=True, negyedek=len(terv.negyedek),
                  bekapcsolva=be, dt_s=60, van_ar=True)
        if p:
            be = p == "be"
            valtasok.append((perc, p))
    assert valtasok == [(0, "be")]  # 0.4.3-ban: be, ki, be, ki… 5 percenként
