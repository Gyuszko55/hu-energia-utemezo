"""1.3.0: a heurisztika összevetése egzakt megoldással. Kis feladatokon teljes kereséssel (orákulum) ellenőrzi, hogy az
egzakt (MILP) tervező tényleg optimális; véletlen 10 eszközös helyzetekben, hogy a heurisztika soha nem jobb nála (ha
mégis, az egzakt modell hibás), és hogy az egzakt terv is betartja a korlátot, a fázisokat és a határidőt."""

import random
import sys
from datetime import datetime, timezone
from itertools import combinations, product
from pathlib import Path

import pytest

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hu_energia_utemezo"))
from motor.egzakt import egzakt_terv, elerheto, pontszam  # noqa: E402
from motor.korlat import fazis_teher  # noqa: E402
from motor.terv import NEGYED, Ar, Eszkoz, tervez  # noqa: E402

T0 = datetime(2026, 12, 22, 0, 0, tzinfo=timezone.utc)


def Q(i):
    return T0 + NEGYED * i


def _brute(arak, es, korlat, alap):
    """Teljes keresés nem szabályozható, egész negyedes igényű eszközökre: minden eszköz minden lehetséges
    negyed-halmaza (darabolható: n negyed bárhol; nem megszakítható: n egymást követő), a korlát mellett."""
    ido = [p.tol for p in arak]
    ar = {p.tol: p.ar for p in arak}
    valasztek = []
    for e in es:
        n = round(e.igeny_kwh / (e.kw * 0.25))
        J = [q for q in ido if q + NEGYED <= e.hatarido]
        opc = [()]  # semmi (minden kimarad)
        if e.darabolhato:
            for k in range(1, n + 1):
                opc += list(combinations(J, k))
        else:
            opc += [tuple(q + NEGYED * i for i in range(n)) for q in J if q + NEGYED * n <= e.hatarido]
        valasztek.append(opc)
    legjobb = None
    for kombo in product(*valasztek):
        terh = {}
        for e, qs in zip(es, kombo):
            for q in qs:
                terh[q] = terh.get(q, 0.0) + e.kw
        if any(v > korlat - alap + 1e-9 for v in terh.values()):
            continue
        szint = {}
        ft = 0.0
        for e, qs in zip(es, kombo):
            szint[e.elsobbseg] = szint.get(e.elsobbseg, 0.0) + max(e.igeny_kwh - len(qs) * e.kw * 0.25, 0.0)
            ft += sum(ar[q] * e.kw * 0.25 for q in qs)
        p = tuple(round(szint[k], 3) for k in sorted(szint)) + (round(ft, 2),)
        if legjobb is None or p < legjobb:
            legjobb = p
    return legjobb


@pytest.mark.parametrize("seed", range(12))
def test_egzakt_egyezik_a_teljes_keresessel(seed):
    rnd = random.Random(seed)
    arak = [Ar(Q(i), float(rnd.randint(10, 90))) for i in range(6)]
    es = [Eszkoz(f"e{i}", f"E{i}", "fogyaszto", 2.0, 0.5 * rnd.randint(1, 3), hatarido=Q(rnd.randint(3, 6)),
                 darabolhato=rnd.random() < 0.5, elsobbseg=rnd.choice([1, 3])) for i in range(3)]
    korlat, alap = 4.5, 0.4  # egyszerre legfeljebb két eszköz
    opt = _brute(arak, es, korlat, alap)
    r = egzakt_terv(arak, T0, es, korlat_kw=korlat, alap_kw=alap)
    assert r.allapot == "optimalis"
    assert pontszam(es, r.tervek) == pytest.approx(opt, abs=0.05)  # a megoldó és a kerekítés tűrése
    h = tervez(arak, T0, es, korlat_kw=korlat, alap_kw=alap)
    assert pontszam(es, h) >= tuple(x - 1e-6 for x in opt)  # a heurisztika sem lehet jobb az optimumnál


def _szimulacio(seed):
    rnd = random.Random(seed)
    arak = [Ar(Q(i), round(rnd.uniform(15, 95), 1)) for i in range(96)]
    es = []
    for i in range(8):
        dar = i % 3 != 0
        es.append(Eszkoz(f"e{i}", f"E{i}", "auto" if dar else "fogyaszto", rnd.choice([1.5, 2.0, 3.0, 3.7]),
                         round(rnd.uniform(1, 6), 2), hatarido=Q(rnd.randint(16, 96)), darabolhato=dar,
                         fazis=rnd.choice([1, 2, 3, 0]), elsobbseg=rnd.choice([1, 3, 5]),
                         min_kw=1.4 if dar and i % 2 else None, inditas_ft=rnd.choice([0.0, 5.0]),
                         rugalmassag=rnd.choice([0.0, 1.0])))
    return arak, es, dict(korlat_kw=11.0, alap_kw=0.9, fazis_korlat_kw=3.68, most_fazis_kw=[0.4, 0.3, 0.5])


@pytest.mark.parametrize("seed", range(5))
def test_heurisztika_nem_jobb_es_az_egzakt_terv_ervenyes(seed):
    arak, es, kw = _szimulacio(seed)
    h = tervez(arak, T0, es, **kw)
    r = egzakt_terv(arak, T0, es, idokorlat_s=30, **kw)
    assert r.allapot == "optimalis"
    ph, pe = pontszam(es, h), pontszam(es, r.tervek)
    assert pe <= tuple(x + 0.02 for x in ph)
    ek = {e.azon: e for e in es}
    terh, fz = {}, {}
    for t in r.tervek:
        e = ek[t.azon]
        for q, p in zip(t.negyedek, t.kw_negyed):
            assert q + NEGYED <= e.hatarido and p <= e.kw + 1e-6
            if e.min_kw:
                assert p >= e.min_kw - 0.01
            terh[q] = terh.get(q, 0.0) + p
            fz[q] = [a + b for a, b in zip(fz.get(q, [0.0] * 3), fazis_teher(p, e.fazis))]
        if not e.darabolhato and t.negyedek:
            assert all(b - a == NEGYED for a, b in zip(t.negyedek, t.negyedek[1:]))
    tur = 0.005 * len(r.tervek) + 1e-6
    for q, p in terh.items():
        assert p <= 11.0 - 0.9 + tur
        alap = [0.4, 0.3, 0.5] if q == T0 else [0.3] * 3
        assert all(fz[q][i] <= 3.68 - alap[i] + tur for i in range(3))


def test_rogzitett_terv_foglal():
    arak = [Ar(Q(i), 50.0 - i) for i in range(4)]
    a = Eszkoz("a", "A", "auto", 3.0, 0.75, hatarido=Q(4), azonnal=True)
    b = Eszkoz("b", "B", "auto", 3.0, 0.75, hatarido=Q(4))
    h = tervez(arak, T0, [a, b], korlat_kw=4.0)
    r = egzakt_terv(arak, T0, [a, b], rogzitett=[t for t in h if t.azon == "a"], korlat_kw=4.0)
    tb = next(t for t in r.tervek if t.azon == "b")
    assert not set(tb.negyedek) & set(next(t for t in h if t.azon == "a").negyedek)


def test_elerheto():
    assert elerheto()


# --- rugalmasság, indítási költség (heurisztika) ---

def test_rugalmassag_elobbre_hozza():
    arak = [Ar(Q(i), 50.0 - 0.5 * i) for i in range(16)]  # óránként 2 Ft/kWh-val olcsóbb később
    e = dict(kw=2.0, igeny_kwh=0.5, hatarido=Q(16))
    late = tervez(arak, T0, [Eszkoz("x", "X", "auto", **e)])[0]
    early = tervez(arak, T0, [Eszkoz("x", "X", "auto", rugalmassag=4.0, **e)])[0]
    assert late.kezdes == Q(15) and early.kezdes == Q(0)


def test_inditasi_koltseg_kevesebb_futas():
    # váltakozó ár: indítási költség nélkül 4 külön negyed (4 indítás), vele egy összefüggő blokk
    arak = [Ar(Q(i), a) for i, a in enumerate([30, 31, 30, 31, 30, 31, 30, 31, 60, 60])]
    e = dict(kw=2.0, igeny_kwh=2.0, hatarido=Q(10))
    t0 = tervez(arak, T0, [Eszkoz("x", "X", "auto", **e)])[0]
    t1 = tervez(arak, T0, [Eszkoz("x", "X", "auto", inditas_ft=5.0, **e)])[0]
    assert t0.inditasok == 4 and t1.inditasok == 1 and t1.koltseg_ft - t0.koltseg_ft <= 2.0


def test_mostani_folytatas_nem_inditas():
    arak = [Ar(Q(i), a) for i, a in enumerate([31, 30, 30, 31])]
    t = tervez(arak, T0, [Eszkoz("x", "X", "auto", 2.0, 1.0, hatarido=Q(4), inditas_ft=5.0, most_megy_kw=2.0)])[0]
    assert t.inditasok == 0 and t.negyedek[0] == Q(0)
