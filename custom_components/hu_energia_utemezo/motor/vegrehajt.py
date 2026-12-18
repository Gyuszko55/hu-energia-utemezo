"""0.2: a terv végrehajtása – eszközönként mit tegyen most a kapcsolóval. Home Assistant nélkül.

Szabályok:
- Csak azt kapcsolja ki, amit ő kapcsolt be (`sajat`).
- Ha a felhasználó kézzel közbenyúl (kikapcsolja, amit az ütemező bekapcsolt), a ciklus végéig (a határidőig) nem nyúl
  az eszközhöz.
- A nem megszakítható fogyasztó (mosogatógép) egyszer indul, és a futás végéig megy; utána a ciklus végéig kész.
- Fix igénynél (töltöttség-szenzor nélkül) a ténylegesen bekapcsolt idő × teljesítmény csökkenti a hátralévő igényt.
- Érvényes terv nélkül (`van_ar` hamis: nincs árgörbe és határidő, vagy nincs töltöttség-adat) nem kapcsol se be, se ki:
  ami megy, megy tovább. A nem megszakítható futás vége ettől függetlenül kikapcsol.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

NEGYED = timedelta(minutes=15)


@dataclass
class Allapot:
    sajat: bool = False  # az ütemező kapcsolta be, és még be van kapcsolva
    ciklus: datetime | None = None  # a határidő, amelyre a mostani ciklus szól
    kesz_kwh: float = 0.0  # a ciklusban már leadott energia (fix igénynél)
    fut_ig: datetime | None = None  # nem megszakítható futás vége
    kesz: bool = False  # nem megszakítható: lefutott ebben a ciklusban
    felulirva: bool = False  # kézzel közbenyúltak: a ciklus végéig nem nyúl hozzá
    legionella: datetime | None = None  # 0.3, bojler: mikor érte el utoljára a legionella-hőfokot

    def adat(self) -> dict:
        return {"sajat": self.sajat, "ciklus": self.ciklus.isoformat() if self.ciklus else None,
                "kesz_kwh": round(self.kesz_kwh, 3), "fut_ig": self.fut_ig.isoformat() if self.fut_ig else None,
                "kesz": self.kesz, "felulirva": self.felulirva,
                "legionella": self.legionella.isoformat() if self.legionella else None}

    @classmethod
    def betolt(cls, d: dict | None) -> Allapot:
        d = d or {}
        ido = lambda k: datetime.fromisoformat(d[k]) if d.get(k) else None  # noqa: E731
        return cls(bool(d.get("sajat")), ido("ciklus"), float(d.get("kesz_kwh") or 0), ido("fut_ig"),
                   bool(d.get("kesz")), bool(d.get("felulirva")), ido("legionella"))


def uj_ciklus(a: Allapot, hatarido: datetime | None) -> None:
    if a.ciklus != hatarido:
        a.ciklus, a.kesz_kwh, a.kesz, a.felulirva = hatarido, 0.0, False, False
        if not a.sajat:
            a.fut_ig = None


def lepes(a: Allapot, most: datetime, *, terv_most: bool, kw_most: float, darabolhato: bool, negyedek: int,
          bekapcsolva: bool | None, dt_s: float, van_ar: bool) -> str | None:
    """Egy lépés (percenként). Visszaadja a parancsot: "be" | "ki" | None. bekapcsolva: a kapcsoló mostani állapota
    (None: nem tudni, pl. nyomógomb)."""
    if a.sajat and bekapcsolva is False:  # kézzel kikapcsolták, amit ő kapcsolt be
        a.sajat, a.felulirva, a.fut_ig = False, True, None
        if not darabolhato:
            a.kesz = True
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
                    return "ki"
            return None
        if terv_most and not a.kesz and van_ar:
            a.fut_ig = most + NEGYED * max(negyedek, 1)
            a.sajat = True
            return "be"
        return None
    if terv_most and van_ar and not a.sajat:
        if bekapcsolva:  # már megy (kézzel): nem az övé, nem is kapcsolja ki
            return None
        a.sajat = True
        return "be"
    if not terv_most and a.sajat and van_ar:
        a.sajat = False
        return "ki"
    return None


def aram_a(kw: float, fazis: int, min_a: float | None = None, max_a: float | None = None) -> int:
    """Töltőáram amperben a teljesítményből (230 V fázisonként), a beállítható határok közé fogva, lefelé kerekítve."""
    a = int(kw * 1000 / 230 / max(fazis, 1))
    if min_a is not None:
        a = max(a, int(min_a))
    if max_a is not None:
        a = min(a, int(max_a))
    return a
