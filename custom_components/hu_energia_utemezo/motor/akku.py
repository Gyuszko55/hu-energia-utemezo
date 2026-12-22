"""1.2.0: előretekintő energiatároló-stratégia és 24 órás töltöttség-előrejelzés – Home Assistant nélkül.

A 0.8.0-s döntés a mostani töltöttségből indult, és a tárolt energiát egy összegként osztotta szét a legdrágább
negyedórákra. Ez a modell időrendben számol: a tároló a következő 24 órában a tervezett hálózati töltésből és a várható
napelem-többletből töltődik (a töltési teljesítménnyel és -hatásfokkal, a kapacitásig), és a ház alapterhelését fedezi
(a merítési teljesítménnyel és -hatásfokkal, a minimum töltöttségig). A merítést a legdrágább, megérő negyedórákra
osztja úgy, hogy a töltöttség egyetlen későbbi negyedórában se essen a minimum alá – így a délutáni napelem-töltés
előtt is merít, ha a nap úgyis visszatölti, és nem merít olyan negyedórában, amelyet a napelem fedez.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta

NEGYED = timedelta(minutes=15)


def _negyed(t: datetime) -> datetime:
    return t.replace(minute=t.minute - t.minute % 15, second=0, microsecond=0)


@dataclass
class Strategia:
    mod: str  # onfogyasztas | tartas
    miert: str
    kuszob: float | None = None  # a merítés ennél drágább negyedórában éri meg (Ft/kWh)
    merites: dict[datetime, float] = field(default_factory=dict)  # negyed → a házba jutó energia (kWh)
    palya: list[tuple[datetime, float]] = field(default_factory=list)  # negyed vége → töltöttség (%)

    @property
    def merites_kwh(self) -> float:
        return round(sum(self.merites.values()), 3)

    def orankent(self) -> list[tuple[datetime, float]]:
        """A pálya óránként (az órák végén) – a szenzor jellemzőjéhez."""
        return [(t, s) for t, s in self.palya if t.minute == 0]


def _szimulal(ido: list[datetime], e0: float, e_min: float, e_max: float, be: dict[datetime, float],
              ki: dict[datetime, float]) -> list[float]:
    """A tárolt energia (kWh) minden negyed végén: előbb töltődik (a kapacitásig), aztán merít."""
    e, sor = e0, []
    for q in ido:
        e = min(e + be.get(q, 0.0), max(e_max, e))
        e -= ki.get(q, 0.0)
        sor.append(e)
    return sor


def akku_strategia(arak: dict[datetime, float], most: datetime, *, soc: float, min_soc: float, kapacitas_kwh: float,
                   alap: dict[datetime, float], alap_kw: float, tobblet: dict[datetime, float], tobblet_ar: float | None,
                   hatasfok: float = 0.9, kopas_ft: float = 0.0, horizont: timedelta = timedelta(hours=24),
                   kisuto_kw: float | None = None, tolto_kw: float | None = None, kisut_hatasfok: float | None = None,
                   tolt_hatasfok: float | None = None, max_soc: float = 100.0,
                   tolt_terv: dict[datetime, float] | None = None) -> Strategia:
    """A merítési terv a következő `horizont`-ra. tolt_terv: a tervező hálózati töltése (negyed → kW)."""
    t0 = _negyed(most)
    ido = sorted(q for q in arak if t0 <= q < t0 + horizont)
    if not ido or t0 not in arak:
        return Strategia("onfogyasztas", "nincs ár a mostani negyedórára – a ház fogyasztását az energiatároló fedezi")
    k_h = min(kisut_hatasfok, 1.0) if kisut_hatasfok else math.sqrt(max(hatasfok, 0.01))
    t_h = min(tolt_hatasfok, 1.0) if tolt_hatasfok else max(hatasfok, 0.01) / k_h
    kor = k_h * t_h
    tolt = min(arak[q] for q in ido)
    if tobblet and tobblet_ar is not None and any(tobblet.get(q, 0) > 0.2 for q in ido):
        tolt = min(tolt, tobblet_ar)
    kuszob = tolt / max(kor, 0.1) + kopas_ft
    e_min, e_max = min_soc / 100 * kapacitas_kwh, max_soc / 100 * kapacitas_kwh
    e0 = soc / 100 * kapacitas_kwh
    # töltés: a tervezett hálózati töltés és a várható napelem-többlet (a töltési teljesítményig), a töltési hatásfokkal
    be: dict[datetime, float] = {}
    for q in ido:
        p = (tolt_terv or {}).get(q, 0.0) + max(tobblet.get(q, 0.0), 0.0)
        if tolto_kw:
            p = min(p, tolto_kw)
        if p > 0:
            be[q] = p * 0.25 * t_h
    # merítési jelöltek: megérő ár, és a házat nem a napelem fedezi, és nem tölt a hálózatról ugyanakkor
    jeloltek = sorted((q for q in ido if arak[q] >= kuszob and tobblet.get(q, 0.0) <= 0.01
                       and not (tolt_terv or {}).get(q)), key=lambda q: (-arak[q], q))
    ki: dict[datetime, float] = {}  # a tárolóból kivett energia (kWh)
    for q in jeloltek:
        p = max(alap.get(q, alap_kw), 0.05)
        if kisuto_kw:
            p = min(p, kisuto_kw)
        kell = p * 0.25 / k_h
        sor = _szimulal(ido, e0, e_min, e_max, be, ki)
        i = ido.index(q)
        tartalek = min(sor[i:]) - e_min
        if tartalek <= 1e-3:
            continue
        ki[q] = min(kell, tartalek)
    sor = _szimulal(ido, e0, e_min, e_max, be, ki)
    palya = [(q + NEGYED, round(max(min(e / kapacitas_kwh * 100, 100.0), 0.0), 1)) for q, e in zip(ido, sor)]
    merites = {q: round(v * k_h, 3) for q, v in ki.items()}
    most_ar = arak[t0]
    s = Strategia("tartas", "", round(kuszob, 1), merites, palya)
    if t0 in ki:
        s.mod, s.miert = "onfogyasztas", (f"megéri meríteni: most {most_ar:.0f} Ft/kWh, a visszatöltés a veszteséggel és "
                                          f"a kopással {kuszob:.0f} Ft/kWh")
    elif tobblet.get(t0, 0.0) > 0.01 and most_ar >= kuszob:
        s.mod, s.miert = "onfogyasztas", "a házat most a napelem fedezi"
    elif most_ar < kuszob:
        s.miert = (f"nem éri meg meríteni: most {most_ar:.0f} Ft/kWh, a visszatöltés a veszteséggel és a kopással "
                   f"{kuszob:.0f} Ft/kWh lenne")
    else:
        s.miert = f"a drágább negyedórákra tartogatja (most {most_ar:.0f} Ft/kWh; a tárolt energia nem elég mindenre)"
    return s
