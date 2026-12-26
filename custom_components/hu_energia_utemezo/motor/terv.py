"""Az energia-ütemező tervezője – Home Assistant nélkül, tiszta függvények.

Bemenet: a negyedórás árgörbe (a Rezsikövető Árgörbe szenzorából), a most mért napelem-többlet és annak értéke
(átvételi ár), a kismegszakító-korlát, és az eszközök igénye (mennyi kWh kell, mekkora teljesítménnyel, mikorra).
Kimenet eszközönként: mely negyedórákban menjen, mennyibe kerül, menjen-e most, és miért.

Döntési sorrend (a bővítési terv szerint): 1. védelmi korlát (a negyedóra szabad kapacitása), 2. felhasználói kényszer
(„azonnal”, határidő), 3. napelem-többlet (most), 4. legolcsóbb negyedórák a határidő előtt, 5. egyébként vár.
A határidő mindig előbbre való, mint a megtakarítás: ha a legolcsóbb negyedórák nem férnek bele, a még szabadokat
veszi, és jelzi, hogy nem fér bele teljesen.
"""

from __future__ import annotations

import math
from itertools import permutations
from dataclasses import dataclass, field
from datetime import datetime, timedelta, tzinfo

NEGYED = timedelta(minutes=15)
PROBA_MAX = 60  # 0.7.0: ennyi sorrendet próbál ki legfeljebb egy tervezésben


@dataclass(frozen=True)
class Ar:
    tol: datetime  # a negyedóra kezdete (0.4.6: a koordinátor UTC-ben adja – óraátállításkor is folytonos)
    ar: float | None  # bruttó Ft/kWh


@dataclass
class Eszkoz:
    azon: str
    nev: str
    tipus: str  # auto | akku | fogyaszto | bojler
    kw: float  # a felvett teljesítmény menet közben
    igeny_kwh: float  # ennyi energia kell még
    hatarido: datetime | None = None  # eddig legyen meg (None: a görbe végéig)
    darabolhato: bool = True  # töltő, akku: igen; mosógép: nem (egy összefüggő futás)
    azonnal: bool = False  # felhasználói kényszer: most, a korlátig
    elsobbseg: int = 3  # 0.7.0: fontosság 1–5, kisebb a fontosabb (azonnal → nemrég bekapcsolt → fontosság → sürgősség)
    min_kw: float | None = None  # szabályozható teljesítmény alsó határa (autótöltő: 6 A); None: csak teljes kw-tal megy
    most_kell: bool = False  # 0.4.3: nemrég kapcsolt be – a mostani negyedórában is menjen, ha a korlátba belefér
    most_tilos: bool = False  # 0.4.3: nemrég kapcsolt ki – a mostani negyedórában még ne induljon
    most_megy_kw: float = 0.0  # 0.4.4: ennyivel megy most (az ütemező kapcsolta be) – a mért többletből ez már hiányzik
    fazis: int | None = None  # 0.4.5, fázisonkénti korlátnál: 1–3 = ezen a fázison; 0 = háromfázisú; None = nem tudni
    rugalmassag: float = 0.0  # 1.3.0: késleltetési büntetés Ft/kWh óránként (0 = teljesen rugalmas; nagyobb: inkább előbb)
    inditas_ft: float = 0.0  # 1.3.0: indításonkénti költség (Ft) – kevesebb ki-be kapcsolás a darabolható eszköznél
    tart_szunet: timedelta | None = None  # 1.7.0, kímélő töltés: most megy (az övé), és a tervezett szünet ennél rövidebb
    #   → nem kapcsol ki, a legkisebb teljesítményen (autó: 6 A) tartja, ha a korlát engedi


@dataclass
class Terv:
    azon: str
    negyedek: list[datetime] = field(default_factory=list)
    koltseg_ft: float = 0.0
    most_koltseg_ft: float | None = None  # ha most indulna és egyben menne
    most: bool = False
    ok: str = "var"  # azonnal | tobblet | legolcsobb | hatarido | nincs_igeny | nincs_ar | ar_nelkul | nem_fer | var
    hiany_kwh: float = 0.0
    atlag_ar: float | None = None
    kw_negyed: list[float] = field(default_factory=list)  # a negyedórák teljesítménye (a korlát miatt kevesebb is lehet)
    nap_kwh: float = 0.0  # 0.8.0: ennyi jut rá a várható (előre jelzett) napelem-többletből
    inditasok: int = 0  # 1.3.0: hány külön futásból áll (a most menő folytatása nem új indítás)
    buntetes_ft: float = 0.0  # 1.3.0: indítások + késleltetés büntetése (a sorrend-választáshoz; nem valódi költség)

    @property
    def kezdes(self) -> datetime | None:
        return self.negyedek[0] if self.negyedek else None

    @property
    def vege(self) -> datetime | None:
        return self.negyedek[-1] + NEGYED if self.negyedek else None


def negyed_kezdete(t: datetime) -> datetime:
    return t.replace(minute=t.minute - t.minute % 15, second=0, microsecond=0)


def negyed_szam(kwh: float, kw: float) -> int:
    return 0 if kwh <= 0 or kw <= 0 else math.ceil(round(kwh / (kw * 0.25), 6))


def _osszefuggo(jeloltek: list[datetime], n: int, ar: dict[datetime, float]) -> list[datetime] | None:
    """n egymást követő negyedóra a jelöltekből, a legkisebb összárral (egyenlőnél a korábbi)."""
    jelolt = set(jeloltek)
    legjobb, legjobb_ar = None, None
    for t in sorted(jeloltek):
        sor = [t + NEGYED * i for i in range(n)]
        if all(x in jelolt for x in sor):
            osszeg = sum(ar[x] for x in sor)
            if legjobb_ar is None or osszeg < legjobb_ar - 1e-9:
                legjobb, legjobb_ar = sor, osszeg
    return legjobb


def tervez(arak: list[Ar], most: datetime, eszkozok: list[Eszkoz], *, korlat_kw: float | None = None,
           alap_kw: float = 0.0, most_haz_kw: float | None = None, tobblet_kw: float = 0.0,
           tobblet_ar: float | None = None, foglalas: dict[datetime, float] | None = None,
           fazis_korlat_kw: float | None = None, most_fazis_kw: list[float] | None = None,
           foglalas_f: dict[datetime, list[float]] | None = None, vetel_kw: float | None = None,
           optimalizal: bool = True, info: dict | None = None, alap_q: dict[datetime, float] | None = None,
           elore: dict[datetime, float] | None = None) -> list[Terv]:
    """Minden eszköz terve. korlat_kw: a kismegszakító-határ (kW) – a jövő negyedóráiban alap_kw, a mostaniban a mért
    házfogyasztás foglalja. A most mért többlet a mostani negyedórát olcsóbbá teszi (a többlet értéke az átvételi ár).
    foglalas: negyedóránként már lekötött teljesítmény (a futó, nem megszakítható gép a futása végéig).
    A többletet a mérő a már menő eszközök fogyasztása UTÁN mutatja: amíg marad mért többlet, a menő eszköz saját
    fogyasztása (most_megy_kw) is többletből megy, ezt visszakapja – különben a bekapcsolása után rögtön drágának
    látná a mostani negyedórát, és ki-be kapcsolna.
    Árgörbe nélkül a határidős eszköz a határidő előtti utolsó szabad negyedórákban megy: a határidő meglegyen, de egy
    rövid árkiesés (újraindítás, a Rezsikövető frissítése) ne indítson el azonnal mindent.
    0.4.5 – vetel_kw: a hálózatból most vett teljesítmény. Megadva a menő eszköz akkor is visszakapja a napból fedezett
    részét (saját fogyasztás − vétel), ha a mért többlet nulla (részleges fedezet) – így nem vált 5 percenként.
    0.4.5 – fázisonkénti korlát: fazis_korlat_kw fázisonként (kismegszakító × 230 V), most_fazis_kw a mostani mért
    fázisterhelés, a jövő negyedóráiban alap_kw / 3 fázisonként; foglalas_f a futó gép fázisonkénti foglalása. Az
    egyfázisú eszköz a saját fázisán, a háromfázisú mindhármon harmadával, az ismeretlen fázisú a legterheltebben
    (óvatosan: mindhármon) foglal.
    0.7.0 – sorrend és közös optimalizálás: az eszközök a fontosság (elsobbseg), azon belül a sürgősség (a határidőig
    hátralévő negyedórák és a szükségesek különbsége) szerint kapják a negyedórákat. optimalizal: több sorrendet is
    kipróbál (határidő szerint, a nem megszakíthatók előre, a nagyobb igény előre, kevés eszköznél minden sorrendet), és
    azt választja, amelyben fontossági szintenként a legkevesebb energia marad ki, azon belül a legolcsóbb. Az Azonnal és
    a nemrég bekapcsolt eszköz mindig elöl marad. info: ide írja az összevetést (moho_ft, ft, megtakaritas_ft, proba).
    0.8.0 – alap_q: negyedóránkénti alapterhelés (a fogyasztási profilból; ahol nincs, alap_kw). elore: a jövő
    negyedóráinak várható napelem-többlete (kW): amennyit ebből egy eszköz fedez, az az átvételi áron (tobblet_ar, ha
    nincs: 0) „kerül”, így a töltés és a bojler a várhatóan napos negyedórákra kerül; az eszközök sorban osztoznak rajta."""
    t0 = negyed_kezdete(most)
    ar: dict[datetime, float] = {p.tol: p.ar for p in arak if p.ar is not None and p.tol >= t0}
    # A mostani negyedóra: a görbe az aktuálisat a kezdetével adja; ha a görbe a mostani negyed előtt kezdődött, az is jó.
    for p in arak:
        if p.ar is not None and p.tol <= most < p.tol + NEGYED:
            ar[t0] = p.ar
    szabad: dict[datetime, float] = {}

    def kap(t: datetime) -> float:
        if korlat_kw is None:
            return math.inf
        if t not in szabad:
            foglalt = most_haz_kw if t == t0 and most_haz_kw is not None else (alap_q or {}).get(t, alap_kw)
            szabad[t] = korlat_kw - foglalt - (foglalas or {}).get(t, 0.0)
        return szabad[t]

    szabad_f: dict[datetime, list[float]] = {}

    def fazisok(t: datetime) -> list[float] | None:
        if fazis_korlat_kw is None:
            return None
        if t not in szabad_f:
            mert = most_fazis_kw if t == t0 and most_fazis_kw is not None else [(alap_q or {}).get(t, alap_kw) / 3] * 3
            fog = (foglalas_f or {}).get(t, [0.0, 0.0, 0.0])
            szabad_f[t] = [fazis_korlat_kw - mert[i] - fog[i] for i in range(3)]
        return szabad_f[t]

    def kap_e(e: Eszkoz, t: datetime) -> float:
        k = kap(t)
        f = fazisok(t)
        if f is None:
            return k
        if e.fazis in (1, 2, 3):
            return min(k, f[e.fazis - 1])
        return min(k, 3 * min(f) if e.fazis == 0 else min(f))

    def foglal(e: Eszkoz, t: datetime, p: float) -> None:
        if korlat_kw is not None:
            szabad[t] = kap(t) - p
        f = fazisok(t)
        if f is not None:
            for i in range(3):
                f[i] -= p if e.fazis is None or e.fazis == i + 1 else p / 3 if e.fazis == 0 else 0.0

    def _fut(rend: list[Eszkoz]) -> list[Terv]:
        szabad.clear()
        szabad_f.clear()
        tobblet_maradt = max(tobblet_kw, 0.0)
        elore_maradt = {q: v for q, v in (elore or {}).items() if q > t0 and v > 0}
        ki: list[Terv] = []
        for e in rend:
            terv = Terv(e.azon)
            n = negyed_szam(e.igeny_kwh, e.kw)
            if n == 0:
                terv.ok = "nincs_igeny"
                ki.append(terv)
                continue
            ar_e = ar
            if not ar:
                if e.hatarido is None or e.hatarido <= t0:
                    terv.ok = "nincs_ar"
                    terv.hiany_kwh = round(e.igeny_kwh, 3)
                    ki.append(terv)
                    continue
                # nincs árgörbe, de határidő van: a később kezdődő negyedóra az „olcsóbb” – így a határidő előtti utolsó
                # szabad negyedórákat választja (meglesz, de csak akkor indul most, ha másképp már nem férne bele)
                ar_e = {t0 + NEGYED * k: float(-k) for k in range(math.ceil((e.hatarido - t0) / NEGYED))}
            modul = e.darabolhato and e.min_kw is not None and e.min_kw < e.kw
            also = e.min_kw if modul else e.kw

            def telj(t: datetime) -> float:
                return min(e.kw, kap_e(e, t)) if modul else e.kw

            vege = e.hatarido or (max(ar_e) + NEGYED)
            jeloltek = [t for t in sorted(ar_e) if t + NEGYED <= vege and kap_e(e, t) >= also - 1e-9
                        and not (e.most_tilos and t == t0)]
            # a többlet értéke: amennyit a mostani negyedórában a (még ki nem osztott) többlet fedez, az átvételi áron
            # „kerül” (elmaradt jóváírás)
            eff = dict(ar_e)
            # az eszköz szempontjából: a még ki nem osztott mért többlet + amit ő maga most fogyaszt belőle (csak ha a mérő
            # még mutat többletet – nulla mért többletnél nem tudni, mennyit fedez a nap, ezért akkor nincs visszaadás)
            # 0.4.5: vétel-méréssel nulla mért többletnél is: a saját fogyasztásból annyit fedez a nap, amennyit nem a
            # hálózatból vesz
            if tobblet_kw > 0:
                visszaad = max(e.most_megy_kw, 0.0)
            elif vetel_kw is not None:
                visszaad = max(e.most_megy_kw - max(vetel_kw, 0.0), 0.0)
            else:
                visszaad = 0.0
            sajat_tobblet = tobblet_maradt + visszaad
            if ar and t0 in eff and sajat_tobblet > 0 and tobblet_ar is not None and telj(t0) > 0:
                fedez = min(sajat_tobblet, telj(t0)) / telj(t0)
                eff[t0] = fedez * tobblet_ar + (1 - fedez) * ar_e[t0]
            nap: dict[datetime, float] = {}  # 0.8.0: a negyed várható többletéből ennyi kW jutna rá
            if ar and elore_maradt:
                for q, v in elore_maradt.items():
                    if q in eff and v > 0 and (p_ := telj(q)) > 0:
                        nap[q] = min(v, p_)
                        eff[q] = nap[q] / p_ * (tobblet_ar or 0.0) + (1 - nap[q] / p_) * ar_e[q]

            def rang(t: datetime) -> float:
                """1.3.0: a negyed „ára” a választáshoz – a valódi (többlettel csökkentett) ár + a késleltetés büntetése."""
                return eff[t] + e.rugalmassag * (t - t0).total_seconds() / 3600

            megy_most = e.most_megy_kw > 0 or e.most_kell  # a most menő folytatása nem új indítás

            def gyujt_ciklus(jelolt: list[datetime]) -> list[datetime]:
                """1.3.0: a legolcsóbb negyedórák az indítás költségével: egy magányos negyed egy új indítás, a meglévő
                futáshoz csatlakozó nem, két futást összekötő eggyel kevesebb – így kevesebb ki-be kapcsolás."""
                kell, ki_, szabad_ = e.igeny_kwh, set(), set(jelolt)
                if megy_most:
                    ki_virt = {t0 - NEGYED}
                else:
                    ki_virt = set()
                while kell > 1e-9 and szabad_:
                    def ar_(t: datetime) -> tuple[float, datetime]:
                        kwh = min(telj(t) * 0.25, kell)
                        sz = sum(x in ki_ or x in ki_virt for x in (t - NEGYED, t + NEGYED))
                        ind = e.inditas_ft if sz == 0 else -e.inditas_ft if sz == 2 else 0.0
                        return (rang(t) * kwh + ind) / max(kwh, 1e-9), t
                    t = min(szabad_, key=ar_)
                    szabad_.discard(t)
                    ki_.add(t)
                    kell -= telj(t) * 0.25
                return sorted(ki_)

            def gyujt(sorrend: list[datetime]) -> list[datetime]:
                kell, ki_ = e.igeny_kwh, []
                for t in sorrend:
                    if kell <= 1e-9:
                        break
                    ki_.append(t)
                    kell -= telj(t) * 0.25
                return sorted(ki_)

            elerheto = sum(telj(t) * 0.25 for t in jeloltek)
            if e.azonnal:
                valasztott = gyujt(jeloltek) if e.darabolhato else (_osszefuggo(jeloltek, n, {t: 0.0 for t in jeloltek}) or [])
                terv.ok = "azonnal"
            elif e.darabolhato and elerheto <= e.igeny_kwh + 1e-9 or not e.darabolhato and len(jeloltek) <= n:
                valasztott = jeloltek if e.darabolhato else (_osszefuggo(jeloltek, n, eff) or [])
                terv.ok = "hatarido"
            elif e.darabolhato:
                valasztott = (gyujt_ciklus(jeloltek) if e.inditas_ft > 0
                              else gyujt(sorted(jeloltek, key=lambda t: (rang(t), t))))
                terv.ok = "legolcsobb"
            else:
                valasztott = _osszefuggo(jeloltek, n, {t: rang(t) for t in jeloltek} if e.rugalmassag else eff) or []
                terv.ok = "legolcsobb"
            if e.most_kell and e.darabolhato and t0 in jeloltek and t0 not in valasztott:
                # minimális bekapcsolt idő: a mostani negyedóra is az övé (a korlátba belefér), a többi a megszokott sorrendben
                valasztott = gyujt([t0] + sorted((t for t in jeloltek if t != t0), key=lambda t: (rang(t), t)))
            # 1.7.0: kímélő töltés – a menő töltést rövid szünet miatt nem kapcsolja ki, a legkisebb teljesítményen
            # tartja (a korlát előbbre való: ha a minimum sem fér bele, a jeloltek közt sincs a mostani negyed)
            p_kulon: dict[datetime, float] = {}
            tartva = False
            if (e.tart_szunet is not None and modul and e.most_megy_kw > 0 and t0 in jeloltek and t0 not in valasztott
                    and valasztott and valasztott[0] - t0 <= e.tart_szunet):
                valasztott = [t0] + valasztott
                p_kulon[t0] = also
                tartva = True
            maradek = e.igeny_kwh
            for t in valasztott:
                p = p_kulon.get(t, telj(t))
                q = min(p * 0.25, maradek)
                maradek -= q
                terv.koltseg_ft += q * eff[t]
                terv.kw_negyed.append(round(p, 2))
                foglal(e, t, p)
                if t == t0:
                    tobblet_maradt = max(sajat_tobblet - p, 0.0)
                elif t in nap:
                    terv.nap_kwh += min(nap[t] * 0.25, q)
                    elore_maradt[t] = max(elore_maradt[t] - p, 0.0)
            if maradek > 1e-6:
                terv.hiany_kwh = round(maradek, 3)
                if not e.azonnal:
                    terv.ok = "nem_fer"
            terv.negyedek = valasztott
            terv.inditasok = sum(1 for i_, t in enumerate(valasztott)
                                 if (i_ == 0 and not (megy_most and t == t0)) or (i_ > 0 and valasztott[i_ - 1] != t - NEGYED))
            terv.buntetes_ft = round(terv.inditasok * e.inditas_ft + sum(
                e.rugalmassag * (t - t0).total_seconds() / 3600 * min(p_ * 0.25, e.igeny_kwh)
                for t, p_ in zip(valasztott, terv.kw_negyed)), 2)
            terv.koltseg_ft = round(terv.koltseg_ft, 2)
            terv.nap_kwh = round(terv.nap_kwh, 3)
            energia = e.igeny_kwh - max(maradek, 0.0)
            terv.atlag_ar = round(terv.koltseg_ft / energia, 3) if energia > 0 else None
            terv.most = bool(valasztott) and valasztott[0] == t0
            if not ar:  # ár nélkül: nincs költség, az ok a tartalék-terv
                terv.koltseg_ft, terv.atlag_ar = 0.0, None
                if terv.ok != "nem_fer":
                    terv.ok = "ar_nelkul"
                ki.append(terv)
                continue
            if terv.most and terv.ok == "legolcsobb" and eff.get(t0, 0) < ar.get(t0, 0):
                terv.ok = "tobblet"
            if tartva and terv.ok != "nem_fer":
                terv.ok = "kimelo"
            egyben = [t0 + NEGYED * i for i in range(n)]
            if all(t in eff for t in egyben):
                terv.most_koltseg_ft = round(sum(min(e.kw * 0.25, max(e.igeny_kwh - i * e.kw * 0.25, 0)) * eff[t]
                                                 for i, t in enumerate(egyben)), 2)
            ki.append(terv)
        return ki

    def sures(e: Eszkoz) -> float:
        """Hány negyedóra „tartalék” van a határidőig (kevesebb = sürgősebb); határidő nélkül végtelen."""
        if e.hatarido is None:
            return math.inf
        return (e.hatarido - t0) / NEGYED - negyed_szam(e.igeny_kwh, e.kw)

    def hat_ts(e: Eszkoz) -> float:  # az időbélyeggel időzónás és időzóna nélküli határidő is összevethető (0.4.6)
        return e.hatarido.timestamp() if e.hatarido else math.inf

    elol = [e for e in eszkozok if e.azonnal or e.most_kell]
    elol.sort(key=lambda e: (not e.azonnal, e.elsobbseg, sures(e), e.azon))
    tobbi = [e for e in eszkozok if not (e.azonnal or e.most_kell)]
    alap = elol + sorted(tobbi, key=lambda e: (e.elsobbseg, sures(e), hat_ts(e), e.azon))
    ki = _fut(alap)
    moho_valos = round(sum(t.koltseg_ft for t in ki), 2)  # 1.3.0: a valódi költség (a büntetések nélkül)

    def pont(tervek: list[Terv]) -> tuple:
        szint: dict[int, float] = {}
        for e, t in zip(rendek[-1], tervek):
            szint[e.elsobbseg] = szint.get(e.elsobbseg, 0.0) + t.hiany_kwh
        return tuple(round(szint[k], 3) for k in sorted(szint)) + (round(sum(t.koltseg_ft + t.buntetes_ft for t in tervek), 2),)

    rendek = [alap]
    moho = pont(ki)
    proba = 1
    if optimalizal and ar and len(tobbi) > 1:
        jeloltek_r = [
            sorted(tobbi, key=lambda e: (e.elsobbseg, hat_ts(e), e.azon)),
            sorted(tobbi, key=lambda e: (e.elsobbseg, e.darabolhato, sures(e), e.azon)),
            sorted(tobbi, key=lambda e: (e.elsobbseg, -e.igeny_kwh, e.azon)),
            sorted(tobbi, key=lambda e: (e.elsobbseg, e.darabolhato, -e.igeny_kwh, e.azon)),
        ]
        if len(tobbi) <= 4:
            jeloltek_r += [list(p) for p in permutations(tobbi)]
        legjobb, legjobb_pont, legjobb_r, latott = ki, moho, alap[len(elol):], {tuple(e.azon for e in alap)}

        def probal(r: list[Eszkoz]) -> bool:
            nonlocal legjobb, legjobb_pont, legjobb_r, proba
            rend = elol + r
            if (azon := tuple(e.azon for e in rend)) in latott:
                return False
            latott.add(azon)
            rendek.append(rend)
            tervek = _fut(rend)
            proba += 1
            p_ = pont(tervek)
            rendek.pop()
            if p_ < legjobb_pont:
                legjobb, legjobb_pont, legjobb_r = tervek, p_, list(r)
                return True
            return False

        for r in jeloltek_r:
            probal(r)
        # helyi javítás: a legjobb sorrendben szomszédos cserék, amíg javul (legfeljebb PROBA_MAX tervezés)
        javult = True
        while javult and proba < PROBA_MAX:
            javult = False
            for k in range(len(legjobb_r) - 1):
                if proba >= PROBA_MAX:
                    break
                r = list(legjobb_r)
                r[k], r[k + 1] = r[k + 1], r[k]
                javult = probal(r) or javult
        ki = legjobb
    if info is not None:
        info.update(moho_ft=moho_valos, ft=round(sum(t.koltseg_ft for t in ki), 2),
                    moho_hiany_kwh=round(sum(moho[:-1]), 3), hiany_kwh=round(sum(t.hiany_kwh for t in ki), 3), proba=proba)
        info.update(megtakaritas_ft=round(info["moho_ft"] - info["ft"], 2),
                    javitott=info["hiany_kwh"] < info["moho_hiany_kwh"] - 1e-6
                    or (abs(info["hiany_kwh"] - info["moho_hiany_kwh"]) < 1e-6 and info["ft"] < info["moho_ft"] - 0.005))
    return ki


def akku_mod(arak: list[Ar], most: datetime, soc: float | None, min_soc: float, tolt_terv: Terv | None,
             tobblet_kw: float = 0.0) -> tuple[str, str]:
    """A házi akku üzemmódja most: töltés (hálózatról, a tervezett olcsó negyedórában) | önfogyasztás | tartás.
    Tartás: olcsó negyedórában (a következő 24 óra árainak alsó negyedében), hogy az akku a drágább órákra maradjon."""
    if tolt_terv is not None and tolt_terv.most and tobblet_kw <= 0:
        return "toltes", "olcsó negyedóra – töltés a hálózatról a tervezett mennyiségig"
    if soc is not None and soc <= min_soc:
        return "tartas", f"a töltöttség a minimumon ({soc:.0f} % ≤ {min_soc:.0f} %) – nem merít"
    if tobblet_kw > 0:
        return "onfogyasztas", "napelem-többlet – az energiatároló a többletből töltődik"
    t0 = negyed_kezdete(most)
    kovetkezo = sorted(p.ar for p in arak if p.ar is not None and t0 <= p.tol < t0 + timedelta(hours=24))
    most_ar = next((p.ar for p in arak if p.ar is not None and p.tol <= most < p.tol + NEGYED), None)
    if kovetkezo and most_ar is not None and kovetkezo[0] < kovetkezo[-1] and most_ar <= kovetkezo[len(kovetkezo) // 4]:
        return "tartas", "olcsó negyedóra – az energiatárolót a drágább órákra tartogatja"
    return "onfogyasztas", "a ház fogyasztását az energiatároló fedezi"


def kovetkezo_hatarido(most: datetime, ora: int, perc: int = 0) -> datetime:
    """A napi határidő következő előfordulása (ha ma már elmúlt, holnap)."""
    t = most.replace(hour=ora, minute=perc, second=0, microsecond=0)
    return t if t > most else t + timedelta(days=1)


def igeny_kwh(tipus: str, *, soc: float | None, cel_soc: float | None, kapacitas: float | None,
              fix_kwh: float | None, hatasfok: float = 1.0) -> float | None:
    """A még hiányzó, hálózatból veendő energia. SoC-nál (autó, akku): (cél − most) × kapacitás ÷ hatásfok;
    fogyasztónál a fix igény (egy futás). None: nem tudni (nincs SoC és nincs fix igény)."""
    if soc is not None and cel_soc is not None and kapacitas:
        return round(max(cel_soc - soc, 0.0) / 100 * kapacitas / (hatasfok or 1.0), 3)
    return fix_kwh


def futo_foglalas(t0: datetime, fut_ig: datetime, kw: float, mostanit_is: bool) -> dict[datetime, float]:
    """A futó, nem megszakítható gép a futása végéig foglalja a negyedórákat. A mostanit csak házmérő nélkül
    (mostanit_is): mérővel a gép a mért házfogyasztásban már benne van."""
    ki: dict[datetime, float] = {}
    t = t0 if mostanit_is else t0 + NEGYED
    while t < fut_ig:
        ki[t] = kw
        t += NEGYED
    return ki


VIZ_KWH_PER_L_K = 0.001163  # 1 liter víz 1 °C-kal melegítése


def bojler_cel(most: datetime, *, cel_c: float, legionella: bool, legionella_c: float,
               utolso_legionella: datetime | None, het: timedelta = timedelta(days=7)) -> tuple[float, bool]:
    """A bojler mostani célja. Hetente egyszer (ha az elmúlt 7 napban nem volt) legionella-ciklus: a cél a
    legionella-hőfok. Visszaad: (cél °C, legionella-ciklus-e)."""
    if legionella and (utolso_legionella is None or most - utolso_legionella >= het):
        return max(legionella_c, cel_c), True
    return cel_c, False


def bojler_igeny_kwh(*, homerseklet: float, cel_c: float, liter: float, hiszterezis: float, fut: bool,
                     cop: float = 1.0, hatasfok: float = 0.95) -> float:
    """A hálózatból veendő energia a célhőfokig. Hiszterézis: csak akkor kezd, ha a víz a cél − hiszterézis alá hűlt;
    ha már fűt (az ütemező kapcsolta be), a célig megy."""
    kuszob = cel_c - (0.5 if fut else max(hiszterezis, 0.5))
    if homerseklet >= kuszob:
        return 0.0
    return round((cel_c - homerseklet) * liter * VIZ_KWH_PER_L_K / max(cop, 0.1) / (hatasfok or 1.0), 3)


def _ido(t: datetime | None, tz: tzinfo | None = None) -> str:
    if t is None:
        return "–"
    return (t.astimezone(tz) if tz is not None and t.tzinfo is not None else t).strftime("%H:%M")


def indoklas(terv: Terv, nev: str, hatarido: datetime | None = None, tz: tzinfo | None = None) -> str:
    """A „Miért (nem) megy?” sor, magyarul. tz: a kiírt időpontok időzónája (a terv UTC-ben számol)."""

    def ido(t: datetime | None) -> str:  # a kiíráshoz helyi időre vált
        return _ido(t, tz)

    ft = f"{terv.koltseg_ft:.0f} Ft"
    if terv.ok == "nincs_igeny":
        return f"{nev}: nincs mit tölteni – elérte a célt."
    if terv.ok == "nincs_ar":
        return f"{nev}: nincs árgörbe és határidő – nem tervez, a kapcsolóhoz nem nyúl."
    if terv.ok == "ar_nelkul":
        hat = f" ({ido(hatarido)})" if hatarido else ""
        if terv.most:
            return f"{nev}: nincs árgörbe – a határidő{hat} miatt most kell mennie."
        return f"{nev}: nincs árgörbe – vár {ido(terv.kezdes)}-ig, a határidő{hat} előtti utolsó szabad negyedórákban megy."
    hat = f" {ido(hatarido)}-ig" if hatarido else ""
    if terv.ok == "azonnal":
        return f"{nev}: azonnal – kézi kérésre most indul, {ft}."
    if terv.ok == "tobblet":
        return f"{nev}: most – napelem-többlet, {ft} ({terv.atlag_ar:.1f} Ft/kWh)."
    if terv.ok == "nem_fer":
        return f"{nev}: a határidőig{hat} nem fér bele, {terv.hiany_kwh:.1f} kWh hiányzik – minden szabad negyedórát használ."
    if terv.ok == "hatarido":
        return f"{nev}: a határidő{hat} miatt most kell mennie, {ft}."
    if terv.ok == "kimelo":
        tovabb = f" {ido(terv.negyedek[1])}-ig" if len(terv.negyedek) > 1 else ""
        return f"{nev}: kímélő töltés – a legkisebb árammal megy tovább{tovabb}, nem kapcsol ki a rövid szünetre."
    megtak = ""
    if terv.most_koltseg_ft is not None and terv.most_koltseg_ft - terv.koltseg_ft >= 1:
        megtak = f", {terv.most_koltseg_ft - terv.koltseg_ft:.0f} Ft-tal olcsóbb, mint most indítva"
    if terv.nap_kwh >= 0.05:
        megtak += f"; ebből ~{terv.nap_kwh:.1f} kWh várhatóan napelemről"
    if terv.most:
        return f"{nev}: most – a legolcsóbb negyedórák egyike{hat}, {ft}{megtak}."
    return f"{nev}: vár {ido(terv.kezdes)}-ig – a legolcsóbb negyedórák{hat}, {ft}{megtak}."
