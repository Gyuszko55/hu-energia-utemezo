"""0.5.1: futásnapló – egy eszköz korábbi futásai (kezdet, vég, fogyasztás, legnagyobb teljesítmény, költség).

Home Assistant nélkül is futtatható (tesztelhető). Az időpontok időzónásak (UTC)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

KUSZOB_KW = 0.02  # e fölött működik (a készenléti fogyasztás ennél kisebb)
SZUNET = timedelta(minutes=15)  # ennél rövidebb szünet (áztatás, szárítás) még ugyanaz a futás
MIN_KWH = 0.02  # ennél kisebb „futás” csak tüske (pl. bekapcsoláskor), nem kerül a naplóba
ORA_MIN_KWH = 0.15  # óránkénti adatból ennél kisebb futást nem vesz fel (ott a tüskék nem különíthetők el)
ORA_KUSZOB_KWH = 0.01  # óránkénti adatból ennyi fölött volt működés az órában
MAX_DB = 400  # eszközönként ennyi futást őriz meg


@dataclass
class Futas:
    tol: datetime
    ig: datetime
    kwh: float
    max_kw: float | None = None
    ft: float | None = None
    felbontas: str = "perc"  # perc | ora (óránkénti összesítésből visszatöltve: a kezdet csak órára pontos)
    inditotta: str | None = None  # utemezo | kezi | None (visszatöltve: nem tudni)

    def adat(self) -> dict:
        return {"tol": self.tol.isoformat(), "ig": self.ig.isoformat(), "kwh": round(self.kwh, 3),
                "max_kw": None if self.max_kw is None else round(self.max_kw, 3),
                "ft": None if self.ft is None else round(self.ft, 1), "felbontas": self.felbontas, "inditotta": self.inditotta}

    @classmethod
    def betolt(cls, d: dict) -> Futas:
        return cls(datetime.fromisoformat(d["tol"]), datetime.fromisoformat(d["ig"]), float(d.get("kwh") or 0),
                   None if d.get("max_kw") is None else float(d["max_kw"]), None if d.get("ft") is None else float(d["ft"]),
                   d.get("felbontas") or "perc", d.get("inditotta"))


def futasok_meresbol(pontok: list[tuple[datetime, float | None]], veg: datetime, kuszob_kw: float = KUSZOB_KW,
                     szunet: timedelta = SZUNET, min_kwh: float = MIN_KWH) -> list[Futas]:
    """Futások a mért teljesítmény (kW) állapotváltozásaiból. Egy érték a következő változásig (az utolsó `veg`-ig)
    érvényes; egy kimaradt szakasz legfeljebb egy órát számít. A még tartó futás vége `veg`."""
    ki: list[Futas] = []
    cur: Futas | None = None
    utolso: datetime | None = None  # utoljára mikor ment
    pontok = sorted((t, p) for t, p in pontok if t <= veg)
    for n, (t, p) in enumerate(pontok):
        t2 = pontok[n + 1][0] if n + 1 < len(pontok) else veg
        megy = p is not None and p > kuszob_kw
        if megy:
            if cur is not None and utolso is not None and t - utolso > szunet:
                ki.append(cur)
                cur = None
            if cur is None:
                cur = Futas(t, t2, 0.0, 0.0)
            cur.ig, utolso = t2, t2
            cur.max_kw = max(cur.max_kw or 0.0, p)
            cur.kwh += p * min((t2 - t).total_seconds(), 3600) / 3600  # a küszöb alatti (készenléti) szakasz nem számít
    if cur is not None:
        ki.append(cur)
    return [f for f in ki if f.kwh >= min_kwh]


def futasok_orasbol(orak: list[tuple[datetime, float | None]], kuszob_kwh: float = ORA_KUSZOB_KWH,
                    min_kwh: float = ORA_MIN_KWH) -> list[Futas]:
    """Futások óránkénti átlagteljesítményből (kW, az óra kezdetével). Az egymást követő működő órák egy futás; egy
    üres óra még nem szakítja meg (a mosogatógép szárítása alig fogyaszt). A kezdet és a vég csak órára pontos."""
    ki: list[Futas] = []
    cur: Futas | None = None
    for t, p in sorted(orak):
        if p is not None and p > kuszob_kwh:
            if cur is not None and t - cur.ig > timedelta(hours=1):
                ki.append(cur)
                cur = None
            if cur is None:
                cur = Futas(t, t + timedelta(hours=1), 0.0, None, felbontas="ora")
            cur.ig = t + timedelta(hours=1)
            cur.kwh += p
    if cur is not None:
        ki.append(cur)
    return [f for f in ki if f.kwh >= min_kwh]


def _atfed(a: Futas, b: Futas) -> bool:
    return a.tol < b.ig and b.tol < a.ig


def hozzaad(naplo: list[Futas], uj: list[Futas], max_db: int = MAX_DB) -> list[Futas]:
    """Új futások a naplóba. Átfedésnél a pontosabb marad (percre pontos az órás helyett; azonos felbontásnál a későbbi
    véggel – a teljesebb – és az ismert indítóval). Időrendben, a legrégebbiek esnek ki."""
    ki = list(naplo)
    for f in uj:
        utk = [g for g in ki if _atfed(g, f)]
        if not utk:
            ki.append(f)
            continue
        jobb = all((f.felbontas == "perc" and g.felbontas == "ora")
                   or (f.felbontas == g.felbontas and (f.ig, f.inditotta is not None) >= (g.ig, g.inditotta is not None))
                   for g in utk)
        if jobb:
            if f.inditotta is None:
                f.inditotta = next((g.inditotta for g in utk if g.inditotta), None)
            if f.ft is None:
                f.ft = next((g.ft for g in utk if g.ft is not None), None)
            ki = [g for g in ki if g not in utk] + [f]
    ki.sort(key=lambda g: g.tol)
    return ki[-max_db:]


def havonta(naplo: list[Futas], tz) -> list[dict]:
    """Havi összesítés (helyi idő szerinti hónap): darab, kWh, Ft (ha minden futásnak ismert a költsége)."""
    h: dict[str, dict] = {}
    for f in naplo:
        k = f.tol.astimezone(tz).strftime("%Y-%m")
        x = h.setdefault(k, {"honap": k, "db": 0, "kwh": 0.0, "ft": 0.0, "ft_ismert": True})
        x["db"] += 1
        x["kwh"] += f.kwh
        if f.ft is None:
            x["ft_ismert"] = False
        else:
            x["ft"] += f.ft
    return [{"honap": x["honap"], "db": x["db"], "kwh": round(x["kwh"], 2), "ft": round(x["ft"]) if x["ft_ismert"] else None}
            for x in sorted(h.values(), key=lambda x: x["honap"])]
