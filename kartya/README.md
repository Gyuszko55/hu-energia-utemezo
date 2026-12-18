# Ház és rezsi kártya

Egy kártya, két oldallal: **Működés** (mi történik a házban) és **Költségek** (mibe kerül). Az Energia-ütemező, a [Rezsikövető](https://github.com/Gyuszko55/ha-energia-elszamolas-hu) és a termosztátok adatait rakja egy képernyőre. Saját mérésből nem számol, csak megjeleníti, amit ezek adnak.

Széles képernyőn két oszlop, telefonon két fül. Minden csempére koppintva felugró ablak nyílik a részletekkel és 24 órás grafikonnal. Ami a háztartásban nincs meg (például napelem vagy autótöltő), az halványan látszik, és a csempe megírja, mi kellene hozzá.

![Ház és rezsi kártya széles képernyőn](kepek/szeles.png)

<p>
<img src="kepek/mobil.png" width="300" alt="Telefonon: két fül, Működés és Költségek">
<img src="kepek/felugro.png" width="300" alt="Felugró ablak: fűtés és melegvíz, 24 órás grafikonnal">
</p>

*A képeken kitalált mintaadatok vannak (Minta-ház).*

*English: see the end of this page.*

## Csempék

| Működés | Költségek |
|---|---|
| Napelem és házi akku | Számla előrejelzése és ellenőrzése |
| Okos autótöltés | Minden szerződéstípus és szolgáltató |
| Fűtés és melegvíz | Dinamikus negyedórás ár |
| Valós idejű mérőadat | Legolcsóbb fogyasztási időpontok |
| Legolcsóbb hálózati időpontok | Tarifa-összevetés (12 hónap) |
| Csúcs- és teljesítménykorlát | Automatikus szolgáltatóváltás |

## Tervező (Energia-ütemező)

A *Legolcsóbb fogyasztási időpontok* csempére (és ha van autótöltő, az *Okos autótöltés* csempére) koppintva a tervező nyílik meg:

- **24 órás idővonal**: felül a negyedórás ár (zöld olcsó, narancs drága), alatta eszközönként a tervezett futás és a határidő (piros vonal), alul az összes tervezett teljesítmény a kismegszakító-korláttal; fehér vonal: most.
- **Az ütemező**: árnyéküzem vagy vezérel, korlát, szabad teljesítmény, napelem-többlet, árforrás.
- **Eszközönként** az **Azonnal** és a **Vezérlés** kapcsoló gombként (koppintásra vált), és a terv: állapot, miért, idő, költség, átlagár, igény, töltöttség, bojlernél a víz hőfoka, határidő.

<img src="kepek/tervezo.png" width="300" alt="Tervező: ár, eszközönkénti terv, korlát, kapcsolók">

Az ár-sávhoz a Rezsikövető Árgörbe szenzora kell (`argorbe:`; üresen az első árgörbe szenzort keresi).

## Honnan jönnek az adatok

| Forrás | Mit ad | Ha nincs |
|---|---|---|
| Rezsikövető 2.6.0+ (`hu_rezsi.osszesites`, 5 percenként) | számlák, fiókok, árgörbe, gázfogyasztás, tarifák | a Költségek oldal csempéi halványak |
| Energia-ütemező (`hu_energia_utemezo.terv`) | autótöltés, bojler, ütemezett fogyasztók, korlát | ezek a csempék halványak |
| Bármely termosztát (`climate`) | fűt-e, bent és cél hőmérséklet | „Nincs termosztát” |
| [HC Thermostat](https://github.com/Gyuszko55/hc-thermostat) (nem kötelező) | „miért fűt” szöveg, hőigény, a fűtés mai költsége és fogyasztása | helyette a Rezsikövető gázfiókjának havi adatai látszanak |
| Beállított szenzorok | ház teljesítménye, napelem, akku | az adott csempe halvány |

A kártya magától csak két dolgot számol: W → kW átváltást, és a Számla csempe „Eddig” összegét a fix díjas fiókok (szemétszállítás, távközlés) nélkül.

## Telepítés

1. Másold a `haz-es-rezsi-kartya.js` fájlt a Home Assistant `config/www/haz-es-rezsi/` mappájába. Ha fotót is szeretnél a vonalas házrajz helyett, a `haz.jpg`-t is (fiktív ház, nem valódi).
2. *Beállítások → Irányítópultok → jobb felső menü → Erőforrások → Erőforrás hozzáadása*:
   URL: `/local/haz-es-rezsi/haz-es-rezsi-kartya.js`, típus: *JavaScript modul*.
3. Frissítsd a böngészőt, majd egy irányítópulton: *Szerkesztés → Kártya hozzáadása → Ház és rezsi*.

Frissítéskor cseréld a fájlt, és az erőforrás URL-jének végére írj új számot (például `?v=2`), hogy a böngésző ne a régit töltse be.

## Beállítás

A kártya beállítás nélkül is működik: az első Rezsikövető-háztartást és az első fűtésre képes termosztátot veszi. Minden mező megadható a **vizuális szerkesztőben**, vagy kódban:

```yaml
type: custom:haz-es-rezsi-kartya
haztartas: Otthon                       # a Rezsikövető háztartás neve
futes: climate.nappali                  # fűtés-termosztát (bármely climate)
klima: climate.klima                    # második hőforrás
melegviz: Kombi kazán                   # ha nincs ütemezett bojler
haz_teljesitmeny: sensor.haz_teljesitmeny
szabad_teljesitmeny: sensor.energia_utemezo_szabad_teljesitmeny
napelem: sensor.napelem_teljesitmeny
akku_soc: sensor.akku_toltottseg
tarifa_ajanlo: sensor.otthon_tarifa_ajanlo_12_honap
argorbe: sensor.otthon_villany_argorbe
kep: /local/haz-es-rezsi/haz.jpg
teljes: true                            # önálló irányítópulton (panel nézet)
```

| Mező | Jelentés |
|---|---|
| `haztartas` | a Rezsikövető háztartás neve; üresen az első |
| `futes` | fűtés-termosztát; üresen az első fűtésre képes, nem rejtett termosztát (HC Thermostat előnyben) |
| `klima` | második hőforrás (nem kötelező) |
| `futes_koltseg`, `futes_fogyasztas` | a fűtés mai költsége és fogyasztása (pl. HC Thermostat szenzorai) |
| `melegviz` | szöveg, ha nincs ütemezett bojler |
| `haz_teljesitmeny` | a ház pillanatnyi teljesítménye (W vagy kW) |
| `szabad_teljesitmeny` | az Energia-ütemező *Szabad teljesítmény* szenzora |
| `napelem`, `akku_soc` | napelem teljesítménye (W vagy kW), házi akku töltöttsége (%) |
| `tarifa_ajanlo`, `d_kulonbseg` | Rezsikövető tarifa-ajánló, illetve D árszabással különbség szenzor |
| `argorbe` | Rezsikövető Árgörbe szenzor a felugró ár-grafikonhoz |
| `kep` | kép a vonalas házrajz helyett |
| `teljes` | teljes magasság, középre igazítva (önálló irányítópulthoz) |

Önálló irányítópulthoz a *Panel* nézettípust ajánljuk `teljes: true`-val.

A régi típusnév (`custom:energia-kozpont-kartya`) is működik.

## Változások

- **1.6.0** (2026-12-18) – tervező az Energia-ütemezőhöz: idővonal árral, eszközönkénti tervvel és korláttal, Azonnal és Vezérlés gomb.
- **1.5.0** (2026-12-18) – vizuális szerkesztő; új típusnév `haz-es-rezsi-kartya` (a régi is marad); a csempék és fülek új nevei.
- **1.4** – működik HC Thermostat nélkül is: bármely termosztát és a Rezsikövető gázfiókja.
- **1.3** – felugró ablakok grafikonokkal; a görgetés nem ugrik vissza frissítéskor.

---

## English

A Home Assistant card (Hungarian UI) that puts the Energy scheduler, the Rezsikövető utility-bill integration and your thermostats on one screen: **Működés** (what the house is doing) and **Költségek** (what it costs). Install: copy `haz-es-rezsi-kartya.js` (and optionally `haz.jpg`, a fictional house) to `config/www/haz-es-rezsi/`, add `/local/haz-es-rezsi/haz-es-rezsi-kartya.js` as a *JavaScript module* resource, then add the card *Ház és rezsi*. Tapping the scheduled-devices tile opens a planner for the Energy scheduler: a 24-hour timeline with quarter-hour prices, each device's planned run and deadline, total planned power against the breaker limit, and Immediately / Control switches. It has a visual editor; every option is optional.
