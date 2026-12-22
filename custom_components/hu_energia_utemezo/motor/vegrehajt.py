"""0.2: a terv végrehajtása – eszközönként mit tegyen most a kapcsolóval. Home Assistant nélkül.

Szabályok:
- Csak azt kapcsolja ki, amit ő kapcsolt be (`sajat`).
- Ha a felhasználó kézzel közbenyúl (kikapcsolja, amit az ütemező bekapcsolt), a ciklus végéig (a határidőig) nem nyúl
  az eszközhöz.
- A nem megszakítható fogyasztó (mosogatógép) egyszer indul, és a futás végéig megy; utána a ciklus végéig kész.
- Fix igénynél (töltöttség-szenzor nélkül) a ténylegesen bekapcsolt idő × teljesítmény csökkenti a hátralévő igényt.
- Érvényes terv nélkül (`van_ar` hamis: nincs árgörbe és határidő, vagy nincs töltöttség-adat) nem kapcsol se be, se ki:
  ami megy, megy tovább. A nem megszakítható futás vége ettől függetlenül kikapcsol.
- 0.4.3: minimális be- és kikapcsolási idő (a relé ne kapkodjon, pl. ingadozó napelem-többletnél): `minido()` adja
  meg, és a TERVEZŐ veszi figyelembe (a mostani negyedórát lefoglalja, ill. kizárja) – így a korlát mindig előbbre
  való: ha a nemrég bekapcsolt eszköz nem fér bele, kikapcsol.
- 0.4.3: türelmi idő a bekapcsolás után. Amíg a kapcsoló vissza nem jelez, a „ki” állapot nem kézi közbenyúlás. Ha a
  türelmi idő végéig egyszer sem látszott bekapcsolva, a parancs sikertelen volt: nem közbenyúlás, a kikapcsolt idő
  letelte után újra próbálja. Kézi közbenyúlás csak az, ha bekapcsolva látta, és utána kikapcsolták.
- 0.4.5: sikertelen kikapcsolás. Ha a saját „ki” után a türelmi idő végéig bekapcsolva marad, legfeljebb `KI_PROBA`-szor
  újra kikapcsolja; utána feladja (kézi bekapcsolásnak veszi, és szól). Ha közben a terv szerint úgyis mennie kell,
  visszaveszi (megint az övé).
"""

from __future__ import annotations

import math

from dataclasses import dataclass, field
from datetime import datetime, timedelta

NEGYED = timedelta(minutes=15)
MIN_BE = timedelta(minutes=5)  # bekapcsolás után legalább ennyit megy
MIN_KI = timedelta(minutes=5)  # kikapcsolás után legalább ennyit áll
TURELEM = timedelta(minutes=2)  # ennyi ideje van a kapcsolónak visszajelezni a bekapcsolást
KI_PROBA = 3  # 0.4.5: a sikertelen kikapcsolást ennyiszer próbálja újra


@dataclass
class Allapot:
    sajat: bool = False  # az ütemező kapcsolta be, és még be van kapcsolva
    ciklus: datetime | None = None  # a határidő, amelyre a mostani ciklus szól
    kesz_kwh: float = 0.0  # a ciklusban már leadott energia (fix igénynél)
    fut_ig: datetime | None = None  # nem megszakítható futás vége
    kesz: bool = False  # nem megszakítható: lefutott ebben a ciklusban
    felulirva: bool = False  # kézzel közbenyúltak: a ciklus végéig nem nyúl hozzá
    legionella: datetime | None = None  # 0.3, bojler: mikor érte el utoljára a legionella-hőfokot
    valtas: datetime | None = None  # 0.4.3: az utolsó saját kapcsolás ideje
    valtas_be: bool = False  # az utolsó saját kapcsolás bekapcsolás volt-e
    latta_be: bool = False  # a saját bekapcsolás óta látszott-e bekapcsolva (visszajelzett)
    latta_ki: bool = True  # 0.4.5: a saját kikapcsolás óta látszott-e kikapcsolva
    ki_proba: int = 0  # 0.4.5: hányszor próbálta újra a kikapcsolást
    kulso_tol: datetime | None = None  # 0.5.0: ütemezésen kívüli (nem az ütemező indította) futás kezdete
    kulso_kwh: float = 0.0  # ennek eddigi fogyasztása
    kulso_ft: float | None = None  # és költsége (az akkori negyedórás árakon; árgörbe nélkül None)
    kulso_utolso: datetime | None = None  # utoljára mikor látszott működni (a rövid szünetek nem szakítják meg)
    kulso_max: float = 0.0  # 0.5.1: a futás legnagyobb teljesítménye (kW)
    kulso_sajat: bool = False  # 0.5.1: a futást (közben) az ütemező indította – a naplóba kerül, de nem „külső”
    terv_ft: float | None = None  # 0.9.0: az ütemező indításakor tervezett költség (a futás lezárásakor a naplóba)
    uzenet: str | None = field(default=None, compare=False)  # ebben a lépésben: "minido" | "turelem" | "sikertelen"

    def adat(self) -> dict:
        return {"sajat": self.sajat, "ciklus": self.ciklus.isoformat() if self.ciklus else None,
                "kesz_kwh": round(self.kesz_kwh, 3), "fut_ig": self.fut_ig.isoformat() if self.fut_ig else None,
                "kesz": self.kesz, "felulirva": self.felulirva,
                "legionella": self.legionella.isoformat() if self.legionella else None,
                "valtas": self.valtas.isoformat() if self.valtas else None, "valtas_be": self.valtas_be,
                "latta_be": self.latta_be, "latta_ki": self.latta_ki, "ki_proba": self.ki_proba,
                "kulso_tol": self.kulso_tol.isoformat() if self.kulso_tol else None, "kulso_kwh": round(self.kulso_kwh, 4),
                "kulso_ft": None if self.kulso_ft is None else round(self.kulso_ft, 2),
                "kulso_utolso": self.kulso_utolso.isoformat() if self.kulso_utolso else None,
                "kulso_max": round(self.kulso_max, 3), "kulso_sajat": self.kulso_sajat, "terv_ft": self.terv_ft}

    @classmethod
    def betolt(cls, d: dict | None) -> Allapot:
        d = d or {}
        ido = lambda k: datetime.fromisoformat(d[k]) if d.get(k) else None  # noqa: E731
        sajat = bool(d.get("sajat"))
        return cls(sajat, ido("ciklus"), float(d.get("kesz_kwh") or 0), ido("fut_ig"), bool(d.get("kesz")),
                   bool(d.get("felulirva")), ido("legionella"), ido("valtas"), bool(d.get("valtas_be", sajat)),
                   bool(d.get("latta_be", sajat)),  # 0.4.3 előtti mentés: ami az övé volt, az már visszajelzett
                   bool(d.get("latta_ki", True)), int(d.get("ki_proba") or 0),
                   ido("kulso_tol"), float(d.get("kulso_kwh") or 0), None if d.get("kulso_ft") is None else float(d["kulso_ft"]),
                   ido("kulso_utolso"), float(d.get("kulso_max") or 0), bool(d.get("kulso_sajat")),
                   None if d.get("terv_ft") is None else float(d["terv_ft"]))


KULSO_SZUNET = timedelta(minutes=15)  # ennyi szünet (pl. áztatás, szárítás) még ugyanaz a futás (0.5.1: 10 → 15 perc)


def _lezar(a: Allapot) -> dict | None:
    """A követett futás lezárása: a naplóba való adatai (vagy None, ha nem volt), és a követés nullázása."""
    kesz = None
    if a.kulso_tol is not None:
        kesz = {"tol": a.kulso_tol, "ig": a.kulso_utolso or a.kulso_tol, "kwh": a.kulso_kwh, "ft": a.kulso_ft,
                "max_kw": a.kulso_max or None, "sajat": a.kulso_sajat}
    a.kulso_tol, a.kulso_kwh, a.kulso_ft, a.kulso_utolso, a.kulso_max, a.kulso_sajat = None, 0.0, None, None, 0.0, False
    return kesz


def kulso_lepes(a: Allapot, most: datetime, megy: bool, kw: float | None, ar: float | None, dt_s: float,
                sajat: bool = False) -> dict | None:
    """A futás követése – kezdete, eddigi fogyasztása, költsége és legnagyobb teljesítménye (0.5.0: csak a külső,
    0.5.1: minden futás; ha az ütemező indította, `kulso_sajat`). megy: most működik-e (mért teljesítmény a küszöb fölött,
    mérés nélkül a kapcsoló be). kw: a mostani teljesítmény. A KULSO_SZUNET-nél rövidebb szünet nem szakítja meg.
    Visszaadja a most lezárult futást (a naplóhoz), ha volt ilyen."""
    kesz = None
    if megy:
        if a.kulso_tol is not None and a.kulso_utolso is not None and most - a.kulso_utolso > KULSO_SZUNET:
            kesz = _lezar(a)
        if a.kulso_tol is None:
            a.kulso_tol, a.kulso_kwh, a.kulso_ft, a.kulso_max = most, 0.0, None, 0.0
        elif dt_s > 0 and kw:
            e = kw * min(dt_s, 900) / 3600  # egy kimaradt frissítésnél legfeljebb egy negyedórát számol
            a.kulso_kwh += e
            if ar is not None:
                a.kulso_ft = (a.kulso_ft or 0.0) + e * ar
        a.kulso_utolso = most
        a.kulso_max = max(a.kulso_max, kw or 0.0)
        a.kulso_sajat = a.kulso_sajat or sajat
    elif a.kulso_tol is not None and (a.kulso_utolso is None or most - a.kulso_utolso > KULSO_SZUNET):
        kesz = _lezar(a)
    return kesz


def uj_ciklus(a: Allapot, hatarido: datetime | None) -> None:
    if a.ciklus != hatarido:
        a.ciklus, a.kesz_kwh, a.kesz, a.felulirva = hatarido, 0.0, False, False
        if not a.sajat:
            a.fut_ig = None


def _valt(a: Allapot, most: datetime, be: bool) -> None:
    a.valtas, a.valtas_be = most, be
    if be:
        a.latta_be = False
    else:
        a.latta_ki, a.ki_proba = False, 0


def lepes(a: Allapot, most: datetime, *, terv_most: bool, kw_most: float, darabolhato: bool, negyedek: int,
          bekapcsolva: bool | None, dt_s: float, van_ar: bool, turelem: timedelta = TURELEM) -> str | None:
    """Egy lépés (percenként). Visszaadja a parancsot: "be" | "ki" | None. bekapcsolva: a kapcsoló mostani állapota
    (None: nem tudni, pl. nyomógomb)."""
    a.uzenet = None
    ota = most - a.valtas if a.valtas is not None else None
    if a.sajat and bekapcsolva is True:
        a.latta_be = True
    if a.sajat and bekapcsolva is False and not a.latta_be and a.valtas_be:
        if ota is not None and ota < turelem:
            a.uzenet = "turelem"  # a kapcsoló még nem jelzett vissza
            return None
        # egyszer sem látszott bekapcsolva: a parancs nem sikerült – nem kézi közbenyúlás, később újra próbálja
        a.sajat, a.fut_ig, a.uzenet = False, None, "sikertelen"
        _valt(a, most, False)
        return None
    if a.sajat and bekapcsolva is False:  # kézzel kikapcsolták, amit ő kapcsolt be (és bekapcsolva látta)
        a.sajat, a.felulirva, a.fut_ig = False, True, None
        if not darabolhato:
            a.kesz = True
        return None
    if not a.sajat and not a.valtas_be and a.valtas is not None and not a.latta_ki:
        if bekapcsolva is not True:
            a.latta_ki = True  # kikapcsolva (vagy nem tudni, pl. nyomógomb): a „ki” rendben
        elif darabolhato and terv_most and van_ar and not a.felulirva:
            a.sajat, a.valtas_be, a.latta_be, a.latta_ki = True, True, True, True  # úgyis mennie kell: visszaveszi
            return None
        elif ota is not None and ota < turelem:
            a.uzenet = "turelem_ki"  # a kapcsoló még nem jelzett vissza
            return None
        elif a.ki_proba < KI_PROBA:
            a.ki_proba += 1
            a.valtas, a.uzenet = most, "ki_ujra"
            return "ki"
        else:
            a.latta_ki, a.uzenet = True, "sikertelen_ki"  # feladja: innentől kézi bekapcsolásként kezeli
            return None
    if a.sajat and dt_s > 0:
        a.kesz_kwh += kw_most * dt_s / 3600
    if a.felulirva:
        return None
    if not darabolhato:
        if a.fut_ig is not None:
            if most >= a.fut_ig:
                a.fut_ig, a.kesz = None, True
                if a.sajat:
                    a.sajat = False
                    _valt(a, most, False)
                    return "ki"
            return None
        if terv_most and not a.kesz and van_ar:
            a.fut_ig = most + NEGYED * max(negyedek, 1)
            a.sajat = True
            _valt(a, most, True)
            return "be"
        return None
    if terv_most and van_ar and not a.sajat:
        if bekapcsolva:  # már megy (kézzel): nem az övé, nem is kapcsolja ki
            return None
        a.sajat = True
        _valt(a, most, True)
        return "be"
    if not terv_most and a.sajat and van_ar:
        a.sajat = False
        _valt(a, most, False)
        return "ki"
    return None


def minido(a: Allapot, most: datetime, *, azonnal: bool = False, min_be: timedelta = MIN_BE,
           min_ki: timedelta = MIN_KI) -> tuple[bool, bool]:
    """(most_kell, most_tilos): nemrég kapcsolta be (és megy) – a mostani negyedórában is menjen; nemrég kapcsolt ki
    (vagy nem sikerült bekapcsolni) – a mostani negyedórában még ne induljon. Az Azonnal nem várja ki a kikapcsolt időt."""
    if a.valtas is None:
        return False, False
    ota = most - a.valtas
    kell = a.sajat and a.valtas_be and a.fut_ig is None and ota < min_be
    tilos = not a.sajat and not a.valtas_be and ota < min_ki and not azonnal
    return kell, tilos


def aram_a(kw: float, fazis: int, min_a: float | None = None, max_a: float | None = None) -> int:
    """Töltőáram amperben a teljesítményből (230 V fázisonként), a beállítható határok közé fogva, lefelé kerekítve."""
    a = int(kw * 1000 / 230 / max(fazis, 1))
    if min_a is not None:
        a = max(a, int(min_a))
    if max_a is not None:
        a = min(a, int(max_a))
    return a


def szabalyozo_ertek(kw: float, *, egyseg: str, fazis: int, nevleges_kw: float, lo: float | None = None,
                     hi: float | None = None, lepes: float | None = None) -> float:
    """1.1.0: általános teljesítményszabályozás – a tervezett teljesítményből a szabályozó (number) értéke az egysége
    szerint: A (fázisonként 230 V), W, kW vagy % (a névleges teljesítményhez). Lefelé kerekít a lépésközre (a korlátot
    soha nem lépi át), és a beállítható határok közé fogja."""
    e = (egyseg or "").strip().lower()
    if e == "a":
        v = kw * 1000 / 230 / max(fazis, 1)
    elif e == "w":
        v = kw * 1000
    elif e == "%":
        v = kw / nevleges_kw * 100 if nevleges_kw > 0 else 0.0
    else:  # kW, vagy egység nélkül
        v = kw
    if lepes and lepes > 0:
        alap = lo or 0.0
        v = alap + math.floor(round((v - alap) / lepes, 6)) * lepes
    if lo is not None:
        v = max(v, lo)
    if hi is not None:
        v = min(v, hi)
    return round(v, 3)


def szabalyozo_min_kw(*, egyseg: str, fazis: int, nevleges_kw: float, lo: float | None) -> float | None:
    """1.1.0: a szabályozó legkisebb értéke kW-ban (ha nincs beállítva külön minimum) – None, ha nem tudni."""
    if lo is None or lo <= 0:
        return None
    e = (egyseg or "").strip().lower()
    return round(lo * 230 * max(fazis, 1) / 1000 if e == "a" else lo / 1000 if e == "w"
                 else lo / 100 * nevleges_kw if e == "%" else lo, 3)
