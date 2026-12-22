"""1.2.0: előrejelzés és tény összevetése – Home Assistant nélkül.

Óránként egy rekord: az előrejelzett energia (kWh), amelyet az óra kezdete ELŐTT, az első alkalommal rögzít (befagyasztva –
így az összevetés tisztességes, nem a már ismert tényhez igazított előrejelzést méri), és a ténylegesen mért energia.
Két sorozat: a napelem-termelés (a nyers előrejelzés, szorzó nélkül) és a ház alapterhelése (a profil szerint várt vs.
a mért fogyasztás az ütemezett eszközök nélkül). Ebből a pontosság, és (1.4.0) a tanuló korrekció.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any

MEGORZES_NAP = 35


def kulcs(t: datetime) -> str:
    """Az óra kulcsa (UTC): 2026-12-22T10."""
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H")


def ora_kezdet(k: str) -> datetime:
    return datetime.strptime(k, "%Y-%m-%dT%H").replace(tzinfo=timezone.utc)


def elore_rogzit(rek: dict[str, list[float | None]], negyedek: dict[datetime, float], most: datetime,
                 horizont: timedelta = timedelta(hours=24)) -> None:
    """A még el nem kezdődött órák előrejelzett energiája (negyed → kW), ha az órára még nincs rögzítve."""
    orak: dict[str, float] = {}
    for q, kw in negyedek.items():
        if most < q < most + horizont:
            orak[kulcs(q)] = orak.get(kulcs(q), 0.0) + max(kw, 0.0) * 0.25
    for k, kwh in orak.items():
        if ora_kezdet(k) > most and k not in rek:
            rek[k] = [round(kwh, 4), None]


def teny_hozzaad(rek: dict[str, list[float | None]], most: datetime, kw: float | None, dt_s: float) -> None:
    """A mért teljesítmény (kW) dt_s másodpercnyi energiája a mostani órához (csak ha van rá előrejelzés)."""
    if kw is None or dt_s <= 0 or dt_s > 900:  # hosszú kiesés után nem pótol (nem tudni, mi volt közben)
        return
    if (r := rek.get(kulcs(most))) is not None:
        r[1] = round((r[1] or 0.0) + max(kw, 0.0) * dt_s / 3600, 4)


def tisztit(rek: dict[str, list[float | None]], most: datetime, napok: int = MEGORZES_NAP) -> None:
    hatar = kulcs(most - timedelta(days=napok))
    for k in [k for k in rek if k < hatar]:
        del rek[k]


def lezart(rek: dict[str, list[float | None]], most: datetime, napok: int = 14) -> list[tuple[str, float, float]]:
    """A lezárult órák (előrejelzés, tény) párjai az utolsó `napok` napból – csak ahol mindkettő van."""
    mostani, hatar = kulcs(most), kulcs(most - timedelta(days=napok))
    return [(k, r[0], r[1]) for k, r in sorted(rek.items()) if hatar <= k < mostani and r[0] is not None and r[1] is not None]


def statisztika(rek: dict[str, list[float | None]], most: datetime, napok: int = 14, *, csak_nappal: bool = False) -> dict[str, Any] | None:
    """Pontosság: arány (tény / előrejelzés), torzítás %, átlagos abszolút hiba % (az előrejelzett összeghez).
    csak_nappal: a napelemnél csak azok az órák, ahol az előrejelzés vagy a tény nem nulla (az éjszaka nem javít
    hamisan a hibán)."""
    parok = [(k, e, t) for k, e, t in lezart(rek, most, napok) if not csak_nappal or e > 0.01 or t > 0.01]
    if not parok:
        return None
    e_ossz, t_ossz = sum(e for _, e, _ in parok), sum(t for _, _, t in parok)
    mae = sum(abs(t - e) for _, e, t in parok)
    return {"orak": len(parok), "napok": len({k[:10] for k, _, _ in parok}), "elore_kwh": round(e_ossz, 2),
            "teny_kwh": round(t_ossz, 2), "arany": round(t_ossz / e_ossz, 3) if e_ossz > 0.01 else None,
            "torzitas_szazalek": round((e_ossz - t_ossz) / e_ossz * 100, 1) if e_ossz > 0.01 else None,
            "mae_szazalek": round(mae / e_ossz * 100, 1) if e_ossz > 0.01 else None}


def orankenti_arany(rek: dict[str, list[float | None]], most: datetime, tz: tzinfo, napok: int = 21,
                    min_nap: int = 5) -> dict[int, float]:
    """(1.4.0-hoz) helyi óránként a tény / előrejelzés arány, ahol legalább `min_nap` napnyi, nem nulla adat van."""
    orak: dict[int, list[tuple[float, float]]] = {}
    for k, e, t in lezart(rek, most, napok):
        if e > 0.01:
            orak.setdefault(ora_kezdet(k).astimezone(tz).hour, []).append((e, t))
    return {h: round(sum(t for _, t in v) / sum(e for e, _ in v), 3) for h, v in orak.items() if len(v) >= min_nap}
