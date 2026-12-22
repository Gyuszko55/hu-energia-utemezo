"""0.8.0: előrejelzések – Home Assistant nélkül, tiszta függvények.

- napelem: a termelés-előrejelző szenzor jellemzőiből negyedórás kW-görbe (Solcast `detailedForecast`,
  Open-Meteo Solar Forecast / Forecast.Solar `watts`, vagy általános `forecast` lista);
- fogyasztás: a házmérő óránkénti statisztikájából napszakos alapterhelés-profil (óvatos, felső-negyedes érték);
- energiatároló: mikor éri meg meríteni (a visszatöltés ára / hatásfok + kopás alatt nem).
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, tzinfo
from typing import Any

NEGYED = timedelta(minutes=15)


def _ido(x: Any) -> datetime | None:
    if isinstance(x, datetime):
        t = x
    elif isinstance(x, str):
        try:
            t = datetime.fromisoformat(x.replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    return t if t.tzinfo is not None else None  # időzóna nélkül nem tudni, mikor: kihagyja


def _szam(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _pv(x: Any, oszto: float = 1.0) -> float | None:
    """1.0.1: előre jelzett termelés kW-ban – a negatív 0, a képtelen (> 1000 kW, nan, inf) érvénytelen."""
    v = _szam(x)
    if v is None:
        return None
    v = max(v / oszto, 0.0)
    return v if v <= 1000 else None


def _egyedi(ki: list[tuple[datetime, float]]) -> list[tuple[datetime, float]]:
    """1.0.1: azonos időpontú pontokból egy (az átlaguk) – egy forrás kétszer adott időpont ne számítson kétszer."""
    tar: dict[datetime, list[float]] = {}
    for t, v in ki:
        tar.setdefault(t, []).append(v)
    return sorted((t, sum(v) / len(v)) for t, v in tar.items())


def pv_friss(pontok: list[tuple[datetime, float]], most: datetime, frissitve: datetime | None = None,
             max_kor: timedelta = timedelta(hours=36)) -> str:
    """1.0.1: az előrejelzés használható-e. "nincs": nincs pont; "lejart": nincs pont a mostani időponttól előre
    (az előrejelzés nem frissült); "elavult": a szenzor `max_kor`-nál régebben frissült; "ok"."""
    if not pontok:
        return "nincs"
    if pontok[-1][0] < most - timedelta(hours=1):
        return "lejart"
    if frissitve is not None and most - frissitve > max_kor:
        return "elavult"
    return "ok"


def _negyed(t: datetime) -> datetime:
    return t.replace(minute=t.minute - t.minute % 15, second=0, microsecond=0)


def pv_pontok(attr: dict[str, Any]) -> list[tuple[datetime, float]]:
    """A szenzor jellemzőiből (kezdet, kW) pontok, időrendben. Felismert formák:
    - Solcast: detailedForecast / detailedHourly = [{period_start, pv_estimate (kW)}];
    - Open-Meteo Solar Forecast, Forecast.Solar (régi): watts = {időpont: W};
    - általános: forecast = [{datetime | period_start | t, kw | pv_estimate | watts | power}] (watts/power: W)."""
    ki: list[tuple[datetime, float]] = []
    for kulcs in ("detailedForecast", "detailedHourly"):
        lista = attr.get(kulcs)
        if isinstance(lista, list) and lista:
            for p in lista:
                if isinstance(p, dict) and (t := _ido(p.get("period_start"))) and (v := _pv(p.get("pv_estimate"))) is not None:
                    ki.append((t, v))
            if ki:
                return _egyedi(ki)
    watts = attr.get("watts")
    if isinstance(watts, dict):
        for k, v in watts.items():
            if (t := _ido(k)) and (w := _pv(v, 1000)) is not None:
                ki.append((t, w))
        if ki:
            return _egyedi(ki)
    lista = attr.get("forecast")
    if isinstance(lista, list):
        for p in lista:
            if not isinstance(p, dict):
                continue
            t = _ido(p.get("datetime") or p.get("period_start") or p.get("t"))
            v = _pv(p.get("kw", p.get("pv_estimate")))
            if v is None:
                v = _pv(p.get("watts", p.get("power")), 1000)
            if t and v is not None:
                ki.append((t, v))
    return _egyedi(ki)


def pv_negyedek(pontok: list[tuple[datetime, float]], szorzo: float = 1.0) -> dict[datetime, float]:
    """Negyedórás termelés (kW): minden pont a következő pontig (vagy, az utolsó, az előző lépésközig) tart; a negyedóra
    értéke az időarányos átlag. szorzo: óvatossági szorzó (pl. 0,8 – az előrejelzés gyakran túlbecsül)."""
    if not pontok:
        return {}
    ki: dict[datetime, float] = {}
    for i, (t, kw) in enumerate(pontok):
        if i + 1 < len(pontok):
            veg = pontok[i + 1][0]
        else:
            veg = t + (t - pontok[i - 1][0] if i > 0 else timedelta(hours=1))
        if veg - t > timedelta(hours=2):
            veg = t + timedelta(hours=1)  # hézag: nem nyújtja ki
        q = _negyed(t)
        while q < veg:
            a, b = max(q, t), min(q + NEGYED, veg)
            if b > a:
                s = (b - a).total_seconds()
                ki[q] = ki.get(q, 0.0) + kw * s
            q += NEGYED
    return {q: round(ki[q] / 900 * szorzo, 3) for q in ki}  # a lefedetlen rész nulla termelés


def tobblet_elore(pv: dict[datetime, float], alap: dict[datetime, float], alap_kw: float, t0: datetime) -> dict[datetime, float]:
    """A várható napelem-többlet negyedóránként (a mostani negyed után): termelés − a ház alapterhelése, ha pozitív."""
    return {q: round(p - alap.get(q, alap_kw), 3) for q, p in pv.items() if q > t0 and p - alap.get(q, alap_kw) > 0.01}


def profil(pontok: list[tuple[datetime, float]], tz: tzinfo, *, hanyad: float = 0.75, min_nap: int = 3) -> dict[int, float]:
    """Napszakos alapterhelés: a helyi óránkénti átlagteljesítményekből (kW) óránként a `hanyad`-os érték (alap: felső
    negyed – óvatos: a korlát szempontjából inkább több, a többlet szempontjából inkább kevesebb). Ha egy órára
    `min_nap`-nál kevesebb nap adata van, az óra kimarad (a beállított állandó alapterhelés marad)."""
    orak: dict[int, list[float]] = {}
    for t, kw in pontok:
        if kw is None or not math.isfinite(kw) or kw < 0:
            continue
        orak.setdefault(t.astimezone(tz).hour, []).append(kw)
    ki: dict[int, float] = {}
    for o, lista in orak.items():
        if len(lista) < min_nap:
            continue
        lista.sort()
        k = (len(lista) - 1) * hanyad
        a, b = math.floor(k), math.ceil(k)
        ki[o] = round(lista[a] + (lista[b] - lista[a]) * (k - a), 3)
    return ki


def alap_negyedek(profil_: dict[int, float], negyedek: list[datetime], tz: tzinfo) -> dict[datetime, float]:
    """A profil a tervezett negyedórákra (helyi óra szerint)."""
    return {q: profil_[h] for q in negyedek if (h := q.astimezone(tz).hour) in profil_}


def akku_dontes(arak: dict[datetime, float], most: datetime, *, soc: float, min_soc: float, kapacitas_kwh: float,
                alap: dict[datetime, float], alap_kw: float, tobblet: dict[datetime, float], tobblet_ar: float | None,
                hatasfok: float = 0.9, kopas_ft: float = 0.0, horizont: timedelta = timedelta(hours=24),
                kisuto_kw: float | None = None, kisut_hatasfok: float | None = None) -> tuple[str, str]:
    """Merítsen-e most az energiatároló (önfogyasztás) vagy tartson. A tárolt energia annyit ér, amennyiért a
    legolcsóbban visszatölthető (a következő 24 órában a legolcsóbb negyed, vagy a várható napelem-többlet az átvételi
    áron), osztva a körhatásfokkal, plusz a kopás. Csak az ennél drágább negyedórákban éri meg meríteni; a meglévő
    energia a legdrágább ilyen negyedórákra jut (a ház alapterhelése szerint). Ha a mostani köztük van: merít.
    1.1.0: a tárolt energiából a merítési hatásfokkal kevesebb jut a házba (alapból a körhatásfok négyzetgyöke), és
    negyedóránként legfeljebb a merítési teljesítménnyel (kisuto_kw) – ami e fölött kell, az a hálózatból jön."""
    t0 = _negyed(most)
    ido = sorted(q for q in arak if t0 <= q < t0 + horizont)
    if not ido or t0 not in arak:
        return "onfogyasztas", "nincs ár a mostani negyedórára – a ház fogyasztását az energiatároló fedezi"
    tolt = min(arak[q] for q in ido)
    if tobblet and tobblet_ar is not None and any(tobblet.get(q, 0) > 0.2 for q in ido):
        tolt = min(tolt, tobblet_ar)
    kuszob = tolt / max(hatasfok, 0.1) + kopas_ft
    k_h = kisut_hatasfok if kisut_hatasfok else math.sqrt(max(hatasfok, 0.01))
    hasznos = max(soc - min_soc, 0.0) / 100 * kapacitas_kwh * min(k_h, 1.0)
    erdemes = sorted((q for q in ido if arak[q] >= kuszob), key=lambda q: (-arak[q], q))
    juttat: set[datetime] = set()
    for q in erdemes:
        if hasznos <= 1e-6:
            break
        juttat.add(q)
        p = max(alap.get(q, alap_kw), 0.05)
        hasznos -= (min(p, kisuto_kw) if kisuto_kw else p) * 0.25
    most_ar = arak[t0]
    if t0 in juttat:
        return "onfogyasztas", (f"megéri meríteni: most {most_ar:.0f} Ft/kWh, a visszatöltés a veszteséggel és a kopással "
                                f"{kuszob:.0f} Ft/kWh")
    if most_ar < kuszob:
        return "tartas", (f"nem éri meg meríteni: most {most_ar:.0f} Ft/kWh, a visszatöltés a veszteséggel és a kopással "
                          f"{kuszob:.0f} Ft/kWh lenne")
    return "tartas", f"a drágább negyedórákra tartogatja (most {most_ar:.0f} Ft/kWh; a tárolt energia nem elég mindenre)"
