"""0.4.3: minimális be- és kikapcsolási idő, türelmi idő a bekapcsolás után, sikertelen kapcsolás."""

from datetime import datetime, timedelta

from motor.terv import NEGYED, Ar, Eszkoz, tervez
from motor.vegrehajt import MIN_BE, MIN_KI, TURELEM, Allapot, lepes, minido, uj_ciklus

T0 = datetime(2026, 12, 17, 22, 0)
H = datetime(2026, 12, 18, 7, 0)


def L(a, perc, **kw):
    alap = dict(terv_most=True, kw_most=3.0, darabolhato=True, negyedek=4, bekapcsolva=True, dt_s=60, van_ar=True)
    return lepes(a, T0 + timedelta(minutes=perc), **(alap | kw))


def uj():
    a = Allapot()
    uj_ciklus(a, H)
    return a


def test_alapertekek():
    assert MIN_BE == MIN_KI == timedelta(minutes=5) and TURELEM == timedelta(minutes=2)


def test_minido_bekapcsolas_es_kikapcsolas_utan():
    a = uj()
    assert minido(a, T0) == (False, False)
    assert L(a, 0, bekapcsolva=False) == "be"
    assert minido(a, T0 + timedelta(minutes=4)) == (True, False)  # nemrég kapcsolt be: maradjon
    assert minido(a, T0 + timedelta(minutes=5)) == (False, False)
    L(a, 1)
    assert L(a, 6, terv_most=False) == "ki"
    assert minido(a, T0 + timedelta(minutes=7)) == (False, True)  # nemrég kapcsolt ki: még ne induljon
    assert minido(a, T0 + timedelta(minutes=7), azonnal=True) == (False, False)  # kézi kérés: nem vár
    assert minido(a, T0 + timedelta(minutes=11)) == (False, False)


def test_minido_nem_megszakithato_futasra_nem_vonatkozik():
    a = uj()
    assert L(a, 0, darabolhato=False, bekapcsolva=False) == "be"
    assert minido(a, T0 + timedelta(minutes=1)) == (False, False)  # a futás végéig úgyis megy


def _ar(olcso_tol):
    return [Ar(T0 + NEGYED * k, 10.0 if k >= olcso_tol else 90.0) for k in range(40)]


def test_tervezo_most_kell_a_mostani_negyedorat_megtartja():
    e = dict(azon="a", nev="Autó", tipus="auto", kw=3.0, igeny_kwh=3.0, hatarido=H)
    assert T0 not in tervez(_ar(4), T0, [Eszkoz(**e)])[0].negyedek  # magától később menne (olcsóbb)
    t = tervez(_ar(4), T0, [Eszkoz(**e, most_kell=True)])[0]
    assert t.most and t.negyedek[0] == T0 and len(t.negyedek) == 4  # most is megy, összesen ugyanannyi


def test_tervezo_most_kell_de_a_korlat_elobbre_valo():
    e = Eszkoz("a", "Autó", "auto", 3.0, 3.0, hatarido=H, most_kell=True)
    t = tervez(_ar(4), T0, [e], korlat_kw=7.36, most_haz_kw=6.0)[0]
    assert not t.most  # nem fér bele: kikapcsol, a minimális idő ellenére


def test_tervezo_most_kell_elsobbseget_kap_a_keretbol():
    def terv(kell):
        auto = Eszkoz("u", "Autó", "auto", 7.4, 20.0, hatarido=H - timedelta(hours=1))  # korábbi határidő: előbb jönne
        bojler = Eszkoz("r", "Bojler", "fogyaszto", 3.0, 3.0, hatarido=H, most_kell=kell)
        return {x.azon: x for x in tervez(_ar(0), T0, [auto, bojler], korlat_kw=9.0, most_haz_kw=0.0)}
    t = terv(False)
    assert t["u"].most and not t["r"].most  # magától az autó kapja a mostani keretet, a futó bojler kikapcsolna
    t = terv(True)
    assert t["r"].most and not t["u"].most  # a nemrég bekapcsolt bojler marad, az autó a következő negyedben indul


def test_tervezo_most_tilos_kizarja_a_mostanit():
    t = tervez(_ar(0), T0, [Eszkoz("a", "Autó", "auto", 3.0, 3.0, hatarido=H, most_tilos=True)])[0]
    assert not t.most and t.negyedek[0] == T0 + NEGYED


def test_turelmi_ido_lassu_visszajelzes():
    a = uj()
    assert L(a, 0, bekapcsolva=False) == "be"
    assert L(a, 1, bekapcsolva=False) is None and a.sajat and not a.felulirva and a.uzenet == "turelem"
    assert L(a, 1.5, bekapcsolva=True) is None and a.sajat and a.latta_be  # visszajelzett
    assert L(a, 3, bekapcsolva=False) is None and a.felulirva  # utána kikapcsolták: ez már kézi közbenyúlás


def test_sikertelen_bekapcsolas_nem_kezi_es_ujraprobal():
    a = uj()
    assert L(a, 0, bekapcsolva=False) == "be"
    assert L(a, 2, bekapcsolva=False) is None and not a.sajat and not a.felulirva and a.uzenet == "sikertelen"
    assert minido(a, T0 + timedelta(minutes=3)) == (False, True)  # a tervező a kikapcsolt időt kivárja
    assert L(a, 7, bekapcsolva=False) == "be"  # utána újra próbálja


def test_sikertelen_nem_megszakithato_nem_lesz_kesz():
    a = uj()
    assert L(a, 0, darabolhato=False, bekapcsolva=False) == "be"
    assert L(a, 2, darabolhato=False, bekapcsolva=False) is None and not a.kesz and a.fut_ig is None
    assert L(a, 7, darabolhato=False, bekapcsolva=False) == "be"


def test_nyomogomb_nem_sikertelen():
    a = uj()
    assert L(a, 0, darabolhato=False, bekapcsolva=None) == "be"
    assert L(a, 10, darabolhato=False, bekapcsolva=None) is None and a.sajat  # állapot nélkül nem ítél


def test_mentes_regi_es_uj():
    a = Allapot.betolt({"sajat": True})  # 0.4.3 előtti mentés: az övé, már visszajelzett
    assert a.latta_be and a.valtas_be and a.valtas is None
    b = uj()
    L(b, 0, bekapcsolva=False)
    c = Allapot.betolt(b.adat())
    assert c == b and c.valtas == T0 and c.valtas_be and not c.latta_be
