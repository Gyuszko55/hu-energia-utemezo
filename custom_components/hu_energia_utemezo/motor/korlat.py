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


def tuske(arany: float, *, tul_elozo: bool, van_elozo: bool, tures: float) -> bool:
    """0.6.0 (1.1.0: kiemelve): rövid túlterhelési csúcs-e. Csak az első túlterhelt percben, ha legfeljebb `tures`-
    szeres, és van előző (nem túlterhelt) mérés, amire visszaállhat; ha a következő percben is tart, valódi túlterhelés."""
    return arany > 1 and not tul_elozo and arany <= tures and van_elozo


def fazis_teher(p: float, fazis: int | None) -> list[float]:
    """Egy eszköz teljesítményének megoszlása a fázisokon: egyfázisú a sajátján, háromfázisú harmadával, az ismeretlen
    óvatosan mindhármon teljes értékkel."""
    return [p if fazis is None or fazis == i + 1 else p / 3 if fazis == 0 else 0.0 for i in range(3)]
