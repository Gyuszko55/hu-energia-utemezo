"""1.5.0: napelemes szimuláció – motor/napelem.py."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from motor import napelem as N

TZ = ZoneInfo("Europe/Budapest")
LAT, LON = 47.3, 19.3
VEGE = datetime(2026, 12, 1, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def ev():
    """Egy év, óránként 0,4 kWh alap + esti csúcs (napelemre rossz, tárolóra jó profil)."""
    pontok = []
    t = VEGE - timedelta(days=365)
    while t < VEGE:
        h = t.astimezone(TZ).hour
        pontok.append((t, 0.3 + (0.9 if 17 <= h <= 21 else 0.0)))
        t += timedelta(hours=1)
    return N.fogyasztasi_ev(pontok, VEGE, TZ)


@pytest.fixture(scope="module")
def pv_del(ev):
    return N.termeles_kwp(ev[0], LAT, LON, TZ, N.iranyok(N.Rendszer(kwp=1)))


def test_nap_pozicio_deli_delben():
    # nyári napforduló, helyi dél körül (11:00 UTC ≈ 12:57 helyi napidő Budapesten): magas nap, dél felé
    cosz, az = N.nap_pozicio(datetime(2026, 6, 21, 10, 45, tzinfo=timezone.utc), LAT, LON)
    assert cosz > 0.9 and 160 < az < 200
    cosz_ejjel, _ = N.nap_pozicio(datetime(2026, 6, 21, 23, 0, tzinfo=timezone.utc), LAT, LON)
    assert cosz_ejjel < 0


def test_havi_hangolas_a_tablazatra(ev, pv_del):
    # 1 kWp déli 35°: a teljes év összege a táblázaté (a dőlés itt 35, mert a Rendszer alapértéke az)
    assert sum(pv_del) == pytest.approx(sum(N.HAVI_KWH_KWP), rel=0.01)
    junius = sum(p for t, p in zip(ev[0], pv_del) if t.astimezone(TZ).month == 6)
    assert junius == pytest.approx(N.HAVI_KWH_KWP[5], rel=0.01)
    assert all(p == 0 for t, p in zip(ev[0], pv_del) if t.astimezone(TZ).hour in (0, 1, 2, 23))


def test_tajolas_kevesebb_es_eltolja_a_csucsot(ev, pv_del):
    kelet = N.termeles_kwp(ev[0], LAT, LON, TZ, N.iranyok(N.Rendszer(kwp=1, irany=-90)))
    kn = N.termeles_kwp(ev[0], LAT, LON, TZ, N.iranyok(N.Rendszer(kwp=1, kelet_nyugat=True)))
    eszak = N.termeles_kwp(ev[0], LAT, LON, TZ, N.iranyok(N.Rendszer(kwp=1, irany=180)))
    assert sum(eszak) < sum(kelet) < sum(pv_del)
    assert sum(kn) == pytest.approx(sum(kelet), rel=0.05)
    reggel = lambda xs: sum(p for t, p in zip(ev[0], xs) if t.astimezone(TZ).hour < 11)  # noqa: E731
    assert reggel(kelet) / sum(kelet) > reggel(pv_del) / sum(pv_del)


def test_energiamerleg_es_tarolo(ev, pv_del):
    idok, fogy, _ = ev
    for akku in (0, 5, 10):
        e = N.szimulal(idok, fogy, pv_del, N.Rendszer(kwp=4, akku_kwh=akku), TZ)
        assert e.vetel + e.sajat == pytest.approx(e.fogyasztas, rel=1e-9)
        assert e.termeles >= e.kozvetlen + e.export - 1e-6
    e0 = N.szimulal(idok, fogy, pv_del, N.Rendszer(kwp=4), TZ)
    e10 = N.szimulal(idok, fogy, pv_del, N.Rendszer(kwp=4, akku_kwh=10), TZ)
    assert e10.sajat > e0.sajat and e10.export < e0.export and e0.akkubol == 0


def test_visszataplalas_tiltva(ev, pv_del):
    idok, fogy, _ = ev
    e = N.szimulal(idok, fogy, pv_del, N.Rendszer(kwp=4, export_kw=0), TZ)
    assert e.export == 0 and e.elvesz > 0
    assert e.termeles == pytest.approx(e.kozvetlen, rel=1e-9)


def test_koltseg_keret_es_piaci_ar():
    arak = N.Arak(rezsi=36, piaci=70, napi_keret=10, atveteli=5)
    h = [{"vetel": 400.0, "export": 100.0, "napok": 30}]
    assert N.koltseg(h, arak) == pytest.approx(300 * 36 + 100 * 70 - 100 * 5)
    assert N.koltseg(h, arak, export=False) == pytest.approx(300 * 36 + 100 * 70)


def test_megterules():
    m = N.megterules(100_000, 1_000_000, degradacio=0.0)
    assert m["ev"] == pytest.approx(10.0) and m["egyenleg_20"] == 1_000_000
    assert N.megterules(10_000, 1_000_000)["ev"] is None


def test_fogyasztasi_ev_potlas():
    pontok = [(VEGE - timedelta(hours=h), 1.0) for h in range(1, 24 * 30)]
    idok, fogy, lef = N.fogyasztasi_ev(pontok, VEGE, TZ, napok=60)
    assert len(idok) == 60 * 24 and lef == pytest.approx((24 * 30 - 1) / (60 * 24))
    assert all(v == pytest.approx(1.0) for v in fogy)


def test_teljes_valtozatok(ev, pv_del):
    idok, fogy, _ = ev
    ki = N.teljes(idok, fogy, LAT, LON, TZ, N.Rendszer(kwp=4, doles=35), N.Arak(), pv=pv_del)
    assert [v["akku_kwh"] for v in ki["akku_valtozatok"]] == [0, 5, 10, 15]
    assert 4.0 in [v["kwp"] for v in ki["kwp_valtozatok"]]
    assert ki["eredmeny"]["megtakaritas_ft"] > 0
    assert ki["alap_koltseg_ft"] > ki["eredmeny"]["koltseg_ft"]
    onell = [v["onellatas"] for v in ki["akku_valtozatok"]]
    assert onell == sorted(onell)
    megt = [v["megtakaritas_ft"] for v in ki["kwp_valtozatok"]]
    assert megt == sorted(megt)


def test_koordinator_szolgaltatas_gyorsitotarral():
    pytest.importorskip("homeassistant")
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import patch

    from homeassistant.components import recorder as R
    from homeassistant.components.recorder import statistics
    from test_koordinator_045 import K, St, koord

    most = datetime(2026, 12, 1, tzinfo=timezone.utc)
    h0 = most - timedelta(days=366)
    stat = [{"start": (h0 + timedelta(hours=i)).timestamp(), "mean": 450.0} for i in range(366 * 24)]
    hivas = []

    def leker(*a, **kw):
        hivas.append(1)
        return {"sensor.haz": stat}

    class Inst:
        async def async_add_executor_job(self, fn, *args):
            return fn(*args)

    async def exe(fn, *args):
        return fn(*args)

    k = koord({"haz_teljesitmeny": "sensor.haz"}, {}, {"sensor.haz": St(450, unit_of_measurement="W", friendly_name="Ház")})
    k.hass.config = SimpleNamespace(latitude=LAT, longitude=LON)
    k.hass.async_add_executor_job = exe
    with patch.object(R, "get_instance", lambda h: Inst()), patch.object(statistics, "statistics_during_period", leker), \
         patch.object(K.dt_util, "utcnow", return_value=most), patch.object(K.dt_util, "get_default_time_zone", return_value=TZ):
        a = asyncio.run(k.napelem_szimulacio({"kwp": 3, "irany": 0, "doles": 35}))
        b = asyncio.run(k.napelem_szimulacio({"kwp": 5, "irany": 0, "doles": 35, "akku_kwh": 5, "export_kw": 0}))
    assert len(hivas) == 1 and len(k._szim_fogy["pv"]) == 1  # a fogyasztás és a tájolás gyorsítótárból
    assert a["eredmeny"]["fogyasztas_kwh"] == pytest.approx(0.45 * 365 * 24, rel=0.001)
    assert a["alap"]["lefedettseg"] == 1.0 and a["alap"]["nev"] == "Ház"
    assert b["rendszer"]["export_kw"] == 0 and b["eredmeny"]["export_kwh"] == 0
    assert b["eredmeny"]["termeles_kwh"] < 5 * sum(N.HAVI_KWH_KWP)


def test_koordinator_hazmero_nelkul():
    pytest.importorskip("homeassistant")
    import asyncio

    from test_koordinator_045 import koord

    k = koord({}, {}, {})
    with pytest.raises(ValueError, match="nincs_hazmero"):
        asyncio.run(k.napelem_szimulacio({}))


def test_cserek_lista():
    c = N.cserek(4, 10, 250_000)
    assert c == [{"ev": 12, "mi": "inverter", "ft": 300_000}, {"ev": 12, "mi": "energiatároló", "ft": 1_750_000},
                 {"ev": 24, "mi": "inverter", "ft": 300_000}, {"ev": 24, "mi": "energiatároló", "ft": 1_750_000}]
    assert N.cserek(4, 0, 250_000) == [{"ev": 12, "mi": "inverter", "ft": 300_000}, {"ev": 24, "mi": "inverter", "ft": 300_000}]
    assert N.cserek(4, 10, 250_000, csere_ev=0) == []


def test_megterules_cserevel():
    # 100 e/év, 500 e beruházás: cserék nélkül 5 év; a 12. évi 300 e-s csere nem viszi mínuszba (12 év végén +600 e)
    m = N.megterules(100_000, 500_000, degradacio=0.0, csere=[{"ev": 12, "mi": "inverter", "ft": 300_000}])
    assert m["ev"] == pytest.approx(5.0) and m["egyenleg_20"] == 1_200_000 and m["csere_20"] == 300_000
    # nagy csere, ami visszaviszi a mínuszba: a megtérülés a csere utáni újbóli nullátlépés
    m = N.megterules(100_000, 500_000, degradacio=0.0, csere=[{"ev": 8, "mi": "energiatároló", "ft": 900_000}])
    assert m["ev"] == pytest.approx(14.0)  # 8. év vége: −600 e → 14. év végére 0
    assert N.megterules(100_000, 2_000_000, degradacio=0.0, csere=[{"ev": 12, "mi": "x", "ft": 900_000}])["ev"] is None


def test_teljes_cserevel_rosszabb(ev, pv_del):
    idok, fogy, _ = ev
    r = N.Rendszer(kwp=4, akku_kwh=10, doles=35)
    a = N.teljes(idok, fogy, LAT, LON, TZ, r, N.Arak(), pv=pv_del, csere_ev=0)["eredmeny"]["megterules"]
    b = N.teljes(idok, fogy, LAT, LON, TZ, r, N.Arak(), pv=pv_del)["eredmeny"]["megterules"]
    assert b["egyenleg_20"] == a["egyenleg_20"] - 300_000 - 1_750_000 and b["csere_20"] == 2_050_000
