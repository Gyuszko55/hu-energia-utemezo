"""1.0.1: a kismegszakító-korlát számításai – Home Assistant nélkül (a koordinátor szétbontásának első lépése)."""

from __future__ import annotations

from collections.abc import Iterable


def terheles_arany(haz_kw: float | None, korlat_kw: float | None, fazis_kw: Iterable[float | None],
                   fazis_korlat_kw: float | None) -> float:
    """A legnagyobb terhelési arány: a ház összesen a teljes korláthoz, és minden fázis a fázisonkénti korláthoz.
    Egy fázis túlterhelése akkor is számít, ha az összesített terhelés még a korlát alatt van (1.0.1: korábban, ha a
    házmérő adott értéket, a fázisok kimaradtak)."""
    aranyok: list[float] = []
    if korlat_kw and haz_kw is not None:
        aranyok.append(haz_kw / korlat_kw)
    if fazis_korlat_kw:
        aranyok.extend(x / fazis_korlat_kw for x in fazis_kw if x is not None)
    return max(aranyok, default=0.0)
