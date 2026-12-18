"""0.4.2: ár nélkül a határidő előtti utolsó negyedórák; a futó gép foglalása házmérő nélkül a mostani negyedórában is."""

from datetime import datetime, timedelta

from motor.terv import NEGYED, Ar, Eszkoz, Terv, futo_foglalas, indoklas, tervez

MOST = datetime(2026, 12, 18, 18, 3)
T0 = datetime(2026, 12, 18, 18, 0)
H = datetime(2026, 12, 19, 7, 0)


def test_ar_nelkul_nem_indul_azonnal():
    # rövid árkiesés este, határidő reggel: se az autó, se a (nem megszakítható) mosogatógép nem indul most
    e = [Eszkoz("m", "Mosogató", "fogyaszto", 2.0, 1.5, hatarido=H, darabolhato=False),
         Eszkoz("a", "Autó", "auto", 7.4, 20.0, hatarido=H, min_kw=1.4)]
    t = {x.azon: x for x in tervez([], MOST, e)}
    assert all(x.ok == "ar_nelkul" and not x.most and x.vege == H and x.hiany_kwh == 0 for x in t.values())
    assert len(t["m"].negyedek) == 3 and t["m"].negyedek == [H - NEGYED * k for k in (3, 2, 1)]  # egyben, a végén


def test_ar_nelkul_ha_mar_csak_most_fer_bele_most_megy():
    e = Eszkoz("a", "Autó", "auto", 7.4, 7.4, hatarido=T0 + timedelta(hours=1))
    t = tervez([], MOST, [e])[0]
    assert t.most and len(t.negyedek) == 4 and t.ok == "ar_nelkul"
    assert "most kell mennie" in indoklas(t, "Autó", e.hatarido)


def test_ar_nelkul_indoklas_var():
    t = tervez([], MOST, [Eszkoz("a", "Autó", "auto", 7.4, 7.4, hatarido=H)])[0]
    assert "vár 06:00-ig" in indoklas(t, "Autó", H)


def test_ar_nelkul_azonnal_most_indul():
    t = tervez([], MOST, [Eszkoz("a", "Autó", "auto", 7.4, 7.4, hatarido=H, azonnal=True)])[0]
    assert t.most and t.negyedek[0] == T0


def test_ar_nelkul_korlat_mellett_is_meglesz():
    # 3,68 kW korlát, 0,3 kW alapterhelés: 3,38 kW-tal megy, a határidő előtti utolsó negyedórákban
    t = tervez([], MOST, [Eszkoz("a", "Autó", "auto", 7.4, 6.76, hatarido=H, min_kw=1.4)], korlat_kw=3.68, alap_kw=0.3)[0]
    assert t.hiany_kwh == 0 and len(t.negyedek) == 8 and t.vege == H and set(t.kw_negyed) == {3.38}


def test_futo_foglalas_hazmerovel_a_kovetkezo_negyedtol():
    f = futo_foglalas(T0, datetime(2026, 12, 18, 18, 48), 2.0, False)
    assert f == {T0 + NEGYED: 2.0, T0 + NEGYED * 2: 2.0, T0 + NEGYED * 3: 2.0}


def test_futo_foglalas_hazmero_nelkul_a_mostanit_is():
    f = futo_foglalas(T0, datetime(2026, 12, 18, 18, 48), 2.0, True)
    assert set(f) == {T0 + NEGYED * k for k in range(4)}
    arak = [Ar(T0 + NEGYED * k, 50.0 + k) for k in range(40)]
    e = Eszkoz("a", "Autó", "auto", 3.6, 5.0, azonnal=True, min_kw=1.4)
    t = tervez(arak, MOST, [e], korlat_kw=3.68, alap_kw=0.3, most_haz_kw=None, foglalas=f)[0]
    # a mosogatógép (2 kW) fut: mellette 1,38 kW maradna, ez a 6 A-es minimum alatt van → a töltő a futás végéig vár
    assert t.negyedek[0] == T0 + NEGYED * 4 and t.kw_negyed[0] == 3.38


def test_ures_terv_nem_most():
    assert not Terv("x").most
