"""0.7.0: fontosság, sürgősség és közös optimalizálás (több sorrend), összevetés a mohó tervvel, szimuláció."""

import random
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hu_energia_utemezo"))
from motor.terv import NEGYED, Ar, Eszkoz, tervez  # noqa: E402

T0 = datetime(2026, 12, 22, 0, 0, tzinfo=timezone.utc)


def Q(i):
    return T0 + NEGYED * i


def gorbe(arak):
    return [Ar(Q(i), a) for i, a in enumerate(arak)]


def test_nem_megszakithato_elore_olcsobb_osszesen():
    # a mosógépnek egybefüggő 2 negyed kell; a töltő darabolható – a mohó (ábécé) sorrendben a töltő elviszi a
    # q2–q3 olcsó párost, a mosógép drágán megy; közösen: mosógép q2–q3, töltő a szórt olcsó q5, q7 negyedekben
    g = gorbe([50, 50, 10, 10, 50, 12, 50, 12])
    es = [Eszkoz("a_tolto", "Töltő", "auto", 3.0, 1.5, hatarido=Q(8)),
          Eszkoz("b_mosogep", "Mosógép", "fogyaszto", 3.0, 1.5, hatarido=Q(8), darabolhato=False)]
    moho, opt = {}, {}
    t_m = {t.azon: t for t in tervez(g, T0, es, korlat_kw=4.0, optimalizal=False, info=moho)}
    t_o = {t.azon: t for t in tervez(g, T0, es, korlat_kw=4.0, info=opt)}
    assert t_m["a_tolto"].negyedek == [Q(2), Q(3)]
    assert t_o["b_mosogep"].negyedek == [Q(2), Q(3)] and t_o["a_tolto"].negyedek == [Q(5), Q(7)]
    assert opt["javitott"] and opt["ft"] == 33.0 and opt["moho_ft"] == 61.5 and opt["megtakaritas_ft"] == 28.5
    assert moho["proba"] == 1 and not moho["javitott"]


def test_fontossag_elsobbseget_kap():
    g = gorbe([10, 50, 50, 50])
    es = [Eszkoz("a", "A", "fogyaszto", 3.0, 0.75, hatarido=Q(4), elsobbseg=3),
          Eszkoz("b", "B", "fogyaszto", 3.0, 0.75, hatarido=Q(4), elsobbseg=1)]
    t = {x.azon: x for x in tervez(g, T0, es, korlat_kw=4.0, optimalizal=False)}
    assert t["b"].negyedek == [Q(0)] and t["a"].negyedek != [Q(0)]


def test_fontossag_nem_aldozhato_fel_a_megtakaritasert():
    # csak egy negyed van a határidőig: a fontosabb kapja, akkor is, ha a másikkal olcsóbb lenne az összeg
    g = gorbe([10, 90])
    es = [Eszkoz("fontos", "F", "fogyaszto", 3.0, 0.75, hatarido=Q(1), elsobbseg=1),
          Eszkoz("olcso", "O", "fogyaszto", 3.0, 0.75, hatarido=Q(2), elsobbseg=5)]
    t = {x.azon: x for x in tervez(g, T0, es, korlat_kw=4.0)}
    assert t["fontos"].negyedek == [Q(0)] and t["fontos"].hiany_kwh == 0


def test_surgosebb_elobb_azonos_fontossagnal():
    g = gorbe([10, 50, 50, 50, 50, 50, 50, 50])
    es = [Eszkoz("a_raer", "A", "fogyaszto", 3.0, 0.75, hatarido=Q(8)),
          Eszkoz("b_surgos", "B", "fogyaszto", 3.0, 0.75, hatarido=Q(1))]
    t = {x.azon: x for x in tervez(g, T0, es, korlat_kw=4.0, optimalizal=False)}
    assert t["b_surgos"].negyedek == [Q(0)] and t["b_surgos"].hiany_kwh == 0


def test_azonnal_mindig_elol():
    g = gorbe([10, 50])
    es = [Eszkoz("a", "A", "fogyaszto", 3.0, 0.75, hatarido=Q(1), elsobbseg=1),
          Eszkoz("b", "B", "fogyaszto", 3.0, 0.75, azonnal=True, elsobbseg=5)]
    t = {x.azon: x for x in tervez(g, T0, es, korlat_kw=4.0)}
    assert t["b"].negyedek == [Q(0)] and t["b"].ok == "azonnal"


def test_egy_eszkoznel_nincs_proba():
    info = {}
    tervez(gorbe([10, 20]), T0, [Eszkoz("a", "A", "fogyaszto", 1.0, 0.25)], info=info)
    assert info["proba"] == 1 and info["megtakaritas_ft"] == 0


def _szimulacio(seed):
    rnd = random.Random(seed)
    arak = [Ar(Q(i), round(rnd.uniform(15, 95), 1)) for i in range(192)]
    es = []
    for i in range(10):
        dar = i % 3 != 0
        es.append(Eszkoz(f"e{i}", f"E{i}", "auto" if dar else "fogyaszto", rnd.choice([1.5, 2.0, 3.0, 3.7]),
                         round(rnd.uniform(1, 8), 2), hatarido=Q(rnd.randint(16, 96)), darabolhato=dar,
                         fazis=rnd.choice([1, 2, 3, 0]), elsobbseg=rnd.choice([1, 3, 3, 5])))
    kw = dict(korlat_kw=11.0, alap_kw=0.9, fazis_korlat_kw=3.68, most_fazis_kw=[0.4, 0.3, 0.5])
    return arak, es, kw


def test_szimulacio_10_eszkoz_3_fazis():
    for seed in range(8):
        arak, es, kw = _szimulacio(seed)
        moho, opt = {}, {}
        tervez(arak, T0, es, optimalizal=False, info=moho, **kw)
        t = time.perf_counter()
        tervek = tervez(arak, T0, es, info=opt, **kw)
        assert time.perf_counter() - t < 2.0
        # soha nem rosszabb: kevesebb kimaradó igény, vagy ugyanannyi és nem drágább
        assert (opt["hiany_kwh"], opt["ft"]) <= (moho["hiany_kwh"] + 1e-6, moho["ft"] + 1e-6)
        # a korlát és a fázisok egyetlen negyedben sem lépnek túl
        terh: dict = {}
        fz: dict = {}
        ek = {e.azon: e for e in es}
        for tv in tervek:
            for q, p in zip(tv.negyedek, tv.kw_negyed):
                terh[q] = terh.get(q, 0.0) + p
                f = fz.setdefault(q, [0.0, 0.0, 0.0])
                e = ek[tv.azon]
                for i in range(3):
                    f[i] += p if e.fazis is None or e.fazis == i + 1 else p / 3 if e.fazis == 0 else 0.0
        for q, p in terh.items():
            assert p <= 11.0 - 0.9 + 1e-6
            alap = [0.4, 0.3, 0.5] if q == T0 else [0.3] * 3
            assert all(fz[q][i] <= 3.68 - alap[i] + 1e-6 for i in range(3))


def test_szimulacio_atlagban_javit():
    ossz_m = ossz_o = 0.0
    for seed in range(8):
        arak, es, kw = _szimulacio(seed)
        moho, opt = {}, {}
        tervez(arak, T0, es, optimalizal=False, info=moho, **kw)
        tervez(arak, T0, es, info=opt, **kw)
        ossz_m += moho["hiany_kwh"] * 100 + moho["ft"]
        ossz_o += opt["hiany_kwh"] * 100 + opt["ft"]
    assert ossz_o < ossz_m
