"""0.2: végrehajtás – csak a sajátját kapcsolja ki, kézi közbenyúlás, egyszeri futás, leadott energia."""

from datetime import datetime, timedelta

from motor.vegrehajt import Allapot, aram_a, lepes, uj_ciklus

T0 = datetime(2026, 12, 17, 22, 0)
H = datetime(2026, 12, 18, 7, 0)


def L(a, perc, **kw):
    # a 0.4.3-as türelmi idő nélkül: ezek a tesztek az alapszabályokat nézik (az újakat: test_javitasok_043)
    alap = dict(terv_most=True, kw_most=3.0, darabolhato=True, negyedek=4, bekapcsolva=False, dt_s=60, van_ar=True, turelem=timedelta(0))
    return lepes(a, T0 + timedelta(minutes=perc), **(alap | kw))


def test_darabolhato_be_ki_csak_a_sajatot():
    a = Allapot()
    uj_ciklus(a, H)
    assert L(a, 0) == "be" and a.sajat
    assert L(a, 1, bekapcsolva=True) is None and abs(a.kesz_kwh - 0.05) < 1e-9
    assert L(a, 2, terv_most=False, bekapcsolva=True) == "ki" and not a.sajat
    b = Allapot()
    assert L(b, 0, terv_most=False, bekapcsolva=True) is None  # nem ő kapcsolta be: nem kapcsolja ki
    assert L(b, 1, terv_most=True, bekapcsolva=True) is None and not b.sajat  # kézzel megy: nem veszi át


def test_kezi_kozbenyulas_a_ciklus_vegeig():
    a = Allapot()
    uj_ciklus(a, H)
    assert L(a, 0) == "be"
    assert L(a, 1, bekapcsolva=True) is None  # bekapcsolva látta
    assert L(a, 2, bekapcsolva=False) is None and a.felulirva and not a.sajat
    assert L(a, 2) is None  # ugyanebben a ciklusban nem kapcsol újra
    uj_ciklus(a, H + timedelta(days=1))
    assert L(a, 3) == "be"


def test_egyszeri_futas():
    a = Allapot()
    uj_ciklus(a, H)
    assert L(a, 0, darabolhato=False, negyedek=2) == "be" and a.fut_ig == T0 + timedelta(minutes=30)
    assert L(a, 10, darabolhato=False, terv_most=False, bekapcsolva=True) is None  # fut, a terv nem állítja le
    assert L(a, 30, darabolhato=False, bekapcsolva=True) == "ki" and a.kesz
    assert L(a, 31, darabolhato=False) is None  # kész: a ciklusban nem indul újra


def test_nyomogomb_es_nincs_ar():
    a = Allapot()
    uj_ciklus(a, H)
    assert L(a, 0, van_ar=False) is None
    assert L(a, 0, darabolhato=False, bekapcsolva=None) == "be"
    assert L(a, 5, darabolhato=False, bekapcsolva=None) is None and a.sajat  # gombnál nincs állapot: nem „kézi ki”


def test_mentes_betoltes_es_aram():
    a = Allapot(True, H, 1.25, T0, False, False)
    assert Allapot.betolt(a.adat()) == a and Allapot.betolt(None) == Allapot()
    assert aram_a(7.36, 1) == 32 and aram_a(1.0, 1, min_a=6) == 6 and aram_a(11.0, 3, max_a=16) == 15
