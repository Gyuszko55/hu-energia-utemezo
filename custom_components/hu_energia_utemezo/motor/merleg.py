"""1.1.0: egységes energiamérleg – Home Assistant nélkül.

Előjelek: napelem ≥ 0 (termelés); energiatároló + töltés / − merítés; hálózat + vétel / − betáplálás; ház ≥ 0.
Mérleg: napelem + hálózat = ház + energiatároló. Ha egy tag nincs mérve, a többiből számolja (és jelzi); ha mind
mérve van, az eltérés a mérések pontatlansága (vagy egy kimaradt fogyasztó).
"""

from __future__ import annotations

from typing import Any


def energiamerleg(*, pv_kw: float | None, akku_kw: float | None, halozat_kw: float | None, haz_kw: float | None,
                  utemezett_kw: float = 0.0, van_pv: bool = False, van_akku: bool = False) -> dict[str, Any]:
    """Az energiafolyamok egy modellben. van_pv / van_akku: be van-e állítva ilyen mérő (ha nincs, a tag 0, nem
    ismeretlen). Visszaad: a négy folyamot (kW), az ütemezett és az egyéb fogyasztást, az eltérést és hogy mi számolt."""
    pv = pv_kw if van_pv else 0.0
    akku = akku_kw if van_akku else 0.0
    tagok = {"pv_kw": pv, "akku_kw": akku, "halozat_kw": halozat_kw, "haz_kw": haz_kw}
    hianyzo = [k for k, v in tagok.items() if v is None]
    szamolt = None
    elteres = None
    if len(hianyzo) == 1:
        szamolt = hianyzo[0]
        p, a, h, z = (tagok[k] or 0.0 for k in ("pv_kw", "akku_kw", "halozat_kw", "haz_kw"))
        tagok[szamolt] = {"pv_kw": z + a - h, "akku_kw": p + h - z, "halozat_kw": z + a - p, "haz_kw": p + h - a}[szamolt]
    elif not hianyzo:
        elteres = tagok["pv_kw"] + tagok["halozat_kw"] - tagok["haz_kw"] - tagok["akku_kw"]
    ki: dict[str, Any] = {k: None if v is None else round(v, 3) for k, v in tagok.items()}
    ki["utemezett_kw"] = round(max(utemezett_kw, 0.0), 3)
    ki["egyeb_kw"] = None if ki["haz_kw"] is None else round(max(ki["haz_kw"] - ki["utemezett_kw"], 0.0), 3)
    ki["elteres_kw"] = None if elteres is None else round(elteres, 3)
    ki["szamolt"] = szamolt
    ki["teljes"] = len(hianyzo) <= 1
    if ki["teljes"] and ki["haz_kw"] and ki["haz_kw"] > 0:  # a ház fogyasztásának forrása
        ki["onellatas_szazalek"] = round(min(max(1 - max(ki["halozat_kw"], 0.0) / ki["haz_kw"], 0.0), 1.0) * 100, 1)
    else:
        ki["onellatas_szazalek"] = None
    return ki
