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
- **Eszköz hozzáadása, módosítása és törlése** (csak adminnak): az Energia-ütemező saját űrlapjával; a törlés megerősítést kér, és ugyanaz, mint a *Beállítások → Eszközök és szolgáltatások → Energia-ütemező → ⋮ → Törlés*.

<img src="kepek/tervezo.png" width="300" alt="Tervező: ár, eszközönkénti terv, korlát, kapcsolók">

Az ár-sávhoz a Rezsikövető Árgörbe szenzora kell (`argorbe:`; üresen az első árgörbe szenzort keresi).

## Honnan jönnek az adatok

| Forrás | Mit ad | Ha nincs |
|---|---|---|
| Rezsikövető 2.6.0+ (`hu_rezsi.osszesites`, 5 percenként) | számlák, fiókok, árgörbe, gázfogyasztás, tarifák; 2.15.0+: hónaplapozás a Költségek oldalon | a Költségek oldal csempéi halványak |
| Energia-ütemező (`hu_energia_utemezo.terv`) | autótöltés, bojler, ütemezett fogyasztók, korlát | ezek a csempék halványak |
| Bármely termosztát (`climate`) | fűt-e, bent és cél hőmérséklet | „Nincs termosztát” |
| [HC Thermostat](https://github.com/Gyuszko55/hc-thermostat) (nem kötelező) | „miért fűt” szöveg, hőigény, a fűtés mai költsége és fogyasztása | helyette a Rezsikövető gázfiókjának havi adatai látszanak |
| Beállított szenzorok | ház teljesítménye, napelem, akku | az adott csempe halvány |

A kártya magától csak három dolgot számol: W → kW átváltást, a Számla csempe „Eddig” összegét a fix díjas fiókok (szemétszállítás, távközlés) nélkül, és – ha van hitel/lízing fiók (Rezsikövető 2.8.0+) – a rezsi és a törlesztők szétválasztását (a háztartás összegéből a hitelfiókok része; a felugróban mindkettő és együtt is).

## Telepítés

Az **Energia-ütemező integrációval együtt települ** (0.4.0 óta): HACS-letöltés és újraindítás után a kártya magától betöltődik, külön fájlt másolni vagy erőforrást felvenni nem kell. Egy irányítópulton: *Szerkesztés → Kártya hozzáadása → Ház és rezsi*.

A mellékelt fotó (fiktív ház) útvonala: `/hu_energia_utemezo/haz.jpg`.

Ha korábban kézzel telepítetted (`/local/haz-es-rezsi/...` erőforrás), azt az erőforrást töröld (*Beállítások → Irányítópultok → Erőforrások*), hogy ne töltődjön be két példány.

## Beállítás

A kártya beállítás nélkül is működik: az első Rezsikövető-háztartást és az első fűtésre képes termosztátot veszi. Minden mező megadható a **vizuális szerkesztőben**, vagy kódban:

```yaml
type: custom:haz-es-rezsi-kartya
haztartas: Otthon                       # a Rezsikövető háztartás neve
futes: climate.nappali                  # fűtés-termosztát (bármely climate)
klima: climate.klima                    # második hőforrás
klima_teljesitmeny: sensor.klima_power  # a klíma mért teljesítménye (nem kötelező)
melegviz: Kombi kazán                   # ha nincs ütemezett bojler
haz_teljesitmeny: sensor.haz_teljesitmeny
szabad_teljesitmeny: sensor.energia_utemezo_szabad_teljesitmeny
napelem: sensor.napelem_teljesitmeny
akku_soc: sensor.akku_toltottseg
tarifa_ajanlo: sensor.otthon_tarifa_ajanlo_12_honap
argorbe: sensor.otthon_villany_argorbe
kep: /hu_energia_utemezo/haz.jpg
teljes: true                            # önálló irányítópulton (panel nézet)
```

| Mező | Jelentés |
|---|---|
| `haztartas` | a Rezsikövető háztartás neve; üresen az első |
| `futes` | fűtés-termosztát; üresen az első fűtésre képes, nem rejtett termosztát (HC Thermostat előnyben) |
| `klima` | második hőforrás (nem kötelező) |
| `klima_teljesitmeny` | a klíma mért teljesítménye (W/kW, nem kötelező) – ha megadod, ebből látja, hogy a klíma fűt-e (50 W fölött) |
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

- **1.21.1** (2026-12-31, Energia-ütemező 1.8.1) – kifizetetlen számla dőlt naranccsal; a mínuszos számla 0 Ft, a lezárt fiók végszámlája mínusz.
- **1.21.0** (2026-12-30, Energia-ütemező 1.8.0) – a Költségek oldalon hónaplapozás: jobbra-balra húzva (vagy ‹ › gombbal) az előző / következő hónap számlái a Számla csempén és a Számla, ill. a Minden szerződéstípus felugróban, pénztárkönyv szerint (a kifizetés hónapja). Visszafelé az első tárolt számláig, előre a következő hónapig. Rezsikövető 2.15.0+ kell hozzá.
- **1.20.0** (2026-12-26, Energia-ütemező 1.7.0) – a klíma állapota a mért teljesítményből (`klima_teljesitmeny`): sok klíma „idle”-t jelez, miközben alacsony fokozaton fűt; mérés nélkül fűtés üzemmódban „fűtés be, a klíma szerint most nem fűt”.
- **1.19.0** (2026-12-26, Energia-ütemező 1.6.0) – az előfizetéses fiók (Rezsikövető 2.11.1+) tételei behúzott alsorokként a Számla és a Minden szerződéstípus felugróban: e havi díj és állapot (fizetve / fizetendő / lejárt), a szerződéseknél a feltételek is.
- **1.18.3** (2026-12-25, Energia-ütemező 1.5.8) – a Minden szerződéstípus felugróban is fiókonként a tárgyhavi számla a Számla felugró logikájával (az időszak eddig / várható helyett).
- **1.18.2** (2026-12-25, Energia-ütemező 1.5.7) – a Számla csempén is a tárgyhónap összes számlája („Decemberben …”, alatta számlázott + még nem érkezett).
- **1.18.1** (2026-12-25, Energia-ütemező 1.5.6) – a Számla felugró tetején a „Várható” és az „Eddig” helyett a tárgyhónap összes számlája: számlázott (fizetett része külön) + számolt, még nem érkezett.
- **1.18.0** (2026-12-25, Energia-ütemező 1.5.5) – a Számla felugró fiókonként a tárgyhavi számlát mutatja: megérkezett számla normál betűvel (fizetve: zöld pipa), még nem érkezett, de e hónapban esedékes narancs dőlt betűvel, több hónapos ütemnél összeg csak az esedékesség hónapjában (Rezsikövető 2.10.3-tól).
- **1.17.0** (2026-12-25, Energia-ütemező 1.5.4) – eszköz törlése a tervezőből (megerősítéssel).
- **1.8.0** (2026-12-18, Energia-ütemező 0.4.0) – az integrációval települ; eszköz felvétele és módosítása a tervezőből, saját beviteli mezőkkel.
- **1.6.0** (2026-12-18) – tervező az Energia-ütemezőhöz: idővonal árral, eszközönkénti tervvel és korláttal, Azonnal és Vezérlés gomb.
- **1.5.0** (2026-12-18) – vizuális szerkesztő; új típusnév `haz-es-rezsi-kartya` (a régi is marad); a csempék és fülek új nevei.
- **1.4** – működik HC Thermostat nélkül is: bármely termosztát és a Rezsikövető gázfiókja.
- **1.3** – felugró ablakok grafikonokkal; a görgetés nem ugrik vissza frissítéskor.

---

## English

A Home Assistant card (Hungarian UI) that puts the Energy scheduler, the Rezsikövető utility-bill integration and your thermostats on one screen: **Működés** (what the house is doing) and **Költségek** (what it costs). It is installed and loaded by the Energy scheduler integration (0.4.0+), no manual resource needed: add the card *Ház és rezsi*. The bundled picture (a fictional house) is at `/hu_energia_utemezo/haz.jpg`. Tapping the scheduled-devices tile opens a planner (with forms to add or edit scheduled devices) for the Energy scheduler: a 24-hour timeline with quarter-hour prices, each device's planned run and deadline, total planned power against the breaker limit, and Immediately / Control switches. It has a visual editor; every option is optional.
