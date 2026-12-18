"""0.4.1: ár nélküli határidős terv, a futó gép foglalása, kikapcsolás tartása érvényes terv nélkül, nullával osztás."""

from datetime import datetime, timedelta

from motor.terv import NEGYED, Ar, Eszkoz, tervez
from motor.vegrehajt import Allapot, lepes, uj_ciklus

T0 = datetime(2026, 12, 17, 22, 0)
H = datetime(2026, 12, 18, 7, 0)


def _arak(n=40, ar=50.0):
    return [Ar(T0 + NEGYED * k, ar) for k in range(n)]


def test_ar_nelkul_hatarido_elott_tervez():
    t = tervez([], T0, [Eszkoz("a", "Autó", "auto", 7.4, 14.8, hatarido=H)])[0]
    assert t.ok == "ar_nelkul" and len(t.negyedek) == 8 and t.koltseg_ft == 0 and t.atlag_ar is None
    assert t.negyedek[-1] + NEGYED == H and not t.most  # 0.4.2: a határidő előtti utolsó negyedórák, nem azonnal


def test_ar_nelkul_hatarido_nelkul_nem_tervez():
    t = tervez([], T0, [Eszkoz("a", "Autó", "auto", 7.4, 14.8)])[0]
    assert t.ok == "nincs_ar" and not t.negyedek and not t.most


def test_ar_nelkul_szukos_hatarido_nem_fer():
    t = tervez([], T0, [Eszkoz("a", "Autó", "auto", 7.4, 40.0, hatarido=T0 + timedelta(hours=1))])[0]
    assert t.ok == "nem_fer" and len(t.negyedek) == 4 and t.hiany_kwh > 0


def test_futo_gep_foglalja_a_korlatot():
    # 7,36 kW korlát; a futó mosogatógép (2 kW) még 1 óráig foglal: a következő negyedórákban 5,36 kW marad
    fog = {T0 + NEGYED * k: 2.0 for k in range(1, 5)}
    e = Eszkoz("a", "Autó", "auto", 7.4, 3.0, hatarido=H, min_kw=1.4)
    ar = [Ar(T0 + NEGYED * k, 10.0 if 1 <= k <= 4 else 90.0) for k in range(36)]
    t = tervez(ar, T0, [e], korlat_kw=7.36, alap_kw=0.0, most_haz_kw=0.0, foglalas=fog)[0]
    assert t.negyedek[0] == T0 + NEGYED and t.kw_negyed[0] == 5.36
    t2 = tervez(ar, T0, [e], korlat_kw=7.36, alap_kw=0.0, most_haz_kw=0.0)[0]
    assert t2.kw_negyed[0] == 7.36  # foglalás nélkül a teljes keretet kapná


def test_tobblet_teli_korlat_nem_oszt_nullaval():
    e = Eszkoz("a", "Autó", "auto", 7.4, 5.0, hatarido=H, min_kw=1.4)
    t = tervez(_arak(), T0, [e], korlat_kw=7.36, most_haz_kw=7.36, tobblet_kw=2.0, tobblet_ar=5.0)[0]
    assert T0 not in t.negyedek and t.negyedek  # a mostani negyedben nincs hely, később tölt


def L(a, perc, **kw):
    alap = dict(terv_most=True, kw_most=3.0, darabolhato=True, negyedek=4, bekapcsolva=True, dt_s=60, van_ar=True, turelem=timedelta(0))
    return lepes(a, T0 + timedelta(minutes=perc), **(alap | kw))


def test_ervenyes_terv_nelkul_nem_kapcsol_ki():
    a = Allapot()
    uj_ciklus(a, H)
    assert L(a, 0, bekapcsolva=False) == "be" and a.sajat
    assert L(a, 1, terv_most=False, van_ar=False) is None and a.sajat  # kiesett az árgörbe: megy tovább
    assert L(a, 2, terv_most=False, van_ar=True) == "ki" and not a.sajat  # visszajött: a terv szerint kikapcsol


def test_ismeretlen_kapcsoloallapot_nem_kezi_kozbenyulas():
    # töltőáram-number 6 A minimummal: a minimumon töltés nem „ki” (bekapcsolva=None)
    a = Allapot()
    uj_ciklus(a, H)
    assert L(a, 0, bekapcsolva=None) == "be"
    assert L(a, 1, bekapcsolva=None) is None and a.sajat and not a.felulirva
