"""Energia-ütemező – állandók."""

DOMAIN = "hu_energia_utemezo"
VERZIO = "1.5.1"
ESZKOZ = "eszkoz"  # alárendelt bejegyzés: egy ütemezett eszköz (autótöltő, házi akku, átidőzíthető fogyasztó)
PLATFORMS = ["sensor", "binary_sensor", "switch"]
FRISSITES_MP = 60

CONF_ARGORBE = "argorbe"  # a Rezsikövető Árgörbe szenzora (pontok attribútum)
CONF_TOBBLET = "tobblet"  # a Rezsikövető Napelem-többlet szenzora (kW; betap_ar attribútum)
CONF_HAZ = "haz_teljesitmeny"  # a ház pillanatnyi teljesítménye (W vagy kW)
CONF_FAZIS = "fazis"
CONF_AMPER = "amper"  # kismegszakító fázisonként; 0 = nincs korlát
CONF_ALAP_KW = "alap_kw"  # a ház várható alapterhelése a jövő negyedóráiban
CONF_VETEL = "vetel"  # 0.4.5: a hálózatból most vett teljesítmény (W vagy kW) – részleges napelem-fedezethez
CONF_HAZ_L = ("haz_l1", "haz_l2", "haz_l3")  # 0.4.5: fázisonkénti teljesítmény (3 fázisnál; mind a három kell)
CONF_ELAVULT = "elavult_perc"  # 0.5.4: ennél régebben jelentett fő mérőt elavultnak vesz; 0 = nem vizsgálja
ELAVULT_PERC = 10
CONF_HAZ_I = ("haz_i1", "haz_i2", "haz_i3")  # 0.6.0: fázisonkénti áram (A) – a kismegszakító áramot figyel; 1 fázisnál csak az első
CONF_TARTALEK = "tartalek_szazalek"  # 0.6.0: biztonsági tartalék a korlátból (%)
CONF_OPTIMALIZAL = "optimalizalas"  # 0.7.0: több sorrend kipróbálása (közös optimalizálás)
CONF_FONTOSSAG = "fontossag"  # 0.7.0: eszköz fontossága 1–5 (1 a legfontosabb)
CONF_PV_ELORE = "pv_elorejelzes"  # 0.8.0: napelem-termelés előrejelző szenzor (Solcast, Open-Meteo Solar Forecast…)
CONF_PV_SZORZO = "pv_szorzo"  # 0.8.0: az előrejelzés ennyi %-ával számol (óvatosság)
CONF_PROFIL = "alap_profil"  # 0.8.0: napszakos alapterhelés a házmérő előzményéből
CONF_KOPAS = "kopas_ft"  # 0.8.0, energiatároló: kopás Ft/kWh (merítésenként)
CONF_KORHATASFOK = "kor_hatasfok"  # 0.8.0, energiatároló: töltés + merítés hatásfoka (%)
PROFIL_NAP = 14
# 1.0.0: az 1.0 előtti bejegyzések kiírt alapértékei (a migráció ezeket teszi a beállításokba, ha hiányoznak)
ALAPERTEK_FO = {"elavult_perc": 10, "tartalek_szazalek": 0, "optimalizalas": True, "alap_profil": True, "pv_szorzo": 80}
ALAPERTEK_ESZKOZ = {"fontossag": 3}
ALAPERTEK_AKKU = {"kor_hatasfok": 90, "kopas_ft": 20}  # ennyi nap óránkénti statisztikájából
# 1.1.0: egységes energiamérleg (választható mérők)
CONF_PV_TELJ = "pv_teljesitmeny"  # a napelem pillanatnyi termelése (W vagy kW)
CONF_AKKU_TELJ = "akku_teljesitmeny"  # az energiatároló teljesítménye (W vagy kW)
CONF_AKKU_TOLT_POZ = "akku_tolt_pozitiv"  # az energiatároló-mérő töltéskor pozitív (különben merítéskor)
# 1.3.0: kísérleti egzakt (MILP) tervező – csak összevetésre, nem vezérel
CONF_EGZAKT = "egzakt_osszevetes"
EGZAKT_PERC = 15  # ennyi percenként fut (háttérszálon, legfeljebb EGZAKT_MP másodpercig)
EGZAKT_MP = 10
# 1.4.0: tanulás az előrejelzés és a tény összevetéséből – csak óvatos irányba korrigál
CONF_TANULAS = "tanulas"
TANULAS_NAP = 21  # ennyi nap óránkénti összevetéséből
TANULAS_MIN_NAP = 5  # egy órára legalább ennyi napnyi adat kell
PV_KORR = (0.3, 1.0)  # a napelem-előrejelzés szorzója: csak csökkenthet
PROFIL_KORR = (1.0, 1.5)  # az alapterhelés szorzója: csak növelhet (a korlát szempontjából óvatos)
TUSKE_ARANY = 1.2  # 0.6.0: egyperces túllépést eddig tűr (a kismegszakító hőkioldója ennél jóval lassabb)

CONF_TIPUS = "tipus"  # auto | akku | fogyaszto
CONF_KW = "teljesitmeny_kw"
CONF_KWH = "igeny_kwh"  # fix igény (pl. mosógép egy futása)
CONF_SOC = "soc_entitas"
CONF_KAPACITAS = "kapacitas_kwh"
CONF_CEL_SOC = "cel_soc"
CONF_MIN_SOC = "min_soc"
CONF_HATARIDO = "hatarido"  # napi időpont, HH:MM:SS
CONF_DARABOLHATO = "darabolhato"
CONF_KAPCSOLO = "kapcsolo"  # be/ki: switch, input_boolean, nyomógomb vagy (régi mód) töltőáram-number
CONF_ARAM = "aram_entitas"  # 0.4.1, autó: a töltőáram (number, A) – a be/ki ilyenkor a kapcsolóval megy
# 0.3: bojler (villanybojler vagy HMV-hőszivattyú)
CONF_HOMERO = "homero"  # a víz hőmérséklete (°C)
CONF_LITER = "liter"  # tartály térfogata
CONF_CEL_C = "cel_c"  # célhőmérséklet
CONF_HISZT = "hiszterezis"  # ennyivel a cél alatt kezd fűteni
CONF_LEGIO = "legionella"  # heti legionella-ciklus
CONF_LEGIO_C = "legionella_c"
CONF_COP = "cop"  # villanybojler: 1; HMV-hőszivattyú: 2,5–4
CONF_KOMFORT_C = "komfort_c"  # 0.4.5: ez alatt az ártól függetlenül fűt
CONF_MERES = "teljesitmeny_szenzor"  # 0.5.0: az eszköz mért teljesítménye (W vagy kW) – ebből látja, hogy megy
CONF_ESZK_FAZIS = "eszkoz_fazis"  # 0.4.5: 3f | l1 | l2 | l3 (csak 3 fázisú háznál)
ESZK_FAZIS = {"3f": 0, "l1": 1, "l2": 2, "l3": 3}
# 1.1.0: általános teljesítményszabályozás és az energiatároló külön töltési/merítési adatai
CONF_SZABALYOZO = "szabalyozo_entitas"  # number: teljesítmény (W, kW), áram (A) vagy % – az autónál a töltőáram mező
CONF_MIN_KW = "min_kw"  # a szabályozott teljesítmény alsó határa (autótöltő: 1,4 kW = 6 A)
CONF_KISUTO_KW = "max_kisuto_kw"  # energiatároló: legnagyobb merítési teljesítmény (a töltési a teljesítmény mező)
CONF_TOLT_HATASFOK = "tolt_hatasfok"  # energiatároló: töltés hatásfoka (%), a merítésé külön
CONF_KISUT_HATASFOK = "kisut_hatasfok"
# 1.3.0: rugalmasság (késleltetési büntetés) és indításonkénti költség
CONF_RUGALMASSAG = "rugalmassag"
RUGALMASSAG = {"nagy": 0.0, "kozepes": 1.0, "kicsi": 4.0}  # Ft/kWh óránként
CONF_INDITAS_FT = "inditas_ft"
CONF_KIMELO = "kimelo_toltes"  # 1.7.0, autó: rövid szünetnél kikapcsolás helyett 6 A-en tartja (alap: be)
AUTO_MIN_A = 6  # 1.7.0: autótöltő legkisebb árama (IEC 61851) – ennél kisebbet sosem állít be
KIMELO_MINIDO_PERC = 15  # 1.7.0: kímélő autótöltésnél a minimális be- és kikapcsolt idő (perc)
KIMELO_SZUNET_PERC = 60  # 1.7.0: ennél rövidebb tervezett szünetben nem kapcsol ki, csak 6 A-re vesz vissza
INDITAS_FT = {"auto": 5.0, "akku": 5.0, "bojler": 2.0, "fogyaszto": 0.0}  # alapérték típusonként

TIPUSOK = ("auto", "akku", "fogyaszto", "bojler")
HATASFOK = {"auto": 0.9, "akku": 0.95, "fogyaszto": 1.0, "bojler": 0.95}  # töltési veszteség: a hálózatból vett / a tárolt
