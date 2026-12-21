"""0.4.6: apróságok – óraátállítás (UTC-s számolás), hibás időpont az árgörbében, régi mentés átalakítása, azonos
nevű eszközök, a kártya-erőforrás törlése eltávolításkor (Home Assistant kell hozzá; anélkül kihagyva)."""

import asyncio
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

pytest.importorskip("homeassistant")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from homeassistant.util import dt as dt_util  # noqa: E402

from custom_components.hu_energia_utemezo import config_flow as CF  # noqa: E402
from custom_components.hu_energia_utemezo import kartya as KA  # noqa: E402
from custom_components.hu_energia_utemezo import koordinator as K  # noqa: E402
from custom_components.hu_energia_utemezo.motor.terv import Terv, indoklas  # noqa: E402

BUDAPEST = dt_util.get_time_zone("Europe/Budapest")


@pytest.fixture(autouse=True)
def budapest():
    regi = dt_util.get_default_time_zone()
    dt_util.set_default_time_zone(BUDAPEST)
    yield
    dt_util.set_default_time_zone(regi)


def St(state, **attr):
    return SimpleNamespace(state=str(state), attributes=attr)


def koord(eszkozok, allapotok, fo=None):
    k = object.__new__(K.UtemezoKoordinator)
    k.hass = SimpleNamespace(states=SimpleNamespace(get=lambda e: allapotok.get(e)), services=None)
    subs = {sid: SimpleNamespace(subentry_type="eszkoz", data=d, title=d.pop("_nev", sid)) for sid, d in eszkozok.items()}
    k.config_entry = SimpleNamespace(subentries=subs, data={"argorbe": "sensor.ar"} | (fo or {}), options={})
    k.allapot, k.azonnal, k.vezerles = {}, {}, {sid: False for sid in eszkozok}
    k._kw_most, k._figyelmeztetve, k._sikertelen, k._utolso, k._elavult = {}, set(), set(), None, set()
    k._hibak = {}
    k.naplo, k._visszatoltve = {}, {}
    k._tar = SimpleNamespace(async_delay_save=lambda *_: None)
    return k


def frissit(k, most):
    with patch.object(K.dt_util, "utcnow", return_value=most):
        k.data = asyncio.run(k._async_update_data())
    return k.data


# --- óraátállítás (2026. október 25., 03:00 CEST → 02:00 CET)

ESTE = datetime(2026, 10, 24, 22, 0, tzinfo=UTC)  # helyi idő szerint október 25., 00:00 (nyári idő)


def arak_utc(tol, n):
    return St("x", pontok=[{"t": (tol + timedelta(minutes=15 * i)).isoformat(), "ar": 50.0} for i in range(n)])


def test_oraatallitas_minden_negyedora_megmarad():
    k = koord({}, {"sensor.ar": arak_utc(ESTE, 40)})
    pontok, _ = k.arak()
    assert len({p.tol for p in pontok}) == 40  # a kétszer előforduló helyi 02:00–03:00 sem írja felül egymást


def test_oraatallitas_hatarido_valodi_ideje():
    es = {"tipus": "fogyaszto", "teljesitmeny_kw": 1.0, "igeny_kwh": 20.0, "hatarido": "07:00:00", "darabolhato": True}
    d = frissit(koord({"a": es}, {"sensor.ar": arak_utc(ESTE, 60)}), ESTE)
    i = d["eszkozok"]["a"]
    assert i["hatarido"] == datetime(2026, 10, 25, 6, 0, tzinfo=UTC)  # helyi 07:00 téli idő = 06:00 UTC
    assert len(i["terv"].negyedek) == 32  # 8 valódi óra (a helyi órán csak 7 látszik)


def test_valasz_helyi_idoben():
    es = {"tipus": "fogyaszto", "teljesitmeny_kw": 1.0, "igeny_kwh": 0.5, "hatarido": "07:00:00", "darabolhato": True}
    k = koord({"a": es}, {"sensor.ar": arak_utc(ESTE, 60)})
    frissit(k, ESTE)
    v = k.valasz()["eszkozok"]["a"]
    assert v["hatarido"] == "2026-10-25T07:00:00+01:00" and v["negyedek"][0] == "10-25 00:00"


def test_indoklas_helyi_idot_ir():
    t = Terv("a", [datetime(2026, 12, 17, 21, 0, tzinfo=UTC)], ok="ar_nelkul")
    assert "vár 22:00-ig" in indoklas(t, "Autó", datetime(2026, 12, 18, 6, 0, tzinfo=UTC), BUDAPEST)  # 21:00 UTC = 22:00
    assert "07:00" in indoklas(Terv("a", ok="hatarido"), "Autó", datetime(2026, 12, 18, 6, 0, tzinfo=UTC), BUDAPEST)


# --- hibás időpont az árgörbében


def test_hibas_idopont_kimarad():
    pontok = [{"t": "nem idő", "ar": 1.0}, {"t": None, "ar": 2.0}, {"ar": 3.0}, {"t": "2026-12-17T12:00:00", "ar": 4.0},
              {"t": "2026-12-17T12:15:00+01:00", "ar": "x"}]
    ki, _ = koord({}, {"sensor.ar": St("x", pontok=pontok)}).arak()
    assert [(p.tol, p.ar) for p in ki] == [(datetime(2026, 12, 17, 11, 0, tzinfo=UTC), 4.0)]  # időzóna nélkül: helyi


# --- régi (0.4.6 előtti) mentés: helyi, időzóna nélküli idők


def test_regi_mentes_utc_re_alakul():
    k = koord({}, {})
    mentes = {"allapot": {"a": {"sajat": True, "ciklus": "2026-12-18T07:00:00", "fut_ig": "2026-12-17T23:30:00",
                                "valtas": "2026-12-17T22:58:00", "valtas_be": True}}}

    async def betolt():
        return mentes

    k._tar = SimpleNamespace(async_load=betolt)
    asyncio.run(k.betolt())
    a = k.allapot["a"]
    assert a.ciklus == datetime(2026, 12, 18, 6, 0, tzinfo=UTC) and a.fut_ig == datetime(2026, 12, 17, 22, 30, tzinfo=UTC)
    assert a.valtas == datetime(2026, 12, 17, 21, 58, tzinfo=UTC) and a.legionella is None


# --- azonos nevű eszközök


def test_azonos_nevek_a_valaszban():
    es = {"tipus": "fogyaszto", "teljesitmeny_kw": 1.0, "igeny_kwh": 0.5, "hatarido": "07:00:00", "darabolhato": True}
    k = koord({"a": es | {"_nev": "Mosógép"}, "b": dict(es) | {"_nev": "Mosógép"}}, {"sensor.ar": arak_utc(ESTE, 60)})
    frissit(k, ESTE)
    v = k.valasz()
    assert set(v["eszkozok"]) == {"Mosógép", "Mosógép (2)"} and set(v["vezerles"]) == {"Mosógép", "Mosógép (2)"}


def _flow(source, sajat=None):
    f = object.__new__(CF.EszkozFlow)
    f.context = {"source": source}
    subs = {"x": SimpleNamespace(subentry_type="eszkoz", title="Mosógép ", subentry_id="x"),
            "y": SimpleNamespace(subentry_type="eszkoz", title="Bojler", subentry_id="y")}
    f._get_entry = lambda: SimpleNamespace(subentries=subs)
    f._get_reconfigure_subentry = lambda: subs[sajat]
    return f


def test_nevellenorzes():
    assert _flow("user")._nev_hiba("mosógép") == {"nev": "nev_foglalt"}  # kis-nagybetű és szóköz nem számít
    assert _flow("user")._nev_hiba("Mosogatógép") == {}
    assert _flow("user")._nev_hiba("") == {"nev": "nev_ures"}
    assert _flow("reconfigure", "x")._nev_hiba("Mosógép") == {}  # a saját neve maradhat
    assert _flow("reconfigure", "x")._nev_hiba("Bojler") == {"nev": "nev_foglalt"}


# --- a kártya erőforrása eltávolításkor


def test_kartya_eroforras_torlese():
    from homeassistant.components.lovelace.const import LOVELACE_DATA

    elemek = [{"id": "1", "url": "/hu_energia_utemezo/haz-es-rezsi-kartya.js?v=123"}, {"id": "2", "url": "/local/mas.js"}]

    async def info():
        return None

    async def torol(i):
        elemek[:] = [e for e in elemek if e["id"] != i]

    res = SimpleNamespace(async_get_info=info, async_items=lambda: list(elemek), async_delete_item=torol)
    hass = SimpleNamespace(data={LOVELACE_DATA: SimpleNamespace(resource_mode="storage", resources=res)})
    asyncio.run(KA.kartya_eltavolit(hass))
    assert [e["id"] for e in elemek] == ["2"]


# --- összevonás előtti javítások: vegyes határidő, helyi idő a szenzor-jellemzőkben, újrafelvétel, állapotfájl


def test_hatarido_nelkuli_eszkoz_mellett_sem_all_le():
    from custom_components.hu_energia_utemezo.motor.terv import NEGYED, Ar, Eszkoz, tervez

    t0 = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
    ki = tervez([Ar(t0 + NEGYED * k, 50.0) for k in range(8)], t0,
                [Eszkoz("b", "B", "fogyaszto", 1.0, 0.5), Eszkoz("a", "A", "fogyaszto", 1.0, 0.5, hatarido=t0 + NEGYED * 8)])
    assert [t.azon for t in ki] == ["a", "b"]  # a határidős előbb, a határidő nélküli hátra


def test_szenzor_jellemzok_helyi_idoben():
    from custom_components.hu_energia_utemezo import sensor as S

    terv = Terv("a", [datetime(2026, 12, 17, 11, 0, tzinfo=UTC), datetime(2026, 12, 17, 11, 15, tzinfo=UTC)],
                ok="legolcsobb", koltseg_ft=10.0)
    i = {"terv": terv, "igeny_kwh": 0.5, "soc": None, "hatarido": datetime(2026, 12, 18, 6, 0, tzinfo=UTC)}
    koord_ = SimpleNamespace(data={"eszkozok": {"a": i}})
    k = object.__new__(S.TervezettKoltseg)
    k.coordinator, k.sid = koord_, "a"
    assert k.extra_state_attributes["negyedek"] == ["12:00", "12:15"]  # télen UTC+1
    n = object.__new__(S.KovetkezoIndulas)
    n.coordinator, n.sid = koord_, "a"
    a = n.extra_state_attributes
    assert a["vege"] == "2026-12-17T12:30:00+01:00" and a["hatarido"] == "2026-12-18T07:00:00+01:00"


def test_ujrafelvetelkor_az_eroforras_visszajon():
    hass = SimpleNamespace(data={"hu_energia_utemezo": {"kartya_url": "/hu_energia_utemezo/haz-es-rezsi-kartya.js?v=1"}},
                           is_running=True)
    hivas = []

    async def ero(h, url):
        hivas.append(url)

    with patch.object(KA, "_lovelace_eroforras", ero):
        asyncio.run(KA.kartya_ujra(hass))
        asyncio.run(KA.kartya_ujra(SimpleNamespace(data={}, is_running=True)))  # még nincs regisztrálva: nem nyúl
    assert hivas == ["/hu_energia_utemezo/haz-es-rezsi-kartya.js?v=1"]


def test_eltavolitaskor_az_allapotfajl_is_torlodik():
    import custom_components.hu_energia_utemezo as I

    torolt, kartya = [], []

    class Tar:
        def __init__(self, hass, ver, kulcs):
            self.kulcs = kulcs

        async def async_remove(self):
            torolt.append(self.kulcs)

    async def elt(h):
        kartya.append(True)

    masik = SimpleNamespace(entry_id="masik")
    hass = SimpleNamespace(config_entries=SimpleNamespace(async_entries=lambda d: [masik]))
    with patch.object(I, "Store", Tar), patch.object(I, "kartya_eltavolit", elt):
        asyncio.run(I.async_remove_entry(hass, SimpleNamespace(entry_id="egy")))
    assert torolt == ["hu_energia_utemezo.egy"] and kartya == []  # van még ütemező: a kártya marad
