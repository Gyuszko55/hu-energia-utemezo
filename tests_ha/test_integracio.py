"""1.0.0: a teljes integráció egy valódi Home Assistantban: beállítás, entitások, szolgáltatás, beállítások módosítása,
migráció, diagnosztika, eltávolítás."""

from datetime import timedelta

import pytest
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hu_energia_utemezo.const import DOMAIN
from custom_components.hu_energia_utemezo.diagnostics import async_get_config_entry_diagnostics

ESZKOZ = {"tipus": "fogyaszto", "teljesitmeny_kw": 2.0, "igeny_kwh": 1.0, "hatarido": "07:00:00", "darabolhato": False,
          "kapcsolo": "input_boolean.mosogep"}


def _eszkoz() -> dict:
    """A határidő a futás idejétől 12 órára (a fix 07:00 közvetlenül előtte – pl. 06:55-kor – nem fért bele: üres terv)."""
    return {**ESZKOZ, "hatarido": (dt_util.now() + timedelta(hours=12)).strftime("%H:00:00")}


def _arak(hass: HomeAssistant) -> None:
    t0 = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    pontok = [{"t": (t0 + timedelta(minutes=15 * i)).isoformat(), "ar": 30.0 + (i % 8) * 5} for i in range(96)]
    hass.states.async_set("sensor.villany_argorbe", "35", {"pontok": pontok, "forras": "mvm"})
    hass.states.async_set("sensor.haz", "800", {"unit_of_measurement": "W", "device_class": "power"})
    hass.states.async_set("input_boolean.mosogep", "off")


def _entry(minor: int = 2, **opt) -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, title="Energia-ütemező", version=1, minor_version=minor,
                           data={"argorbe": "sensor.villany_argorbe", "haz_teljesitmeny": "sensor.haz", "fazis": "1",
                                 "amper": 32, "alap_kw": 0.5},
                           options=opt, subentries_data=[ConfigSubentryData(
                               data=_eszkoz(), subentry_type="eszkoz", title="Mosógép", unique_id=None)])


async def _beallit(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    _arak(hass)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_beallitas_es_entitasok(hass: HomeAssistant) -> None:
    entry = _entry()
    await _beallit(hass, entry)
    reg = er.async_get(hass)
    sajat = {e.translation_key: e.entity_id for e in er.async_entries_for_config_entry(reg, entry.entry_id)}
    for k in ("kovetkezo_indulas", "tervezett_koltseg", "miert", "havi_koltseg", "most_menne", "azonnal", "vezerles",
              "allapot", "havi_megtakaritas", "szabad_teljesitmeny", "energiamerleg", "eves_megtakaritas"):
        assert k in sajat, k
    assert hass.states.get(sajat["allapot"]).state == "rendben"
    assert hass.states.get(sajat["vezerles"]).state == "off"  # árnyéküzem
    assert hass.states.get(sajat["szabad_teljesitmeny"]).state == "6.56"  # 7,36 − 0,8 kW
    assert "Mosógép" in hass.states.get(sajat["miert"]).state
    assert hass.states.get("input_boolean.mosogep").state == "off"  # árnyéküzemben nem kapcsol


async def test_terv_szolgaltatas(hass: HomeAssistant) -> None:
    await _beallit(hass, _entry())
    v = await hass.services.async_call(DOMAIN, "terv", {}, blocking=True, return_response=True)
    u = v["utemezok"]["Energia-ütemező"]
    assert u["korlat_kw"] == 7.36 and u["allapot"]["allapot"] == "rendben"
    m = u["eszkozok"]["Mosógép"]
    assert m["negyedek"] and m["koltseg_ft"] > 0 and "naponta" in m and "havonta" in m


async def test_vezerles_kapcsol(hass: HomeAssistant) -> None:
    entry = _entry()
    await _beallit(hass, entry)
    reg = er.async_get(hass)
    vez = next(e.entity_id for e in er.async_entries_for_config_entry(reg, entry.entry_id) if e.translation_key == "vezerles")
    azn = next(e.entity_id for e in er.async_entries_for_config_entry(reg, entry.entry_id) if e.translation_key == "azonnal")
    calls = []
    hass.services.async_register("input_boolean", "turn_on", lambda c: calls.append(c.data))
    await hass.services.async_call("switch", "turn_on", {"entity_id": vez}, blocking=True)
    await hass.services.async_call("switch", "turn_on", {"entity_id": azn}, blocking=True)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert calls and calls[0]["entity_id"] == "input_boolean.mosogep"


async def test_beallitasok_modositasa(hass: HomeAssistant) -> None:
    entry = _entry()
    await _beallit(hass, entry)
    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert r["type"] is FlowResultType.FORM
    r = await hass.config_entries.options.async_configure(r["flow_id"], {
        "argorbe": "sensor.villany_argorbe", "haz_teljesitmeny": "sensor.haz", "fazis": "1", "amper": 16, "alap_kw": 0.5,
        "tartalek_szazalek": 10, "elavult_perc": 10, "optimalizalas": True, "alap_profil": True, "pv_szorzo": 80})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.runtime_data.korlat_kw() == pytest.approx(3.31)


async def test_uj_utemezo_urlap(hass: HomeAssistant) -> None:
    _arak(hass)
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert r["type"] is FlowResultType.FORM
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {
        "nev": "Próba", "argorbe": "sensor.villany_argorbe", "fazis": "1", "amper": 0, "alap_kw": 0.5,
        "tartalek_szazalek": 0, "elavult_perc": 10, "optimalizalas": True, "alap_profil": True, "pv_szorzo": 80})
    assert r["type"] is FlowResultType.CREATE_ENTRY and r["title"] == "Próba"
    await hass.async_block_till_done()


async def test_eszkoz_urlap(hass: HomeAssistant) -> None:
    entry = _entry()
    await _beallit(hass, entry)
    r = await hass.config_entries.subentries.async_init((entry.entry_id, "eszkoz"), context={"source": "user"})
    r = await hass.config_entries.subentries.async_configure(r["flow_id"], {"nev": "Bojler", "tipus": "bojler"})
    assert r["type"] is FlowResultType.FORM and r["step_id"] == "reszletek"
    r = await hass.config_entries.subentries.async_configure(r["flow_id"], {
        "teljesitmeny_kw": 2.0, "igeny_kwh": 2.0, "hatarido": "17:00:00", "darabolhato": True, "fontossag": 2,
        "liter": 80, "cel_c": 55, "hiszterezis": 5, "legionella": True, "legionella_c": 65, "cop": 1.0})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert any(s.title == "Bojler" and s.data["fontossag"] == 2 for s in entry.subentries.values())


async def test_migracio(hass: HomeAssistant) -> None:
    entry = _entry(minor=1)
    await _beallit(hass, entry)
    assert entry.minor_version == 2
    assert entry.options["elavult_perc"] == 10 and entry.options["optimalizalas"] is True
    assert next(iter(entry.subentries.values())).data["fontossag"] == 3


async def test_visszalepes_nem_tolt_be(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, version=2, data={"argorbe": "sensor.villany_argorbe"})
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)


async def test_diagnosztika_es_eltavolitas(hass: HomeAssistant) -> None:
    entry = _entry()
    await _beallit(hass, entry)
    d = await async_get_config_entry_diagnostics(hass, entry)
    assert d["verzio"] and d["allapot"]["allapot"] == "rendben" and "Mosógép" in d["eszkozok"]
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_remove(entry.entry_id)


async def test_egzakt_osszevetes(hass: HomeAssistant) -> None:
    """1.3.0: bekapcsolt kísérleti összevetésnél a háttérben lefut az egzakt tervező, és az Állapot jellemzőjébe kerül."""
    pytest.importorskip("scipy")
    entry = _entry(egzakt_osszevetes=True)
    await _beallit(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    reg = er.async_get(hass)
    allapot = next(e.entity_id for e in er.async_entries_for_config_entry(reg, entry.entry_id) if e.translation_key == "allapot")
    egz = hass.states.get(allapot).attributes["egzakt"]
    assert egz["allapot"] == "optimalis" and egz["egzakt_ft"] <= egz["heurisztika_ft"] + 0.05


async def test_napelem_szimulacio_szolgaltatas(hass: HomeAssistant) -> None:
    """1.5.0: a szolgáltatás regisztrálva van; recorder-statisztika nélkül érthető hibát ad (kevés adat)."""
    from unittest.mock import patch

    from homeassistant.components import recorder as R
    from homeassistant.components.recorder import statistics
    from homeassistant.exceptions import ServiceValidationError

    await _beallit(hass, _entry())
    assert hass.services.has_service(DOMAIN, "napelem_szimulacio")

    class Inst:
        async def async_add_executor_job(self, fn, *args):
            return fn(*args)

    with patch.object(R, "get_instance", lambda h: Inst()), patch.object(statistics, "statistics_during_period", lambda *a, **k: {}), \
         pytest.raises(ServiceValidationError) as hiba:
        await hass.services.async_call(DOMAIN, "napelem_szimulacio", {"kwp": 4}, blocking=True, return_response=True)
    assert hiba.value.translation_key == "keves_adat"

    t0 = dt_util.utcnow().replace(minute=0, second=0, microsecond=0) - timedelta(days=60)
    stat = {"sensor.haz": [{"start": (t0 + timedelta(hours=i)).timestamp(), "mean": 500.0} for i in range(60 * 24)]}
    with patch.object(R, "get_instance", lambda h: Inst()), patch.object(statistics, "statistics_during_period", lambda *a, **k: stat):
        v = await hass.services.async_call(DOMAIN, "napelem_szimulacio", {"kwp": 3, "akku_kwh": 5, "kelet_nyugat": True},
                                           blocking=True, return_response=True)
    assert v["rendszer"]["kelet_nyugat"] is True and v["eredmeny"]["termeles_kwh"] > 0
    assert v["alap"]["lefedettseg"] < 0.2 and len(v["akku_valtozatok"]) == 4
