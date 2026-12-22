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
    atlag_ar: float | None = None  # 0.9.0: a futás napjának átlagára (Ft/kWh) – ehhez mért a megtakarítás
    terv_ft: float | None = None  # 0.9.0: az ütemező indításakor tervezett költség

    @property
    def megtakaritas(self) -> float | None:
        """0.9.0: mennyivel olcsóbb, mint a nap átlagárán (negatív: drágább)."""
        return None if self.ft is None or self.atlag_ar is None else round(self.kwh * self.atlag_ar - self.ft, 1)

    def adat(self) -> dict:
        return {"tol": self.tol.isoformat(), "ig": self.ig.isoformat(), "kwh": round(self.kwh, 3),
                "max_kw": None if self.max_kw is None else round(self.max_kw, 3),
                "ft": None if self.ft is None else round(self.ft, 1), "felbontas": self.felbontas, "inditotta": self.inditotta,
                "atlag_ar": None if self.atlag_ar is None else round(self.atlag_ar, 2),
                "terv_ft": None if self.terv_ft is None else round(self.terv_ft, 1), "megtakaritas_ft": self.megtakaritas}

    @classmethod
    def betolt(cls, d: dict) -> Futas:
        return cls(datetime.fromisoformat(d["tol"]), datetime.fromisoformat(d["ig"]), float(d.get("kwh") or 0),
                   None if d.get("max_kw") is None else float(d["max_kw"]), None if d.get("ft") is None else float(d["ft"]),
                   d.get("felbontas") or "perc", d.get("inditotta"),
                   None if d.get("atlag_ar") is None else float(d["atlag_ar"]), None if d.get("terv_ft") is None else float(d["terv_ft"]))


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


def _osszeg(naplo: list[Futas], kulcs, tz) -> list[dict]:
    h: dict[str, dict] = {}
    for f in naplo:
        k = kulcs(f.tol.astimezone(tz))
        x = h.setdefault(k, {"k": k, "db": 0, "kwh": 0.0, "ft": 0.0, "ft_ismert": True, "meg": 0.0, "meg_db": 0,
                             "terv": 0.0, "teny": 0.0, "terv_db": 0})
        x["db"] += 1
        x["kwh"] += f.kwh
        if f.ft is None:
            x["ft_ismert"] = False
        else:
            x["ft"] += f.ft
        if (m := f.megtakaritas) is not None:
            x["meg"] += m
            x["meg_db"] += 1
        if f.terv_ft is not None and f.ft is not None:
            x["terv"] += f.terv_ft
            x["teny"] += f.ft
            x["terv_db"] += 1
    return [{"k": x["k"], "db": x["db"], "kwh": round(x["kwh"], 2), "ft": round(x["ft"]) if x["ft_ismert"] else None,
             "megtakaritas_ft": round(x["meg"]) if x["meg_db"] else None,
             "terv_ft": round(x["terv"]) if x["terv_db"] else None, "teny_ft": round(x["teny"]) if x["terv_db"] else None}
            for x in sorted(h.values(), key=lambda x: x["k"])]


def havonta(naplo: list[Futas], tz) -> list[dict]:
    """Havi összesítés (helyi idő szerinti hónap): darab, kWh, Ft (ha minden futásnak ismert a költsége); 0.9.0:
    megtakarítás a napi átlagárhoz képest (az ismert árú futásokból), tervezett és tényleges költség (az ütemező
    indította futásokból)."""
    return [{"honap": x.pop("k")} | x for x in _osszeg(naplo, lambda t: t.strftime("%Y-%m"), tz)]


def naponta(naplo: list[Futas], tz) -> list[dict]:
    """0.9.0: napi összesítés (helyi nap), ugyanazokkal a mezőkkel."""
    return [{"nap": x.pop("k")} | x for x in _osszeg(naplo, lambda t: t.strftime("%Y-%m-%d"), tz)]


def napi_atlag(arak: list, nap_helyi: str, tz) -> float | None:
    """0.9.0: egy helyi nap (ÉÉÉÉ-HH-NN) negyedórás árainak átlaga (Ft/kWh), ha legalább a nap fele ismert."""
    lista = [p.ar for p in arak if p.ar is not None and p.tol.astimezone(tz).strftime("%Y-%m-%d") == nap_helyi]
    return round(sum(lista) / len(lista), 3) if len(lista) >= 48 else None


# --- 1.4.0: hosszú távú elemzés ---

def _ures_agg() -> dict:
    return {"db": 0, "kwh": 0.0, "ft": 0.0, "ft_kwh": 0.0, "atlag_kwh": 0.0, "atlag_ft": 0.0, "meg": 0.0,
            "utemezo_kwh": 0.0, "kezi_kwh": 0.0, "terv": 0.0, "teny": 0.0}


def honap_agg(futasok: list[Futas], tz) -> dict[str, dict]:
    """Hónaponként (helyi ÉÉÉÉ-HH) összegzett adatok – a régi futások ebben a formában maradnak meg (archívum), ha a
    napló legrégebbi futásai kiesnek."""
    h: dict[str, dict] = {}
    for f in futasok:
        x = h.setdefault(f.tol.astimezone(tz).strftime("%Y-%m"), _ures_agg())
        x["db"] += 1
        x["kwh"] += f.kwh
        if f.ft is not None:
            x["ft"] += f.ft
            x["ft_kwh"] += f.kwh
            if f.atlag_ar is not None:
                x["atlag_kwh"] += f.kwh
                x["atlag_ft"] += f.kwh * f.atlag_ar
                x["meg"] += f.kwh * f.atlag_ar - f.ft
        if f.inditotta == "utemezo":
            x["utemezo_kwh"] += f.kwh
        elif f.inditotta == "kezi":
            x["kezi_kwh"] += f.kwh
        if f.terv_ft is not None and f.ft is not None:
            x["terv"] += f.terv_ft
            x["teny"] += f.ft
    return h


def agg_osszead(a: dict, b: dict) -> dict:
    return {k: a.get(k, 0) + b.get(k, 0) for k in _ures_agg()}


def agg_kiir(x: dict) -> dict:
    """Egy összesítés olvasható formában: kWh, Ft, elért átlagár, a napi átlagár (súlyozva), megtakarítás (Ft és %),
    az ütemező indította energia aránya, a terv pontossága."""
    atlag = x["ft"] / x["ft_kwh"] if x["ft_kwh"] > 0.01 else None
    napi = x["atlag_ft"] / x["atlag_kwh"] if x["atlag_kwh"] > 0.01 else None
    ismert = x["utemezo_kwh"] + x["kezi_kwh"]
    # 1.4.1: a teljes költség csak akkor, ha szinte minden energiának ismert az ára (a visszatöltött régi futásoknak
    # nincs) – különben 457 kWh mellett 3 Ft-ot írna; az ismert részt külön mezők mutatják
    teljes = x["ft_kwh"] > 0.01 and x["ft_kwh"] >= 0.95 * x["kwh"]
    return {"db": x["db"], "kwh": round(x["kwh"], 2), "ft": round(x["ft"]) if teljes else None,
            "ismert_ar_kwh": round(x["ft_kwh"], 2), "ismert_ar_ft": round(x["ft"]) if x["ft_kwh"] > 0.01 else None,
            "atlag_ar": None if atlag is None else round(atlag, 1), "napi_atlag_ar": None if napi is None else round(napi, 1),
            "megtakaritas_ft": round(x["meg"]) if x["atlag_kwh"] else None,
            "megtakaritas_szazalek": round(x["meg"] / x["atlag_ft"] * 100, 1) if x["atlag_ft"] > 0.5 else None,
            "utemezo_szazalek": round(x["utemezo_kwh"] / ismert * 100) if ismert > 0.01 else None,
            "terv_ft": round(x["terv"]) if x["terv"] else None, "teny_ft": round(x["teny"]) if x["terv"] else None}


def gazdasagossag(honapok: dict[str, dict], ma: str) -> dict:
    """Az archívum és a napló hónapjaiból: idei, tavalyi és összes, valamint az utolsó 12 hónap. ma: ÉÉÉÉ-HH."""
    ev = ma[:4]
    ossz, idei, tavaly = _ures_agg(), _ures_agg(), _ures_agg()
    for k, x in honapok.items():
        ossz = agg_osszead(ossz, x)
        if k[:4] == ev:
            idei = agg_osszead(idei, x)
        elif k[:4] == str(int(ev) - 1):
            tavaly = agg_osszead(tavaly, x)
    return {"idei": agg_kiir(idei), "tavalyi": agg_kiir(tavaly), "osszes": agg_kiir(ossz),
            "honapok": [{"honap": k} | agg_kiir(honapok[k]) for k in sorted(honapok)[-12:]],
            "kezdete": min(honapok) if honapok else None}
