"""0.4.5: vétel-mérés (részleges napelem-fedezet), fázisonkénti korlát, sikertelen kikapcsolás."""

from datetime import datetime, timedelta

from motor.terv import NEGYED, Ar, Eszkoz, tervez
from motor.vegrehajt import KI_PROBA, Allapot, lepes, uj_ciklus

T0 = datetime(2026, 12, 17, 12, 0)
H = datetime(2026, 12, 17, 20, 0)


# --- vétel-mérés: nulla mért többletnél is visszakapja a napból fedezett részt


def _ar_most_dragabb():
    return [Ar(T0 + NEGYED * k, 60.0 if k == 0 else 50.0) for k in range(32)]


def _meno(**kw):
    return Eszkoz("a", "Autó", "auto", 3.0, 6.0, hatarido=H, most_megy_kw=3.0, **kw)


def test_vetel_reszleges_fedezetnel_bent_marad():
    t = tervez(_ar_most_dragabb(), T0, [_meno()], tobblet_kw=0.0, tobblet_ar=10.0, vetel_kw=1.0)[0]
    assert t.most and t.ok == "tobblet"  # 2 kW a napból: 2/3·10 + 1/3·60 ≈ 27 Ft/kWh < 50
    t = tervez(_ar_most_dragabb(), T0, [_meno()], tobblet_kw=0.0, tobblet_ar=10.0)[0]
    assert not t.most  # vétel-mérés nélkül nem tudni: kikapcsolna (0.4.4-es viselkedés)


def test_vetel_ha_mindent_a_halozatbol_vesz_nincs_visszaadas():
    t = tervez(_ar_most_dragabb(), T0, [_meno()], tobblet_kw=0.0, tobblet_ar=10.0, vetel_kw=3.5)[0]
    assert not t.most


def test_vetel_nem_meno_eszkoz_nem_kap_semmit():
    e = Eszkoz("a", "Autó", "auto", 3.0, 6.0, hatarido=H)
    t = tervez(_ar_most_dragabb(), T0, [e], tobblet_kw=0.0, tobblet_ar=10.0, vetel_kw=0.0)[0]
    assert not t.most


# --- fázisonkénti korlát


FK = 7.36  # 32 A × 230 V


def _f(e, most_f, **kw):
    ar = [Ar(T0 + NEGYED * k, 10.0 if k == 0 else 90.0) for k in range(32)]  # most a legolcsóbb
    return tervez(ar, T0, e, korlat_kw=3 * FK, most_haz_kw=sum(most_f), fazis_korlat_kw=FK, most_fazis_kw=most_f, **kw)


def test_egyfazisu_a_sajat_fazisat_nezi():
    terhelt = [7.0, 1.0, 1.0]
    assert not _f([Eszkoz("a", "Bojler", "fogyaszto", 3.0, 0.75, hatarido=H, fazis=1)], terhelt)[0].most
    assert _f([Eszkoz("a", "Bojler", "fogyaszto", 3.0, 0.75, hatarido=H, fazis=2)], terhelt)[0].most


def test_haromfazisu_a_legterheltebb_fazis_szerint():
    e = Eszkoz("a", "Autó", "auto", 11.0, 2.75, hatarido=H, fazis=0, min_kw=4.2)
    t = _f([e], [5.0, 1.0, 1.0])[0]
    assert t.most and abs(t.kw_negyed[0] - 3 * (FK - 5.0)) < 0.01  # fázisonként 2,36 kW szabad → 7,08 kW
    assert not _f([e], [6.0, 1.0, 1.0])[0].most  # 3 × 1,36 = 4,08 < 4,2 kW minimum


def test_ismeretlen_fazis_ovatos():
    e = Eszkoz("a", "Bojler", "fogyaszto", 3.0, 0.75, hatarido=H)
    assert not _f([e], [5.0, 1.0, 1.0])[0].most  # bármelyik fázison lehet: a legterheltebbhez igazodik


def test_azonos_fazis_osszeadodik():
    eszk = [Eszkoz(x, x, "fogyaszto", 3.0, 0.75, hatarido=H, fazis=2) for x in ("a", "b", "c")]
    t = {x.azon: x.most for x in _f(eszk, [1.0, 1.0, 1.0])}
    assert t == {"a": True, "b": True, "c": False}  # L2-n 6,36 kW szabad: kettő fér el


def test_futo_gep_fazisonkenti_foglalasa():
    e = Eszkoz("a", "Bojler", "fogyaszto", 3.0, 0.75, hatarido=H, fazis=1)
    ar = [Ar(T0 + NEGYED * k, 10.0 if k == 1 else 90.0) for k in range(32)]
    t = tervez(ar, T0, [e], korlat_kw=3 * FK, most_haz_kw=0.0, fazis_korlat_kw=FK, most_fazis_kw=[0.0] * 3,
               foglalas_f={T0 + NEGYED: [5.0, 0.0, 0.0]})[0]
    assert T0 + NEGYED not in t.negyedek  # a következő negyedben L1-en a futó gép miatt nincs hely


# --- sikertelen kikapcsolás


def L(a, perc, **kw):
    alap = dict(terv_most=False, kw_most=3.0, darabolhato=True, negyedek=4, bekapcsolva=True, dt_s=60, van_ar=True)
    return lepes(a, T0 + timedelta(minutes=perc), **(alap | kw))


def _bekapcsolt():
    a = Allapot()
    uj_ciklus(a, H)
    assert L(a, -10, terv_most=True, bekapcsolva=False) == "be"
    L(a, -9, terv_most=True)  # visszajelzett
    return a


def test_sikertelen_kikapcsolas_ujraprobal_majd_felad():
    a = _bekapcsolt()
    assert L(a, 0) == "ki" and not a.sajat and not a.latta_ki
    assert L(a, 1) is None and a.uzenet == "turelem_ki"
    for k in range(KI_PROBA):
        assert L(a, 3 + 3 * k) == "ki" and a.uzenet == "ki_ujra"
        assert L(a, 4 + 3 * k) is None and a.uzenet == "turelem_ki"
    assert L(a, 30) is None and a.uzenet == "sikertelen_ki" and a.latta_ki
    assert L(a, 31) is None and a.uzenet is None  # feladta: kézi bekapcsolásként kezeli, nem kapcsolgat
    assert L(a, 32, terv_most=True) is None and not a.sajat  # és nem is veszi át


def test_sikeres_kikapcsolas():
    a = _bekapcsolt()
    assert L(a, 0) == "ki"
    assert L(a, 1, bekapcsolva=False) is None and a.latta_ki and a.uzenet is None


def test_ki_utan_ha_ugyis_mennie_kell_visszaveszi():
    a = _bekapcsolt()
    assert L(a, 0) == "ki"
    assert L(a, 1, terv_most=True) is None and a.sajat and a.latta_be  # még megy, és a terv szerint mennie kell
    assert L(a, 7) == "ki"  # később a terv szerint újra kikapcsolja (már az övé)


def test_mentes_regi_es_uj_ki():
    assert Allapot.betolt({"sajat": False}).latta_ki
    a = _bekapcsolt()
    L(a, 0)
    b = Allapot.betolt(a.adat())
    assert b == a and not b.latta_ki and b.ki_proba == 0
