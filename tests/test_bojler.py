from datetime import datetime, timedelta

from motor.terv import Ar, Eszkoz, bojler_cel, bojler_igeny_kwh, tervez
from motor.vegrehajt import Allapot

MOST = datetime(2026, 12, 17, 10, 0)


def test_igeny_80_liter_45_rol_55_re():
    # 10 °C × 80 l × 1,163 Wh ÷ 0,95 ≈ 0,979 kWh
    assert bojler_igeny_kwh(homerseklet=45, cel_c=55, liter=80, hiszterezis=5, fut=False) == 0.979


def test_hiszterezis_alatt_nem_kezd():
    assert bojler_igeny_kwh(homerseklet=51, cel_c=55, liter=80, hiszterezis=5, fut=False) == 0.0
    assert bojler_igeny_kwh(homerseklet=49.9, cel_c=55, liter=80, hiszterezis=5, fut=False) > 0


def test_ha_mar_futesben_a_celig_megy():
    assert bojler_igeny_kwh(homerseklet=53, cel_c=55, liter=80, hiszterezis=5, fut=True) > 0
    assert bojler_igeny_kwh(homerseklet=54.6, cel_c=55, liter=80, hiszterezis=5, fut=True) == 0.0


def test_cop_csokkenti_az_igenyt():
    v = bojler_igeny_kwh(homerseklet=40, cel_c=55, liter=200, hiszterezis=5, fut=False)
    hp = bojler_igeny_kwh(homerseklet=40, cel_c=55, liter=200, hiszterezis=5, fut=False, cop=3)
    assert abs(hp - v / 3) < 0.01


def test_legionella_hetente():
    assert bojler_cel(MOST, cel_c=55, legionella=True, legionella_c=65, utolso_legionella=None) == (65, True)
    assert bojler_cel(MOST, cel_c=55, legionella=True, legionella_c=65,
                      utolso_legionella=MOST - timedelta(days=3)) == (55, False)
    assert bojler_cel(MOST, cel_c=55, legionella=True, legionella_c=65,
                      utolso_legionella=MOST - timedelta(days=7)) == (65, True)
    assert bojler_cel(MOST, cel_c=55, legionella=False, legionella_c=65, utolso_legionella=None) == (55, False)


def test_legionella_megmarad_ujrainditas_utan():
    a = Allapot(legionella=MOST)
    assert Allapot.betolt(a.adat()).legionella == MOST
    assert Allapot.betolt({}).legionella is None


def test_bojler_a_legolcsobb_negyedorakban_futes():
    arak = [Ar(MOST + timedelta(minutes=15 * k), 60.0 if 4 <= k < 8 else 90.0) for k in range(32)]
    igeny = bojler_igeny_kwh(homerseklet=45, cel_c=55, liter=80, hiszterezis=5, fut=False)
    t = tervez(arak, MOST, [Eszkoz("b", "Bojler", "bojler", 2.0, igeny, hatarido=MOST + timedelta(hours=7))])[0]
    assert t.negyedek and all(MOST + timedelta(hours=1) <= q < MOST + timedelta(hours=2) for q in t.negyedek)
