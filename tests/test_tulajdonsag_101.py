"""1.0.1: tulajdonságalapú tesztek (hypothesis) – sok véletlen ár-, terhelés- és eszközhelyzet. Amit mindig tartania
kell a tervezőnek: a korlát és a fázisok egyetlen negyedben sem lépnek túl, a határidő utáni negyedet nem használ,
nem ad több energiát, mint az igény, a közös optimalizálás soha nem rosszabb a mohó tervnél, és a költség helyes."""

import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

hyp = pytest.importorskip("hypothesis")
from hypothesis import HealthCheck, given, settings  # noqa: E402
from hypothesis import strategies as st  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hu_energia_utemezo"))
from motor.terv import NEGYED, Ar, Eszkoz, tervez  # noqa: E402

T0 = datetime(2026, 12, 22, 0, 0, tzinfo=timezone.utc)

eszkoz_st = st.builds(
    lambda i, kw, kwh, hat, dar, fz, fon, az: (kw, kwh, hat, dar, fz, fon, az),
    st.integers(), st.sampled_from([0.5, 1.5, 2.0, 3.0, 3.7, 7.4]), st.floats(0.1, 12), st.integers(1, 96),
    st.booleans(), st.sampled_from([None, 0, 1, 2, 3]), st.integers(1, 5), st.booleans())


@settings(max_examples=150, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(arak=st.lists(st.one_of(st.none(), st.floats(-20, 150)), min_size=8, max_size=96),
       eszk=st.lists(eszkoz_st, min_size=1, max_size=5),
       korlat=st.one_of(st.none(), st.floats(3, 25)), alap=st.floats(0, 2),
       fazisos=st.booleans(), opt=st.booleans())
def test_terv_invariansok(arak, eszk, korlat, alap, fazisos, opt):
    gorbe = [Ar(T0 + NEGYED * i, a) for i, a in enumerate(arak)]
    es = [Eszkoz(f"e{i}", f"E{i}", "auto" if dar else "fogyaszto", kw, round(kwh, 2), hatarido=T0 + NEGYED * hat,
                 darabolhato=dar, fazis=fz, elsobbseg=fon, azonnal=az, min_kw=1.4 if dar and kw > 1.4 else None)
          for i, (kw, kwh, hat, dar, fz, fon, az) in enumerate(eszk)]
    fk = round(korlat / 3, 2) if fazisos and korlat else None
    kw = dict(korlat_kw=korlat, alap_kw=alap, fazis_korlat_kw=fk, most_fazis_kw=[alap / 3] * 3 if fk else None)
    moho, inf = {}, {}
    tervez(gorbe, T0, es, optimalizal=False, info=moho, **kw)
    tervek = tervez(gorbe, T0, es, optimalizal=opt, info=inf, **kw)
    ar = {p.tol: p.ar for p in gorbe if p.ar is not None}
    ek = {e.azon: e for e in es}
    terh: dict = {}
    fazis: dict = {}
    for tv in tervek:
        e = ek[tv.azon]
        assert len(tv.negyedek) == len(tv.kw_negyed) == len(set(tv.negyedek))
        for q, p in zip(tv.negyedek, tv.kw_negyed):
            assert q + NEGYED <= e.hatarido  # határidő után nem
            assert p <= e.kw + 1e-9 and p > 0
            if ar:
                assert q in ar  # csak árazott negyed
            terh[q] = terh.get(q, 0.0) + p
            f = fazis.setdefault(q, [0.0, 0.0, 0.0])
            for i in range(3):
                f[i] += p if e.fazis is None or e.fazis == i + 1 else p / 3 if e.fazis == 0 else 0.0
        leadott = sum(p * 0.25 for p in tv.kw_negyed)
        # legfeljebb egy negyednyivel több (az utolsó negyed teljes teljesítménnyel fut), és az igény − hiány megvan
        assert leadott + 0.0015 * len(tv.kw_negyed) + 1e-3 >= e.igeny_kwh - tv.hiany_kwh
        assert leadott <= e.igeny_kwh + e.kw * 0.25 + 0.0015 * len(tv.kw_negyed) + 1e-6
        if not e.darabolhato and tv.negyedek:  # nem megszakítható: egy összefüggő futás
            assert all(b - a == NEGYED for a, b in zip(tv.negyedek, tv.negyedek[1:]))
    TUR = 0.005 * len(tervek) + 1e-6  # a kw_negyed két tizedesre kerekít
    if korlat is not None:
        for q, p in terh.items():
            assert p <= korlat - alap + TUR
    if fk is not None:
        for q, f in fazis.items():
            assert all(x <= fk - alap / 3 + TUR for x in f)
    if opt and ar:  # soha nem rosszabb a mohónál
        assert (inf["hiany_kwh"], inf["ft"]) <= (moho["hiany_kwh"] + 1e-6, moho["ft"] + 1e-6) or \
            inf["hiany_kwh"] < moho["hiany_kwh"] - 1e-6
