# Energia-ütemező (Home Assistant)

[![Validate](https://github.com/Gyuszko55/hu-energia-utemezo/actions/workflows/validate.yml/badge.svg)](https://github.com/Gyuszko55/hu-energia-utemezo/actions/workflows/validate.yml) [![HACS: egyedi tároló](https://img.shields.io/badge/HACS-egyedi%20t%C3%A1rol%C3%B3-41BDF5)](https://hacs.xyz/docs/faq/custom_repositories/)

*English: [README.en.md](README.en.md)*

Megtervezi, mikor töltsön az elektromos autó, mikor töltsön vagy merítsen az energiatároló, mikor fűtsön a bojler, és mikor induljon egy átidőzíthető fogyasztó (mosogatógép, szárító). Az árat a [Rezsikövető](https://github.com/Gyuszko55/ha-energia-elszamolas-hu) Árgörbe szenzorából veszi, a napelem-többletet a Rezsikövető Napelem-többlet szenzorából.

**Alapból árnyéküzemben fut:** tervez, megmutatja, mit tenne és miért, de **semmit nem kapcsol**. Eszközönként a **Vezérlés** kapcsolóval kapcsolható be a valódi kapcsolás (0.2): kapcsoló, input_boolean vagy nyomógomb; autónál a töltőáram (A) külön mezőben, a be/ki ilyenkor is a kapcsolóval megy. Csak azt kapcsolja ki, amit ő kapcsolt be; kézi közbenyúlás után a határidőig nem nyúl az eszközhöz. Bekapcsolás után legalább 5 percig megy, kikapcsolás után legalább 5 percig áll (a korlát ennél is előbbre való), és a kapcsolónak 2 perce van visszajelezni; a sikertelen kikapcsolást háromszor újra próbálja. Három fázisnál a fázisonkénti mérőkkel fázisonként nézi a korlátot; napelemnél a hálózati vételezés szenzorával a részleges fedezetet is látja. A bojlernek komfort-alsóhatár adható. Árgörbe nélkül a határidős eszközt a legkorábbi negyedórákban indítja, a többihez nem nyúl.

## Mit tud

- **Legolcsóbb negyedórák a határidő előtt.** A2/H/GEO-n a völgyidőszak, D-n a negyedórás ár szerint.
- **Kismegszakító-korlát.** Fázisok × amper × 230 V. A mostani negyedórában a ház mért teljesítményével számol, a jövőben a beállított alapterheléssel. Az autótöltő ilyenkor kisebb árammal tölt (legalább 6 A minden fázisán, háromfázisú töltőnél 4,14 kW); a nem szabályozható fogyasztó vár.
- **Kímélő autótöltés (1.7.0, alapból be).** Rövid (legfeljebb 1 órás) tervezett szünetre nem kapcsolja ki a töltőt, hanem 6 A-en tölt tovább; kapcsolni csak a töltés elején, végén, hosszabb szünetnél vagy a korlát miatt kapcsol, legfeljebb negyedóránként. Kíméli az autó fedélzeti töltőjét és a relét. Eszközönként kikapcsolható.
- **Napelem-többlet.** Amit a többlet fedez, az átvételi áron számít, és egy negyedórában csak egyszer osztja ki.
- **Azonnal kapcsoló** eszközönként: most, a korlátig.
- **Miért?** szenzor magyar indoklással.

Sorrend minden percben: védelmi korlát → felhasználói kényszer (Azonnal, határidő) → napelem-többlet → legolcsóbb negyedórák → vár. A határidő mindig előbbre való, mint a megtakarítás.

**Előrejelzések (0.8.0):** a jövő negyedóráiban a ház alapterhelését a **fogyasztási profilból** veszi (a házmérő elmúlt 14 napja, óránként a felső negyedes érték – a korlát szempontjából óvatos), ahol nincs adat, az állandóból. Megadott **napelem-előrejelzésnél** a várható többletet (termelés × óvatosság − alapterhelés) a jövő negyedóráira is számolja: amennyit egy eszköz ebből fedez, az az átvételi áron kerül, így a töltés, a bojler és az energiatároló töltése a várhatóan napos negyedórákra kerül (a Miért-sor írja, mennyi jön várhatóan a napból). Az **energiatároló** csak akkor merít, ha a mostani ár drágább, mint a legolcsóbb visszatöltés (a következő 24 órában, vagy a várható napelem-többlet) a körhatásfokkal és a kopással; ha a tárolt energia kevés, a legdrágább negyedórákra tartogatja.

**Tanulás és elemzés (1.4.0):** az előrejelzés és a tény összevetéséből óránként korrigál – a napelem-előrejelzést csak lefelé, a fogyasztási profilt csak felfelé (mindig az óvatos irányba). Az *Éves megtakarítás* szenzor és a `terv` szolgáltatás idei, tavalyi, összes és havi bontásban mutatja a költséget, az elért átlagárat és a megtakarítást.

**Optimalizálás (1.3.0):** eszközönként rugalmasság (mennyire tolható későbbre) és indításonkénti költség (kevesebb ki-be kapcsolás). Választható *kísérleti egzakt összevetés*: egy matematikai optimalizáló (MILP) 15 percenként megtervezi ugyanazt, és megmutatja, mennyivel lehetne jobb a terv – nem vezérel.

**Előretekintés (1.2.0):** az energiatároló a következő 24 órát időrendben tervezi (töltés a hálózatról és a napelemből, merítés a legdrágább negyedórákban, a minimum töltöttség alá soha), és megmutatja a várható töltöttséget óránként. Az ütemező óránként összeveti az előrejelzett és a tényleges napelem-termelést és alapterhelést; a fogyasztási profil hétköznapra és hétvégére külön számol.

**Szabályozás és energiamérleg (1.1.0):** bármely eszközhöz megadható teljesítmény-szabályozó (W, kW, A vagy %) és legkisebb teljesítmény – a korláthoz igazítva kisebb teljesítménnyel is megy. Az energiatárolónak külön merítési teljesítménye, töltési és merítési hatásfoka adható. Az *Energiamérleg* szenzor a napelem, az energiatároló, a hálózat és a ház teljesítményét egy mérlegben mutatja (ami nincs mérve, a többiből számolja).

**Közös optimalizálás (0.7.0):** az eszközök a **fontosság** (1–5, eszközönként állítható), azon belül a **sürgősség** (mennyi tartalék negyedóra van a határidőig) szerint kapják a negyedórákat. Bekapcsolt *Közös optimalizálás* mellett (alap) több sorrendet is kipróbál – határidő szerint, a nem megszakíthatókat előre, a nagyobb igényt előre, kevés eszköznél minden sorrendet, utána szomszédos cserékkel javít –, és azt választja, amelyben fontossági szintenként a legkevesebb igény marad ki, azon belül a legolcsóbb. Az összevetést (mohó és választott költség, megtakarítás, kimaradó kWh) az *Állapot* szenzor `optimalizalas` jellemzője mutatja. A tervezés háttérszálon fut.

## Eszköztípusok

| Típus | Igény | Megjegyzés |
|---|---|---|
| Autótöltő | (cél − SoC) × kapacitás ÷ 0,9, vagy fix kWh | darabolható, szabályozható áram |
| Energiatároló | (cél − SoC) × kapacitás ÷ 0,95, vagy fix kWh | üzemmód: töltés / önfogyasztás / tartás |
| Átidőzíthető fogyasztó | fix kWh (egy futás) | alapból egyben fut |
| Bojler (0.3) | (cél − víz hőfoka) × liter × 1,163 Wh ÷ COP ÷ 0,95 | hiszterézis, heti legionella-ciklus, megszakítható |

## Entitások eszközönként

Következő indulás · Tervezett költség (átlagár, megtakarítás a mostani indításhoz képest, negyedórák) · Miért? · Most menne · Azonnal · Vezérlés · Havi költség (0.9.0) · (energiatárolónál) Energiatároló üzemmód.

Az ütemezőn: Szabad teljesítmény (ha van korlát) · Energiamérleg (1.1.0) · Éves megtakarítás (1.4.0) · **Állapot** (0.6.0, diagnosztikai: rendben / figyelmeztetés / hiba, az okokkal, a közös optimalizálás összevetésével, a fogyasztási profillal és a várható napelem-többlettel) · Havi megtakarítás (0.9.0).

Szolgáltatás: `hu_energia_utemezo.terv` (csak válasz) – minden eszköz terve negyedórákkal, futásnapló, napi és havi összesítés, az ütemező állapota.

**Diagnosztika:** *Beállítások → Eszközök és szolgáltatások → Energia-ütemező → ⋮ → Diagnosztika letöltése* – beállítások, eszközök, állapot és terv egy fájlban (hibabejelentéshez).

## Frissítés 0.x-ről 1.0-ra

Semmit nem kell tenni. Az első indításkor a beállításokba kiírja az azóta bejött mezők alapértékét (mérő elavulási ideje 10 perc, tartalék 0 %, közös optimalizálás és fogyasztási profil be, előrejelzés-szorzó 80 %, eszközönként fontosság 3, energiatárolónál körhatásfok 90 % és kopás 20 Ft/kWh) – ezekkel futott eddig is. Visszalépni 0.9-re lehet, de az 1.0-ban módosított beállítások a régiben nem látszanak. Változott viselkedés (0.5.4 óta): ha korlát van beállítva, és a megadott ház-, fázis- vagy árammérő nem ad friss adatot, az ütemező új eszközt nem indít.

## Tesztelés

Egységtesztek (`tests/`, Home Assistant nélkül is) és integrációs tesztek valódi, tesztkörnyezeti Home Assistanttal (`tests_ha/`, pytest-homeassistant-custom-component): beállítás, entitások, szolgáltatás, kapcsolás, űrlapok, migráció, diagnosztika, eltávolítás. A GitHub minden változtatásnál lefuttatja a legrégebbi támogatott (2025.9) és a legújabb Home Assistanttal is, a hassfest- és a HACS-ellenőrzéssel együtt.

## Feltétel

Rezsikövető 2.6.0+ (Árgörbe), napelemhez 2.7.0+ (Napelem-többlet).

## Telepítés

1. **HACS** → jobb felső menü → *Egyedi tárolók* → tároló: `https://github.com/Gyuszko55/hu-energia-utemezo`, típus: *Integráció* → *Hozzáadás*.
2. Keresd meg az **Energia-ütemező**-t, *Letöltés*, majd indítsd újra a Home Assistantot. A Ház és rezsi kártya ezzel együtt települ.
3. *Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → Energia-ütemező*.

Kézzel: a `custom_components/hu_energia_utemezo` mappát másold a Home Assistant `config/custom_components` mappájába, majd újraindítás.

## Beállítás

**Ütemező** (egy háztartásra egy):

| Mező | Mit adj meg |
|---|---|
| Árgörbe | a Rezsikövető villanyfiókjának *Árgörbe* szenzora |
| Napelem-többlet | (nem kötelező) a Rezsikövető *Napelem-többlet* szenzora |
| Ház teljesítménye | (nem kötelező) a fő mérő pillanatnyi teljesítménye (W vagy kW) |
| Fázisok, amper | a főkapcsoló / kismegszakító – ebből lesz a korlát |
| Alapterhelés | amit a ház a jövőbeli negyedórákban átlagosan fogyaszt (kW) |
| Árammérők | (0.6.0, nem kötelező) fázisonként az áram (A); a kismegszakító áramot figyel, ezért pontosabb a teljesítménynél. Három fázisnál mind a három kell |
| Biztonsági tartalék | (0.6.0) ennyi százalékkal kisebb korláttal számol |
| Fogyasztási profil | (0.8.0, alap be) a házmérő elmúlt 14 napjából napszakonként számolja az alapterhelést |
| Napelem-előrejelzés | (0.8.0, nem kötelező) Solcast, Open-Meteo Solar Forecast vagy hasonló szenzor; mellette az óvatossági szorzó (alap 80 %) |
| Mérő elavulási ideje | (0.5.4, alap 10 perc) ha a ház-, fázis-, többlet- vagy vételmérő ennyi ideje nem jelentett, elavultnak veszi; 0 = nem vizsgálja |

**Eszközök** (alfiók, *Eszköz hozzáadása*): név, típus (autótöltő / energiatároló / átidőzíthető fogyasztó), teljesítmény, igény (kWh vagy töltöttség-szenzor + cél), határidő, megszakítható-e, és a kapcsoló, amit majd vezérel.

## Ház és rezsi kártya

Az integráció egy irányítópult-kártyát is hoz és magától betölt (0.4.0 óta, külön telepítés nélkül), amely az ütemező, a Rezsikövető és a termosztátok adatait egy képernyőn mutatja: **Működés** (mi történik a házban) és **Költségek** (mibe kerül). Vizuális szerkesztővel, beállítás nélkül is működik. Az ütemezett eszközök csempéjén **tervező** nyílik: 24 órás idővonal árral, eszközönkénti tervvel és korláttal, Azonnal és Vezérlés gombbal, és innen eszköz is felvehető vagy módosítható. Leírás és beállítás: [kartya/README.md](kartya/README.md).

Hogyan kapcsolódik az ütemező és a kártya a [Rezsikövetőhöz](https://github.com/Gyuszko55/ha-energia-elszamolas-hu), a [HC Thermostathoz](https://github.com/Gyuszko55/hc-thermostat) és a [HC hőfoktárcsához](https://github.com/Gyuszko55/hc-dial-card): [docs/KAPCSOLATOK.md](docs/KAPCSOLATOK.md), ábrával.

**Napelemes szimuláció (1.5.0):** ahol nincs napelem, a *Napelem és energiatároló* csempe egy „mi lenne, ha…” szimulátort nyit: teljesítmény, tájolás, dőlés, energiatároló, visszatáplálás és költségek alapján a házmérő elmúlt egy évének óránkénti fogyasztásával számolja ki a termelést, az önellátást, a megtakarítást és a megtérülést (energiatároló- és méretváltozatokkal). Beépített magyarországi besugárzási táblázattal dolgozik, a hely a Home Assistant beállításából jön – külső szolgáltatás nem kell. Szolgáltatásként is hívható: `hu_energia_utemezo.napelem_szimulacio`.

<img src="kartya/kepek/szeles.png" width="640" alt="Ház és rezsi kártya (mintaadatokkal)">

## Biztonság

- Új eszköznél a **Vezérlés ki** – addig csak javasol. Előbb nézd meg néhány napig, mit tenne (*Miért?*, *Következő indulás*).
- Csak olyan gépet kapcsoltass, amely áramkimaradás után magától folytatja / elindul (pl. késleltetett indításra állított mosogatógép).
- Bojlernél a bojler saját termosztátja legyen legalább a legionella-hőfokon (alap 65 °C), különben a ciklus nem éri el, és hetente újrapróbálja.
- Életvédelmi vagy fagyvédelmi eszközt (hűtő, fagyasztó, keringető szivattyú) ne bízz rá.
- A szoftveres korlát **nem helyettesíti** a megfelelően méretezett kismegszakítót és villamos védelmet: csak abban segít, hogy az ütemező ne indítson többet, mint ami belefér.
- **Rövid túlterhelési csúcs (0.6.0):** ha a mért terhelés egy percre a korlát fölé ugrik (legfeljebb 120 %-ra, pl. vízforraló), a saját menő eszköz nem áll le, de ebben a percben újat nem indít. Ha a túlterhelés tovább tart vagy nagyobb, a saját eszközök azonnal visszavesznek.
- **Állapot szenzor és diagnosztika (0.6.0):** az ütemező *Állapot* szenzora (rendben / figyelmeztetés / hiba) jellemzőiben mutatja az elavult mérőket, a túlterhelést, a sikertelen és hibás kapcsolásokat, a hiányzó árgörbét. Az integráció menüjéből *Diagnosztika letöltése* is van.
- **Mérőkiesés (0.5.4):** ha korlát van beállítva, és a ház- vagy egy fázismérő nem ad számot, vagy a beállított ideje (alap 10 perc) nem jelentett, az ütemező új eszközt nem indít, amíg a mérés vissza nem jön; ami megy, megy tovább. A Miért-sor és a napló szól róla. Az elavult napelem-többletet nullának veszi. Ismeretlen (`unknown`) vagy elérhetetlen kapcsolóhoz nem nyúl.
- Ha kézzel kikapcsolod, a határidőig nem kapcsolja vissza.
- **Ütemezésen kívüli futás (0.5.0):** ha egy eszköz megy, de nem az ütemező indította (kézzel vagy a gép saját időzítőjével), a kártya az ütemezések között mutatja: kezdés, mostani teljesítmény, eddigi fogyasztás és költség, a grafikonon csíkos sávval. Ehhez add meg az eszköz **Teljesítmény-szenzorát** (pl. az okos konnektorét; 20 W fölött működőnek veszi, a 15 percnél rövidebb szünet nem szakítja meg); nélküle a kapcsoló állapotából és a névleges teljesítményből becsül.
- **Megtakarítás és összesítések (0.9.0):** minden futásnál a nap átlagárához mért megtakarítás (negatív, ha drágább volt), az ütemező indította futásnál az indításkor tervezett költség is; a napi és havi összesítés (tervezett / tényleges) a `hu_energia_utemezo.terv` szolgáltatás válaszában van. Új szenzorok: eszközönként *Havi költség*, az ütemezőn *Havi megtakarítás* (hónap elején nulláról).
- **Futásnapló (0.5.1):** minden futás felkerül a naplóba (kezdet, vég, fogyasztás, legnagyobb teljesítmény, költség, ki indította); a napló a `hu_energia_utemezo.terv` szolgáltatás válaszában van (a kártya 1.16.1-től nem mutatja). A Teljesítmény-szenzor megadásakor a korábbi futásokat is visszatölti: a részletes előzményből percre, a régebbi óránkénti statisztikából órára pontosan (legfeljebb 400 napra vissza; ezek költsége nem ismert).

## Licenc

MIT – lásd [LICENSE](LICENSE).
