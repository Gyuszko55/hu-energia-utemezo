"""1.3.0: kísérleti egzakt tervező (vegyes egészértékű lineáris program, MILP) – Home Assistant nélkül.

Nem vezérel: a heurisztikus tervező (terv.py) mellett fut, és megmutatja, mennyivel lehetne jobb az a terv, amelyet a
heurisztika talált (fontossági szintenként a kimaradó energia, azon belül a költség + az indítások és a késleltetés
büntetése). A megoldó a scipy HiGHS-e; ha a scipy nincs telepítve, None-t ad (az integráció nem követeli meg).

Modell eszközönként (az Azonnal és a nemrég bekapcsolt eszköz terve a heurisztikáé, rögzítve):
- p[d,q] teljesítmény (kW), y[d,q] ∈ {0,1} megy-e; szabályozhatónál min_kw·y ≤ p ≤ kw·y, különben p = kw·y;
  nem megszakíthatónál egy indítás s[d,k] ∈ {0,1}, Σs ≤ 1, y[d,q] = Σ s[d,k] a futás negyedeire;
- e[d,q] ≤ p[d,q]/4 a leadott energia (kWh), Σe + h[d] = igény (h: kimaradó energia);
- v[d,q] ≤ e[d,q] a napelem-többletből fedezett rész, Σ_d v[d,q] ≤ többlet[q]/4;
- korlát: Σ_d p[d,q] ≤ szabad[q], fázisonként Σ_d megoszlás·p ≤ szabad_f[q];
- indítás z[d,q] ≥ y[d,q] − y[d,q−1] (a most menő folytatása nem indítás).
Cél (lexikografikusan): fontossági szintenként Σh, majd Σ ár·e − (ár − átvételi ár)·v + indítás·z + késleltetés·e.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from datetime import datetime

from .korlat import fazis_teher
from .terv import NEGYED, Ar, Eszkoz, Terv, negyed_kezdete, negyed_szam


@dataclass
class Eredmeny:
    tervek: list[Terv]
    allapot: str  # optimalis | idokorlat | nincs_megoldas
    ido_s: float
    valtozok: int


def elerheto() -> bool:
    try:
        from scipy.optimize import milp  # noqa: F401, PLC0415
    except ImportError:
        return False
    return True


def pontszam(eszkozok: list[Eszkoz], tervek: list[Terv]) -> tuple:
    """Fontossági szintenként a kimaradó kWh, majd a költség + büntetés – a heurisztika `pont`-jával egyezően."""
    szint: dict[int, float] = {}
    tv = {t.azon: t for t in tervek}
    for e in eszkozok:
        szint[e.elsobbseg] = szint.get(e.elsobbseg, 0.0) + (tv[e.azon].hiany_kwh if e.azon in tv else e.igeny_kwh)
    return tuple(round(szint[k], 3) for k in sorted(szint)) + (round(sum(t.koltseg_ft + t.buntetes_ft for t in tervek), 2),)


def egzakt_terv(arak: list[Ar], most: datetime, eszkozok: list[Eszkoz], *, rogzitett: list[Terv] | None = None,
                korlat_kw: float | None = None, alap_kw: float = 0.0, alap_q: dict[datetime, float] | None = None,
                most_haz_kw: float | None = None, foglalas: dict[datetime, float] | None = None,
                fazis_korlat_kw: float | None = None, most_fazis_kw: list[float] | None = None,
                foglalas_f: dict[datetime, list[float]] | None = None, tobblet_kw: float = 0.0,
                tobblet_ar: float | None = None, elore: dict[datetime, float] | None = None,
                idokorlat_s: float = 10.0) -> Eredmeny | None:
    try:
        import numpy as np  # noqa: PLC0415
        from scipy.optimize import Bounds, LinearConstraint, milp  # noqa: PLC0415
        from scipy.sparse import coo_matrix  # noqa: PLC0415
    except ImportError:
        return None
    kezd = time.perf_counter()
    t0 = negyed_kezdete(most)
    ar: dict[datetime, float] = {p.tol: p.ar for p in arak if p.ar is not None and p.tol >= t0}
    for p in arak:
        if p.ar is not None and p.tol <= most < p.tol + NEGYED:
            ar[t0] = p.ar
    if not ar:
        return None
    ido = sorted(ar)
    rogz = {t.azon: t for t in (rogzitett or [])}
    eszk = [e for e in eszkozok if e.azon not in rogz and negyed_szam(e.igeny_kwh, e.kw) > 0]
    # szabad teljesítmény negyedenként (a rögzített tervek levonva)
    fog: dict[datetime, float] = dict(foglalas or {})
    fog_f: dict[datetime, list[float]] = {q: list(v) for q, v in (foglalas_f or {}).items()}
    ek = {e.azon: e for e in eszkozok}
    for t in rogz.values():
        e = ek.get(t.azon)
        for q, p in zip(t.negyedek, t.kw_negyed):
            fog[q] = fog.get(q, 0.0) + p
            fog_f[q] = [x + y for x, y in zip(fog_f.get(q, [0.0] * 3), fazis_teher(p, e.fazis if e else None))]

    def szabad(q: datetime) -> float:
        if korlat_kw is None:
            return math.inf
        alap = most_haz_kw if q == t0 and most_haz_kw is not None else (alap_q or {}).get(q, alap_kw)
        return korlat_kw - alap - fog.get(q, 0.0)

    def szabad_f(q: datetime) -> list[float] | None:
        if fazis_korlat_kw is None:
            return None
        mert = most_fazis_kw if q == t0 and most_fazis_kw is not None else [(alap_q or {}).get(q, alap_kw) / 3] * 3
        f = fog_f.get(q, [0.0] * 3)
        return [fazis_korlat_kw - mert[i] - f[i] for i in range(3)]

    nap = {q: max(v, 0.0) for q, v in (elore or {}).items() if q > t0 and v > 0}
    if tobblet_kw > 0:
        nap[t0] = tobblet_kw
    # --- változók ---
    nev: list[tuple] = []
    lo: list[float] = []
    hi: list[float] = []
    egesz: list[int] = []

    def valt(kulcs: tuple, a: float, f: float, eg: bool = False) -> int:
        nev.append(kulcs)
        lo.append(a)
        hi.append(f)
        egesz.append(1 if eg else 0)
        return len(nev) - 1

    sorok: list[tuple[dict[int, float], float, float]] = []  # (együtthatók, alsó, felső)
    V: dict[str, dict] = {"p": {}, "y": {}, "e": {}, "v": {}, "z": {}, "h": {}, "s": {}}
    for e in eszk:
        vege = e.hatarido or (ido[-1] + NEGYED)
        J = [q for q in ido if q + NEGYED <= vege and not (e.most_tilos and q == t0)]
        modul = e.darabolhato and e.min_kw is not None and e.min_kw < e.kw
        V["h"][e.azon] = valt(("h", e.azon), 0.0, e.igeny_kwh)
        if not e.darabolhato:
            n = negyed_szam(e.igeny_kwh, e.kw)
            Js = set(J)
            kezdok = [q for q in J if all(q + NEGYED * i in Js for i in range(n))]
            for k in kezdok:
                V["s"][(e.azon, k)] = valt(("s", e.azon, k), 0, 1, True)
            if kezdok:
                sorok.append(({V["s"][(e.azon, k)]: 1.0 for k in kezdok}, 0.0, 1.0))
        for q in J:
            y = V["y"][(e.azon, q)] = valt(("y", e.azon, q), 0, 1, e.darabolhato)
            p = V["p"][(e.azon, q)] = valt(("p", e.azon, q), 0, e.kw)
            en = V["e"][(e.azon, q)] = valt(("e", e.azon, q), 0, e.kw * 0.25)
            if modul:
                sorok.append(({p: 1.0, y: -e.min_kw}, 0.0, math.inf))
                sorok.append(({p: 1.0, y: -e.kw}, -math.inf, 0.0))
            else:
                sorok.append(({p: 1.0, y: -e.kw}, 0.0, 0.0))
            sorok.append(({en: 1.0, p: -0.25}, -math.inf, 0.0))
            if q in nap and tobblet_ar is not None:
                v = V["v"][(e.azon, q)] = valt(("v", e.azon, q), 0, e.kw * 0.25)
                sorok.append(({v: 1.0, en: -1.0}, -math.inf, 0.0))
            if not e.darabolhato:  # y = a q-t lefedő indítások összege
                n = negyed_szam(e.igeny_kwh, e.kw)
                egy = {y: 1.0}
                for i in range(n):
                    if (e.azon, q - NEGYED * i) in V["s"]:
                        egy[V["s"][(e.azon, q - NEGYED * i)]] = -1.0
                sorok.append((egy, 0.0, 0.0))
            elif e.inditas_ft > 0:
                z = V["z"][(e.azon, q)] = valt(("z", e.azon, q), 0, 1)
                elozo = V["y"].get((e.azon, q - NEGYED))
                egy = {z: 1.0, y: -1.0}
                if elozo is not None:
                    egy[elozo] = 1.0
                    sorok.append((egy, 0.0, math.inf))
                else:
                    megy = q == t0 and (e.most_megy_kw > 0 or e.most_kell)
                    sorok.append((egy, -1.0 if megy else 0.0, math.inf))
        sorok.append(({**{V["e"][(e.azon, q)]: 1.0 for q in J}, V["h"][e.azon]: 1.0}, e.igeny_kwh, e.igeny_kwh))
    if not nev:
        return Eredmeny([], "optimalis", 0.0, 0)
    for q in ido:
        ps = [(e, V["p"][(e.azon, q)]) for e in eszk if (e.azon, q) in V["p"]]
        if not ps:
            continue
        if korlat_kw is not None:
            sorok.append(({i: 1.0 for _, i in ps}, -math.inf, max(szabad(q), 0.0)))
        if (sf := szabad_f(q)) is not None:
            for f in range(3):
                egy = {i: fazis_teher(1.0, e.fazis)[f] for e, i in ps if fazis_teher(1.0, e.fazis)[f] > 0}
                if egy:
                    sorok.append((egy, -math.inf, max(sf[f], 0.0)))
        vs = [V["v"][(e.azon, q)] for e in eszk if (e.azon, q) in V["v"]]
        if vs:
            sorok.append(({i: 1.0 for i in vs}, -math.inf, nap[q] * 0.25))
    n_v = len(nev)
    sor_i, oszl_i, ert = [], [], []
    a_lo, a_hi = [], []
    for r, (egy, a, f) in enumerate(sorok):
        for c, v in egy.items():
            sor_i.append(r)
            oszl_i.append(c)
            ert.append(v)
        a_lo.append(a)
        a_hi.append(f)
    A = coo_matrix((ert, (sor_i, oszl_i)), shape=(len(sorok), n_v)).tocsr()
    kenyszer = [LinearConstraint(A, np.array(a_lo), np.array(a_hi))]
    hatar = Bounds(np.array(lo), np.array(hi))
    eg = np.array(egesz)
    # költség-cél
    c_kolt = np.zeros(n_v)
    for e in eszk:
        for q in ido:
            if (e.azon, q) in V["e"]:
                c_kolt[V["e"][(e.azon, q)]] = ar[q] + e.rugalmassag * (q - t0).total_seconds() / 3600
            if (e.azon, q) in V["v"]:
                c_kolt[V["v"][(e.azon, q)]] = -(ar[q] - (tobblet_ar or 0.0))
            if (e.azon, q) in V["z"]:
                c_kolt[V["z"][(e.azon, q)]] = e.inditas_ft
        if not e.darabolhato and e.inditas_ft > 0:
            for (az, k), i in V["s"].items():
                if az == e.azon:
                    c_kolt[i] = e.inditas_ft
    allapot = "optimalis"
    x = None
    # lexikografikus: fontossági szintenként a kimaradó energia, aztán a költség
    for szint in sorted({e.elsobbseg for e in eszk}):
        c = np.zeros(n_v)
        for e in eszk:
            if e.elsobbseg == szint:
                c[V["h"][e.azon]] = 1.0
        maradt = max(idokorlat_s - (time.perf_counter() - kezd), 0.5)
        r = milp(c, constraints=kenyszer, integrality=eg, bounds=hatar, options={"time_limit": maradt, "mip_rel_gap": 1e-6})
        if r.x is None:
            return Eredmeny([], "nincs_megoldas", round(time.perf_counter() - kezd, 3), n_v)
        if r.status == 1:
            allapot = "idokorlat"
        kenyszer.append(LinearConstraint(c.reshape(1, -1), -np.inf, r.fun + 1e-4))
    maradt = max(idokorlat_s - (time.perf_counter() - kezd), 0.5)
    r = milp(c_kolt, constraints=kenyszer, integrality=eg, bounds=hatar, options={"time_limit": maradt, "mip_rel_gap": 1e-6})
    if r.x is None:
        return Eredmeny([], "nincs_megoldas", round(time.perf_counter() - kezd, 3), n_v)
    if r.status == 1:
        allapot = "idokorlat"
    x = r.x
    tervek: list[Terv] = list(rogz.values())
    for e in eszk:
        t = Terv(e.azon)
        megy_most = e.most_megy_kw > 0 or e.most_kell
        for q in ido:
            i = V["y"].get((e.azon, q))
            if i is None or x[i] < 0.5:
                continue
            p = float(x[V["p"][(e.azon, q)]])
            en = float(x[V["e"][(e.azon, q)]])
            v = float(x[V["v"][(e.azon, q)]]) if (e.azon, q) in V["v"] else 0.0
            if p < 1e-6:
                continue
            t.negyedek.append(q)
            t.kw_negyed.append(round(p, 2))
            t.koltseg_ft += en * ar[q] - v * (ar[q] - (tobblet_ar or 0.0))
            t.buntetes_ft += e.rugalmassag * (q - t0).total_seconds() / 3600 * en
        t.hiany_kwh = round(float(x[V["h"][e.azon]]), 3) if x[V["h"][e.azon]] > 1e-6 else 0.0
        t.inditasok = sum(1 for i_, q in enumerate(t.negyedek)
                          if (i_ == 0 and not (megy_most and q == t0)) or (i_ > 0 and t.negyedek[i_ - 1] != q - NEGYED))
        t.buntetes_ft = round(t.buntetes_ft + t.inditasok * e.inditas_ft, 2)
        t.koltseg_ft = round(t.koltseg_ft, 2)
        t.most = bool(t.negyedek) and t.negyedek[0] == t0
        t.ok = "egzakt"
        tervek.append(t)
    return Eredmeny(tervek, allapot, round(time.perf_counter() - kezd, 3), n_v)
