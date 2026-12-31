# Változásnapló

## 1.8.1 – 2026-12-31

- **Ház és rezsi kártya (1.21.1) – havi számlák a tényleges fizetés szerint** (a Rezsikövető 2.17.0 szabályaihoz):
  a megérkezett, még ki nem fizetett számla összege dőlt narancs betűvel látszik (a lejárt piros marad); a mínuszos
  számla összege a fiók sorában is 0 Ft; a lezárt fiók mínuszos végszámlája az összesenben mínuszként számít.

## 1.8.0 – 2026-12-30

- **Ház és rezsi kártya (1.21.0) – hónaplapozás a Költségek oldalon:** a „Mibe kerül” oszlopot jobbra-balra húzva
  (vagy a hónapnév melletti ‹ › gombbal) az előző, illetve a következő hónap számlái látszanak: a Számla csempe és a
  Számla, valamint a Minden szerződéstípus felugró az adott hónapra szól. Visszafelé az első tárolt számla hónapjáig,
  előre a következő hónapig (az már becslés: a kiállított és a várható számlák) lehet lapozni; a hónapnévre koppintva
  vissza a mostanira. Múlt hónapban a fizetendő sor nem látszik (az mindig a mai állapot). A többi csempe (árak,
  tarifa, ütemező) a mai állapotot mutatja. Rezsikövető 2.15.0 kell hozzá; régebbivel nincs lapozás.

## 1.7.0 – 2026-12-26

- **Autótöltés – 6 A alsó határ minden fázison:** az autótöltő legkisebb teljesítménye eddig egy fázisra volt számolva
  (1,4 kW), így háromfázisú töltőnél a tervező 6 A alatti áramot is tervezhetett. Mostantól 6 A × a töltő fázisszáma
  (háromfázisú töltőnél 4,14 kW), a beírt „legkisebb teljesítmény” sem mehet ez alá, és a töltőáram-entitásra sosem
  kerül 6 A-nél kisebb érték, akkor sem, ha az entitás minimuma 0.
- **Kímélő töltés (autó, alapból be):** a menő töltést rövid (legfeljebb 1 órás) tervezett szünetre nem kapcsolja ki,
  hanem a legkisebb árammal (6 A) tölt tovább – ez kíméli az autó fedélzeti töltőjét és a töltő reléjét. Kapcsolni csak
  a töltés elején, végén, hosszabb szünetnél vagy a kismegszakító-korlát miatt kapcsol (a korlát előbbre való). A
  minimális be- és kikapcsolt idő autónál 15 perc (eddig 5). Az eszköz beállításaiban kikapcsolható.
- **Ház és rezsi kártya (1.20.0) – klíma mért teljesítménye:** új, nem kötelező `klima_teljesitmeny` mező. Sok klíma
  „idle”-t jelez, miközben alacsony fokozaton fűt; a mért teljesítményből (50 W fölött) a kártya a valóságot mutatja,
  pl. „fűt (291 W)”. Mérés nélkül fűtés üzemmódban az „idle” helyett „fűtés be, a klíma szerint most nem fűt”.

## 1.6.0 – 2026-12-26

- **Ház és rezsi kártya (1.19.0) – előfizetések tételenként:** a Rezsikövető 2.11.1-től az előfizetéses (Előfizetések és
  biztosítások) fiók tételei a fiók sora alatt behúzott alsorokként látszanak.
  - *Számla előrejelzése és ellenőrzése* felugró: tételenként az e havi díj – fizetve (zöld pipa, kártyánál és csoportos
    beszedésnél „automatikus”), fizetendő (narancs dőlt), lejárt (piros) –, vagy ha nem ebben a hónapban esedékes,
    összeg nélkül a következő esedékesség. A fiók sorában „3 tétel díja”, „következő díj”.
  - *Minden szerződéstípus és szolgáltató* felugró: a fiók havi díja (évente, tételszám), a tárgyhavi díj, és
    tételenként a feltételek is: összeg és gyakoriság, fizetési mód, szolgáltató.
  - Régebbi Rezsikövetővel (tételek nélkül) a kártya a korábbiak szerint működik.

## 1.5.8 – 2026-12-25

- **Ház és rezsi kártya (1.18.3) – tárgyhavi számla a szerződéseknél is:** a *Minden szerződéstípus és szolgáltató* felugróban fiókonként az „Ebben az időszakban: eddig / várható” sor helyett a tárgyhavi számla látszik, ugyanazzal a logikával, mint a Számla felugróban (pl. „Decemberi számla”). A megérkezett számla normál betűvel látszik, a fizetett mellett zöld pipa van. A még nem érkezett, de esedékes számla narancssárga, dőlt betűvel jelenik meg. Több hónapos ütemnél összeg csak az esedékesség hónapjában szerepel. Régebbi Rezsikövetővel (2.10.3 előtt) a régi sor marad.

## 1.5.7 – 2026-12-25

- **Ház és rezsi kártya (1.18.2) – tárgyhavi összeg a csempén is:** a *Számla előrejelzése és ellenőrzése* csempén a „Ebben az időszakban várhatóan” és az „Eddig” sor helyett a tárgyhónap összes számlája látszik (pl. „Decemberben 29 610 Ft”), alatta a számlázott és a még nem érkezett rész. Rezsi és egyéb kiadás esetén a rezsi sora és az egyéb kiadás sora is a tárgyhavi összeget mutatja. Régebbi Rezsikövetővel (2.10.3 előtt) a régi sorok maradnak.

## 1.5.6 – 2026-12-25

- **Ház és rezsi kártya (1.18.1) – tárgyhavi összeg a Számla felugró tetején:** a „Várható ebben az időszakban” és az „Eddig” sor helyett egy sor mutatja a tárgyhónap összes számláját (pl. „Decemberi számlák összesen”). Ez a már megérkezett számlák (ebből a fizetett rész külön) és a számolt, még nem érkezett számlák együtt. A jóváíró, nincs fizetendő számla 0-val számít. Rezsi és egyéb kiadás esetén mindkét blokkban és az „Együtt” blokkban is így látszik. Régebbi Rezsikövetővel (2.10.3 előtt) a régi sorok maradnak.

## 1.5.5 – 2026-12-25

- **Ház és rezsi kártya (1.18.0) – tárgyhavi számla fiókonként:** a *Számla előrejelzése és ellenőrzése* felugró fiókonkénti listája a Rezsikövető 2.10.3-tól a tárgyhónap számláját mutatja.
  - Ha a számla megérkezett, az összege normál betűvel látszik, alatta a kelte és a határidő. A fizetett számla mellett zöld pipa van, a lejárt piros.
  - Ha még nem érkezett meg, de ebben a hónapban esedékes, a várható összeg narancssárga, dőlt betűvel látszik.
  - Ha a fiók több hónapot számláz egyszerre, összeg csak abban a hónapban szerepel, amikor a számla esedékes. A többi hónapban csak a következő számla napja.
  - Régebbi Rezsikövetővel a lista a régi (eddig / várható) formában marad.
- Új teszt a négy esetre (Node.js-sel fut, nélküle kimarad).

## 1.5.4 – 2026-12-25

- **Ház és rezsi kártya (1.17.0) – eszköz törlése a tervezőből:** eddig a tervezőben egy ütemezett eszközt fel lehetett venni és módosítani, törölni viszont csak a Beállítások oldalán lehetett. Mostantól adminnak eszközönként a *Módosítás* mellett *Törlés* gomb is van. Megerősítés után a Home Assistant saját alfiók-törlése fut (ugyanaz, mint a *Beállítások → Eszközök és szolgáltatások → Energia-ütemező → ⋮ → Törlés*): megszűnik az eszköz ütemezése, kapcsolói és szenzorai. Magát a gépet nem kapcsolja ki.
- Új teszt: a gomb csak adminnak látszik, megerősítés nélkül nem töröl, hibánál a megerősítő lapon marad (Node.js-sel fut, nélküle kimarad).

## 1.5.3 – 2026-12-25

- **Ház és rezsi kártya (1.16.1):** a „Legolcsóbb fogyasztási időpontok” csak a mostani és a tervezett ütemezést mutatja. Kikerült a csempéről az „utoljára …” rész, a részletekből pedig az eszközönkénti „korábbi futások”, „naponta” és „havonta” blokk. Az adatok megmaradnak: a futásnapló és az összesítések a `hu_energia_utemezo.terv` szolgáltatás válaszában, a havi költség és megtakarítás a szenzorokban.

## 1.5.2 – 2026-12-25

- **Ház és rezsi kártya (1.16.0) – felkészülés a Rezsikövető 2.10.0-ra:** a Rezsikövető 2.10.0-tól a hitel, a lízing és az üzemanyagkártya nem rezsi. A háztartás várható összege ekkor eleve csak a rezsi, az egyéb kiadás külön összegben jön, a fiókok pedig kategóriát kapnak. A kártya ezt felismeri, és nem vonja le még egyszer a hitelt (ami hibás, akár negatív rezsiösszeget adna). A rezsi és az egyéb kiadás szétválasztása a fiók kategóriája szerint történik, így az üzemanyagkártya és a rezsinek vagy nem rezsinek átkapcsolt fiók is jó helyre kerül. Ha az egyéb kiadás nem csak hitel, a blokk címe „Egyéb kiadások”.
- Régebbi Rezsikövetővel (2.9.x) a kártya változatlanul működik. A fizetendő összeg továbbra is minden fiókot tartalmaz.
- Új teszt: a kártya a 2.9.x és a 2.10.0 formájú válasszal is ugyanazt a rezsi- és hitelösszeget mutatja (Node.js-sel fut, nélküle kimarad).

## 1.5.1 – 2026-12-23

- **Napelemes szimuláció – cserék a megtérülésben:** az inverter és az energiatároló cseréje is beszámít (alapból 12 évente: a 12. és a 24. évben). Invertercsere 75 000 Ft/kWp, tárolócsere a mai tárolóár 70 %-a (az árcsökkenéssel együtt) – mindhárom átírható a kártyán (*Cserék a futamidő alatt*) és a szolgáltatásban (`csere_ev`, `inverter_ar_kwp`, `akku_csere_szazalek`; `csere_ev: 0` = cserék nélkül, a régi számítás).
- A megtérülés mostantól az az időpont, ahonnan az egyenleg a futamidő végéig már nem fordul mínuszba (egy későbbi csere visszaviheti); a 20 éves mérleg a 20 éven belüli cseréket is levonja. A kártya (1.15.1) a Megtérülés és a 20 év mérlege dobozban és a részletekben évenként mutatja a cseréket.
- 306 egység- + 11 integrációs teszt.

## 1.5.0 – 2026-12-23

- **Napelemes szimuláció – „mi lenne, ha…”:** új `napelem_szimulacio` szolgáltatás (csak válasz) és a *Ház és rezsi* kártya (1.15.0) *Napelem és energiatároló* csempéjén, ha nincs napelem, egy szimulátor. A házmérő elmúlt egy évének óránkénti statisztikájával (a hiányzó órákat a hónap+óra átlagával pótolja) és a beépített magyarországi besugárzási táblázattal (déli, 35°: ≈1275 kWh/kWp/év, havonta) számol – a földrajzi hely a Home Assistant beállításából, semmi nem megy ki külső szolgáltatáshoz.
  - Termelés óránként: napállás, tiszta égboltos besugárzás napi felhőzöttségi szorzóval, a panel síkjára vetítve (tájolás, dőlés, kelet–nyugat kiosztás), havonta a táblázatra hangolva.
  - Óránkénti mérleg: azonnali saját felhasználás, energiatároló (töltés a többletből, merítés a hiányra, 90 % körhatásfok, 90 % használható kapacitás), visszatáplálás (tiltható), vételezés.
  - Költség havi elszámolással: a rezsicsökkentett sáv (napi keret × napok) és a fölötti ár a Rezsikövető villanyfiókjából, ha van; a visszatáplálás átvételi áron (bruttó elszámolás).
  - Eredmény: éves megtakarítás, megtérülés (évi 0,5 % teljesítménycsökkenéssel, kamat és cserék nélkül), 20 éves mérleg, önellátás és saját felhasználás, havi grafikon, energiatároló-változatok (0/5/10/15 kWh) és méretek (2–10 kWp).
- 314 teszt.

## 1.4.1 – 2026-12-22

- **Javítás – Éves megtakarítás:** a gazdaságossági elemzés `ft` mezője eddig csak az ismert árú futások költségét adta össze, így ha a futások nagy részének nem volt ára (a régi, órás adatból visszatöltött futásoknak nincs), félrevezetően kicsi összeget mutatott (pl. 457 kWh mellett 3 Ft). Mostantól a teljes költség csak akkor szerepel, ha az energia legalább 95 %-ának ismert az ára; az ismert részt az új `ismert_ar_kwh` és `ismert_ar_ft` mező mutatja. A vezérlést nem érintette.

## 1.4.0 – 2026-12-22

Adaptív rendszer – a külső kódértékelés ütemtervének utolsó szakasza.

- **Tanulás az előrejelzési hibákból** (*Tanulás* beállítás, alapból be): az 1.2.0 óta gyűjtött óránkénti összevetésből (legalább 5 nap, 21 napra visszamenőleg) óránként korrigál. A napelem-előrejelzést, ahol rendszeresen túlbecsült, a tényleges arányra veszi le (a beállított óvatossági szorzó helyett; 0,3–1,0 között – emelni nem emel). A fogyasztási profilt, ahol a ház rendszeresen többet fogyasztott, arányosan megemeli (1,0–1,5 – csökkenteni nem csökkenti, a korlát szempontjából óvatos). Az összevetés a nyers előrejelzést és profilt rögzíti, így a korrekció nem méri vissza önmagát. Az *Állapot* szenzor `tanulas` jellemzője mutatja az óránkénti szorzókat.
- **Gazdaságossági elemzés:** idei, tavalyi, összes és az utolsó 12 hónap – kWh, Ft, elért átlagár, a napok súlyozott átlagára, megtakarítás Ft-ban és %-ban, az ütemező indította energia aránya, a tervezett és a tényleges költség. Új *Éves megtakarítás* szenzor (minden eszköz, eszközönkénti bontással); a `terv` szolgáltatás `gazdasagossag` része; a kártya (1.14.0) a tervezőben az *Idén* és a *Tanulás* sort mutatja.
- **Hosszú távú megőrzés:** a napló eszközönként 400 futást tart; ami kiesik, annak havi összesítése egy archívumba kerül, így az éves és az összes megtakarítás nem vész el.
- 291 egység- és 10 integrációs teszt; próba-HA-ban (2026.10) is kipróbálva, az egzakt összevetéssel együtt.

## 1.3.0 – 2026-12-22

Fejlett optimalizálás – a külső kódértékelés ütemtervének negyedik szakasza.

- **Kísérleti egzakt tervező (MILP, `motor/egzakt.py`):** vegyes egészértékű lineáris programként egyszerre tervez minden eszközt – fontossági szintenként a kimaradó energia, azon belül a költség, a napelem-többlet, az indítások és a késleltetés, a korlát és a fázisok mellett, szabályozható és nem megszakítható eszközzel is. A *Kísérleti egzakt összevetés* beállítással 15 percenként, háttérszálon (legfeljebb 10 mp) megtervezi ugyanazt, és az *Állapot* szenzor `egzakt` jellemzőjében összeveti a használt (heurisztikus) tervvel. **Nem vezérel.** A scipy csomagot igényli – csak bekapcsoláskor telepíti, a Home Assistant követelmény-kezelőjével. A kártya (1.13.0) a tervezőben mutatja.
- **Mit mutatott:** véletlen 10 eszközös, háromfázisú szimulációkban az egzakt terv 4–12 %-kal olcsóbb volt, és két esetben kevesebb igény maradt ki – az összevetés tehát valódi tartalékot mutat; hogy a vezérlésbe kerüljön-e, az élő adatok alapján dönthető el.
- **Rugalmasság** eszközönként (nagy / közepes / kicsi): a kevésbé rugalmas eszköz inkább előbb fut, ha a különbség kicsi (óránként 1 / 4 Ft/kWh-nyi előny a korábbinak).
- **Kevesebb kapcsolás:** *indításonkénti költség* eszközönként (alapból autó és energiatároló 5 Ft, bojler 2 Ft): a darabolható eszköz a negyedórákat az indítás költségével választja, így egy összefüggő futást választ sok apró helyett, ha a különbség kicsi; a most menő folytatása nem új indítás. A közös optimalizálás pontszáma is számol vele (a kiírt költség a valódi).
- **Orákulum-tesztek:** kis feladatokon teljes kereséssel ellenőrizve, hogy az egzakt tervező optimális, és a heurisztika sem jobb nála; véletlen helyzetekben, hogy az egzakt terv is betartja a korlátot, a fázisokat, a határidőt és a legkisebb teljesítményt. 283 egység- és 10 integrációs teszt.

## 1.2.0 – 2026-12-22

Prediktív energiagazdálkodás – a külső kódértékelés ütemtervének harmadik szakasza.

- **Előretekintő energiatároló-stratégia** (`motor/akku.py`): a tároló a következő 24 órát időrendben számolja – a tervezett hálózati töltésből és a várható napelem-többletből töltődik (a töltési teljesítménnyel és hatásfokkal, a kapacitásig), és a ház alapterhelését fedezi (a merítési teljesítménnyel és hatásfokkal). A merítést a legdrágább, megérő negyedórákra osztja úgy, hogy a töltöttség egyetlen későbbi negyedórában se essen a minimum alá. Így merít a délutáni napelem-töltés előtt is, ha a nap úgyis visszatölti; nem merít olyan negyedórában, amelyet a napelem fedez, vagy amikor a hálózatról tölt.
- **24 órás töltöttség-előrejelzés:** az *Energiatároló üzemmód* szenzor új jellemzői: `soc_elore` (óránként a várható töltöttség), `soc_min_24h`, `merites_kwh`, `merites_negyed`, `kuszob_ft`.
- **Előrejelzés és tény összevetése** (`motor/osszevetes.py`): óránként rögzíti az előrejelzett energiát – az óra kezdete előtt, befagyasztva, hogy az összevetés tisztességes legyen – és a ténylegesen mértet. Napelem: a nyers előrejelzés a *Napelem termelése* mérővel; alapterhelés: a profil a ház mért fogyasztásával (az ütemezett eszközök nélkül). Az *Állapot* szenzor `pv_pontossag` és `profil_pontossag` jellemzője: arány (tény / előrejelzés), torzítás, átlagos eltérés, 14 napra; 35 napot őriz. A Ház és rezsi kártya (1.12.0) a tervezőben mutatja.
- **Hétköznapi és hétvégi fogyasztási profil:** ahol elég adat van, a hétvégi negyedórákra a hétvégi napok profilját veszi (`alap_profil_hetvege`).
- 261 egységteszt.

## 1.1.0 – 2026-12-22

Architektúra és szabályozás – a külső kódértékelés ütemtervének második szakasza.

- **Általános teljesítményszabályozás:** nem csak az autótöltő szabályozható. Minden eszközhöz megadható egy *Teljesítmény-szabályozó* (number-entitás W, kW, A vagy % egységgel, pl. energiatároló töltési teljesítménye, fűtőpatron), és egy *Legkisebb teljesítmény*. Megszakítható eszköznél a korlát szerint kisebb teljesítménnyel is mehet; a szabályozó értékét lefelé kerekíti a lépésközre (a korlátot soha nem lépi át), és csak akkor állítja, ha legalább egy lépésközzel eltér (nem kapcsolgat apró változásokra). Az autónál a *Legkisebb teljesítmény* felülírja az 1,4 kW-ot (6 A).
- **Javítás:** háromfázisú háznál az egy fázisra kötött autótöltő áramát a ház fázisszámával osztotta (2,3 kW → 3 A → a minimum 6 A), most az eszköz fázisszámával (10 A).
- **Energiatároló:** külön *legnagyobb merítési teljesítmény* (az inverter korlátja: a tárolt energiát negyedóránként legfeljebb ennyivel osztja ki), külön *töltési* és *merítési hatásfok* (megadva mindkettőt, a szorzatuk a körhatásfok). A merítéskor a házba jutó energia a merítési hatásfokkal (alapból a körhatásfok négyzetgyökével) kevesebb – a gazdaságos merítés így pontosabb. A töltési igény a töltési hatásfokkal számol.
- **Egységes energiamérleg:** új *Energiamérleg* szenzor – állapota a hálózati teljesítmény (+ vétel / − betáplálás), jellemzői: napelem, energiatároló (+ töltés / − merítés), ház, ebből az ütemezett eszközök és az egyéb fogyasztás, önellátás %, és ha minden mérve van, az eltérés; ha egy tag hiányzik, a többiből számolja. Új, választható mérők: *Napelem termelése*, *Energiatároló teljesítménye* (előjel-választóval). A Ház és rezsi kártya (1.11.0) a tervezőben mutatja.
- **A koordinátor szétbontása (folytatás):** a mérők olvasása a `meres.py`-ba, a tüske-döntés és a fázismegosztás a `motor/korlat.py`-ba, az energiamérleg a `motor/merleg.py`-ba került; a koordinátor összehangol.
- 250 egységteszt, 9 integrációs teszt.

## 1.0.1 – 2026-12-22

Biztonsági és megbízhatósági javítás egy külső kódértékelés nyomán.

- **Fázisonkénti túlterhelés:** ha a házmérő is adott értéket, a terhelési arány csak az összesített terhelést nézte, a fázisokat nem (egy precedencia-hiba miatt). Így egy túlterhelt fázis (pl. 3 × 16 A-nél L1 18 A, összesen 34 A) „rendben” állapotot mutatott, és a tüsketűrés sem rá vonatkozott. Most a ház és minden fázis közül a legnagyobb arány számít. (Az eszközök tervezése eddig is fázisonként figyelte a korlátot – ez az *Állapot* szenzort, a túlterhelés-jelzést és a tüske kezelését érintette.)
- **Bemenetek ellenőrzése egy helyen** (`motor/ervenyes.py`): az árgörbe, az átvételi ár, a napelem-előrejelzés, a töltöttség, a bojler vízhőfoka, a statisztikák és minden beállításból vett szám. A „nan”, „inf” szövegből lett szám, a képtelen nagyságrend (pl. rossz mértékegység: 900 MW-os ház, 120 %-os töltöttség) nem számít; a negatív ár érvényes marad. Hibás beállítási értéknél az alapérték lép életbe kivétel helyett.
- **Árgörbe:** az értelmezhetetlen árú pont kimarad; ugyanarra a negyedórára érkező több pontból egy marad.
- **Napelem-előrejelzés:** az azonos időpontú pontok egyszer számítanak (átlag), a képtelen érték kimarad. Ha az előrejelzés lejárt (nincs pont a mostani időponttól előre), a szenzor 36 óránál régebben frissült vagy nem elérhető, az ütemező nélküle tervez, és az *Állapot* „figyelmeztetés” (`pv_elore` jellemző), egyszer naplóz.
- **Kétirányú árammérő:** az áram nagysága számít, az előjele nem.
- **Új tesztek:** ár- és bemenet-ellenőrzés, fázisvédelem, napelem-hibák, és tulajdonságalapú tesztek (hypothesis): 150 véletlen ár-, korlát- és eszközhelyzetben ellenőrzi, hogy a korlát és a fázisok sehol nem lépnek túl, a határidő után nincs futás, a nem megszakítható gép egyben fut, és a közös optimalizálás soha nem rosszabb a mohó tervnél. 229 egységteszt.
- A koordinátor szétbontásának első lépése: a terhelési arány a `motor/korlat.py`-ba került.

## 1.0.0 – 2026-12-22

Stabil kiadás – az ütemterv utolsó szakasza. A 0.5.4–0.9.0 biztonsági, optimalizálási, előrejelzési és elemzési fejlesztései után.

- **Migráció:** a beállítás-bejegyzés változata 1.2. Az 1.0 előtti bejegyzésnél az első induláskor a beállításokba kerülnek az azóta bejött mezők alapértékei (mérő elavulási ideje, tartalék, közös optimalizálás, fogyasztási profil, előrejelzés-szorzó; eszközönként fontosság, energiatárolónál körhatásfok és kopás) – a viselkedés nem változik, de az űrlap és a diagnosztika a tényleges értéket mutatja. Újabb (2.x) bejegyzést nem tölt be (visszalépés után sem ront el semmit).
- **Integrációs tesztek** valódi, tesztkörnyezeti Home Assistantban (`tests_ha/`, 9 teszt): beállítás és az összes entitás, árnyéküzem (nem kapcsol), a `terv` szolgáltatás, Vezérlés + Azonnal → valódi kapcsolás, a beállítások módosítása (újratöltéssel), új ütemező és új eszköz űrlapja, migráció, visszalépés elleni védelem, diagnosztika, eltávolítás.
- **Több Home Assistant-változat:** a GitHub-ellenőrzés az integrációs teszteket a legrégebbi támogatott (2025.9, Python 3.13) és a legújabb változattal (Python 3.14) is lefuttatja.
- **Dokumentáció:** entitások teljes listája, diagnosztika, frissítés 0.x-ről, tesztelés.

## 0.9.0 – 2026-12-22

Elemzés és diagnosztika – az ütemterv negyedik szakasza.

- **Megtakarítás:** minden új futásnál a naplóba kerül a futás napjának átlagára (ha a nap legalább fele ismert), ebből a megtakarítás: fogyasztás × napi átlagár − tényleges költség (negatív, ha drágább volt – pl. kézi indításnál a drága órában). A visszatöltött régi futásoknál nincs ár, ott nem számol.
- **Tervezett és tényleges költség:** az ütemező indította futásnál az indításkor tervezett költség is a naplóba kerül; a havi összesítés a kettőt egymás mellett mutatja.
- **Napi összesítés** (az utolsó 31 nap) a havi mellett; mindkettőben darab, kWh, Ft, megtakarítás. A `terv` válaszában `naponta`, a futásoknál `atlag_ar`, `terv_ft`, `megtakaritas_ft`; a válaszban az ütemező `allapot`-a is.
- **Új szenzorok:** eszközönként *Havi költség* (e havi futások ismert költsége; jellemzők: kWh, futások, megtakarítás, tervezett/tényleges, utolsó 7 nap), az ütemezőn *Havi megtakarítás* (összesen, eszközönkénti bontással). Mindkettő a hónap elején nulláról indul.
- **Ház és rezsi kártya 1.10.0:** a tervezőben az ütemező *Állapota* (és oka: elavult mérő, túlterhelés, kapcsolási hiba…), a *Közös optimalizálás* eredménye és a *Várható napelem-többlet*; az eszköz futásainál a megtakarítás és a tervezett költség, új *naponta* blokk, a havi sorokban megtakarítás és tervezett/tényleges.

## 0.8.0 – 2026-12-22

Napelemes és energiatárolós intelligencia – az ütemterv harmadik szakasza.

- **Fogyasztási profil** (új beállítás, alapból be): a házmérő elmúlt 14 napjának óránkénti statisztikájából napszakonként számolja a ház alapterhelését (óránként a felső negyedes érték: a korlát szempontjából óvatos). A jövő negyedóráiban ezzel foglal az állandó alapterhelés helyett; ahol nincs elég adat (legalább 3 nap), marad az állandó. Induláskor és 6 óránként frissül, a háttérben. Az Állapot szenzor `alap_profil` jellemzője mutatja.
- **Napelem-előrejelzés** (új, nem kötelező mező): Solcast (`detailedForecast`), Open-Meteo Solar Forecast / Forecast.Solar (`watts`) vagy általános `forecast` görbe. A várható többlet (termelés × óvatossági szorzó, alap 80 % − alapterhelés) a jövő negyedóráiban az átvételi áron számít, az eszközök sorban osztoznak rajta – a töltés, a bojler és az energiatároló töltése a várhatóan napos negyedórákra kerül (önfogyasztás). A Miért-sor írja: „ebből ~X kWh várhatóan napelemről”; az Állapot szenzor `pv_tobblet_kwh_24h` jellemzője a következő 24 óra várható többletét.
- **Gazdaságos energiatároló:** új eszközmezők *Körhatásfok* (alap 90 %) és *Kopás* (Ft/kWh, alap 20). Ismert töltöttségnél és kapacitásnál csak akkor merít, ha a mostani ár drágább, mint a legolcsóbb visszatöltés (a következő 24 óra legolcsóbb negyede, vagy a várható napelem-többlet az átvételi áron) ÷ körhatásfok + kopás; ha a tárolt energia nem elég minden drága negyedre, a legdrágábbakra tartogatja (a ház alapterhelése szerint). A hálózati töltés, a minimum-töltöttség és a mostani többlet elsőbbsége változatlan.

## 0.7.0 – 2026-12-22

Fejlettebb optimalizálás – az ütemterv második szakasza.

- **Fontosság:** új eszközmező (1–5, alap 3; 1 a legfontosabb). Ha nem fér el minden, a fontosabb kapja előbb a negyedórákat; a kevésbé fontos megtakarítása kedvéért sem marad ki a fontosabb igénye.
- **Sürgősség:** azonos fontosságnál nem a határidő ideje, hanem a tartalék dönt (a határidőig hátralévő negyedórák mínusz a szükségesek): a rövid határidejű, de kevés negyedórát kérő eszköz nem szorítja ki a hosszú töltést.
- **Közös optimalizálás** (új beállítás, alapból be): több sorrendet is kipróbál – határidő szerint, a nem megszakíthatók előre, a nagyobb igény előre, legfeljebb négy szabad eszköznél minden sorrendet –, aztán szomszédos cserékkel javít (összesen legfeljebb 60 tervezés), és azt választja, amelyben fontossági szintenként a legkevesebb igény marad ki, azon belül a legolcsóbb. Tipikus nyereség: a nem megszakítható gép megkapja az olcsó egybefüggő sávot, a töltő a szórt olcsó negyedórákat. Kikapcsolva a mohó sorrend marad. Az Azonnal és a nemrég bekapcsolt eszköz mindig elöl van.
- **Összevetés:** az Állapot szenzor `optimalizalas` jellemzője: mohó és választott költség, megtakarítás, kimaradó kWh mindkettőnél, a kipróbált sorrendek száma.
- A tervezés háttérszálon fut (nem lassítja a Home Assistantot).
- Szimulációs teszt: 10 eszköz, 3 fázis, véletlen árak – a közös terv sosem rosszabb a mohónál, a korlát és a fázisok egyetlen negyedórában sem lépnek túl.

## 0.6.0 – 2026-12-22

Megbízhatóság – az ütemterv első szakasza.

- **Árammérés:** új, nem kötelező mezők: *L1 (vagy a ház) árama*, *L2 / L3 fázis árama* (A vagy mA). A kismegszakító áramot figyel, ezért ha megvan, a fázis (egy fázisnál a ház) terhelését ebből veszi, a névleges 230 V-tal kW-ra váltva – rossz teljesítménytényezőjű terhelésnél (motor, tápegység) pontosabb, mint a teljesítmény. Egy fázisnál a mért teljesítmény és az áramból számolt közül a nagyobbat veszi. A megadott, de adatot nem adó árammérő ugyanúgy számít, mint a kiesett házmérő (korlátnál új eszközt nem indít).
- **Biztonsági tartalék:** a korlátot ennyi százalékkal kisebbnek veszi (0–30 %, alap 0).
- **Rövid túlterhelési csúcs:** ha a mért terhelés egy percre a korlát fölé ugrik, de legfeljebb 120 %-ra (vízforraló, mikró), az előző mérést veszi: a saját menő eszköz nem áll le egy tüske miatt, de ebben a percben újat nem indít. Ha a következő percben is tart, vagy 120 % fölötti, a valódi mérés számít, és a saját eszközök visszavesznek (a naplóba egyszer figyelmeztetést ír).
- **Állapot szenzor** (diagnosztikai): rendben / figyelmeztetés / hiba. Jellemzői: elavult mérők, „vak” mérők (korlátnál új indítást tiltók), tüske, túlterhelés és a terhelés aránya, árgörbe, sikertelen kapcsolások, kapcsolási hibák (idő, entitás, parancs, hibaüzenet).
- **Kapcsolási hibák egységesen:** a szolgáltatáshívás hibája eszközönként megmarad a következő sikeres parancsig (Miért szenzor `hiba` jellemző, Állapot szenzor).
- **Diagnosztika letöltése** az integráció menüjéből (beállítások, eszközök, állapot, terv).

## 0.5.4 – 2026-12-22

Biztonsági javítások egy külső kódértékelés nyomán, tesztekkel.

- **Ismeretlen kapcsolóállapot:** az `unknown` állapotú kapcsolóhoz a vezérlés nem nyúl (eddig csak az `unavailable`-t kerülte, az ismeretlen állapotú kapcsolóra kiadhatott be- vagy kikapcsoló parancsot). A tervezés és a Miért-sor közben is működik.
- **Hibás szám a mérésben:** a „nan”, „inf” állapotot nem veszi számnak (eddig bejuthatott a tervezőbe).
- **Elavult mérés:** a ház-, fázis-, napelem-többlet és vételmérőnél nézi, mikor jelentett utoljára. Ha a beállított időnél (új mező: *Mérő elavulási ideje*, alap 10 perc, 0 = ki) régebben, vagy nem ad számot, nem számol vele, és egyszer a naplóba írja (a visszatérését is). Ha korlát van beállítva, és a ház- vagy egy megadott fázismérő ilyen, **új eszközt nem indít**, amíg a mérés vissza nem jön; ami megy, megy tovább, a Miért-sor megmondja, melyik mérő hiányzik. Az elavult többletet nullának veszi. Változás: eddig a megadott, de adatot nem adó fázismérőnél csak az összesített korláttal számolt.
- **Árváltás a futás költségében:** ha két frissítés között negyedóra-határ (árváltás) van, a két szakasz a saját árával számít, nem az egész az újjal.
- A leírásba bekerült: a szoftveres korlát nem helyettesíti a kismegszakítót.

## 0.5.3 – 2026-12-21

- **Ház és rezsi kártya 1.9.2 – hitel, lízing külön a rezsitől.** A Rezsikövető 2.8.0 hitel/lízing fiókjainak törlesztője nem keveredik a rezsibe: a Számla csempén a rezsi várható összege és fizetendője a törlesztők nélkül, alatta külön sor „Hitel, lízing: … Ft/hó, fizetendő … · esedékesség”. A felugró ablakban három blokk: rezsi, hitel/lízing (havi törlesztő, fizetendő, lejárt), és együtt (a kettő összege). A fiókonkénti listában „havi törlesztő” és „következő törlesztő”. Hitelfiók nélkül a kártya változatlan.
- A szerződéstípusok között a hitel/lízing és a közös költség magyar nevével jelenik meg.

## 0.5.2 – 2026-12-19

- **Javítás:** a 0.5.1 a Home Assistant indulásakor nem töltötte vissza a korábbi futásokat („Task was destroyed but it is pending”, „is not the running loop”): az indulást figyelő függvény háttérszálon futott. Most az eseményhurokban indul; a visszatöltés az első indításkor lefut.

## 0.5.1 – 2026-12-19

- **Futásnapló:** minden futás felkerül eszközönként a naplóba – kezdet, vég, fogyasztás, legnagyobb teljesítmény, költség (ha volt árgörbe) és ki indította (az ütemező vagy kézzel / a gép saját időzítőjével). A Ház és rezsi kártya (1.9.1) az eszköz részleteinél a legutóbbi 10 futást és a havi összesítést mutatja, a csempén az utolsó futás idejét. A `terv` válaszában `naplo`, `havonta`, `utolso_futas`; a Miért szenzorban `utolso_futas`.
- **Visszatöltés:** a Teljesítmény-szenzor megadása után a korábbi futásokat a recorderből visszatölti – a részletes előzményből percre, a régebbi óránkénti statisztikából órára pontosan (legfeljebb 400 napra vissza; ezek költsége nem ismert). Szenzoronként egyszer; a háttérben fut, az indulást nem lassítja.
- A futás szünettűrése 10 helyett 15 perc (egy mosógép-programban 11 perces szünet is előfordult).

## 0.5.0 – 2026-12-19

- **Ütemezésen kívüli futás:** ha egy eszköz megy, de nem az ütemező indította (kézzel, a gép saját időzítőjével vagy árnyéküzemben), az ütemező követi: kezdés, mostani teljesítmény, eddigi fogyasztás és – a negyedórás árakon – költség. Megjelenik a Miért-sorban, a Miért szenzor `kulso` jellemzőjében és a `terv` válaszában; a Ház és rezsi kártya (1.9.0) az ütemezések között mutatja: csíkos sáv a grafikonon a kezdettől mostanáig (a grafikon ilyenkor legfeljebb 6 órával korábbról indul), sor a csempéken, és részletek az eszköznél.
- Új, nem kötelező eszközmező: **Teljesítmény-szenzor** (W vagy kW). 20 W fölött működőnek veszi; a 10 percnél rövidebb szünet (áztatás, szárítás) nem szakítja meg a futást. Nélküle a kapcsoló állapotából és a névleges teljesítményből becsül (mindig bekapcsolt konnektornál ezért add meg a szenzort).
- Az ütemező saját futása nem számít külsőnek; a tervezést és a kapcsolást ez nem változtatja meg.

## 0.4.7 – 2026-12-19

- Szóhasználat: a magyar felületen „házi akku” helyett **energiatároló** (Ház és rezsi kártya 1.8.3, eszköztípus, eszközmodell, „Energiatároló üzemmód” szenzor, Miért-sor, leírások). A belső kulcsok (`akku`, `akku_soc`) nem változtak, a meglévő beállítás változatlanul működik; az angol felület marad.

## 0.4.6 – 2026-12-18

Apróságok, tesztekkel.

- **Óraátállítás:** a tervező belül UTC-ben számol, helyi időt csak a kiírásnál és a napi határidőnél használ. Eddig az átállás éjszakáján a nem megszakítható futás egy órával korábban állhatott le, a minimális idő és a türelmi idő egy órán át „friss” maradhatott, a határidőig hátralévő negyedórák száma pedig egy órával eltérhetett. A régi mentett állapotot (helyi, időzóna nélküli idők) betöltéskor átalakítja. A szenzorok jellemzői (tervezett negyedórák, vége, határidő) helyi időt mutatnak.
- **Hibás időpont az árgörbében:** az értelmezhetetlen vagy hiányzó időpontú pontot kihagyja (eddig az egész frissítés elszállhatott); az időzóna nélküli időpontot helyinek veszi.
- **Azonos nevű eszközök:** az űrlap nem enged két azonos nevet (kis-nagybetű és szóköz nem számít), és a név eleji/végi szóközt levágja. A régről meglévő azonos nevek a `terv` válaszában „(2)” utótagot kapnak, nem írják felül egymást.
- **Eltávolítás:** az utolsó ütemező törlésekor a kártya Lovelace-erőforrása is törlődik, és az ütemező mentett eszközállapota is. Ha újraindítás nélkül újra felveszed, az erőforrás visszajön.
- A bojler eszközmodellje „Bojler (melegvíz)” (eddig „Átidőzíthető fogyasztó”); az Akku mód szenzor `arnyekuzem` jellemzője a Vezérlést követi; elavult leírások javítva.

## 0.4.5 – 2026-12-18

A nyitva maradt pontok, tesztekkel.

- **Sikertelen kikapcsolás:** ha a „ki” után a kapcsoló 2 percig bekapcsolva marad, legfeljebb háromszor újra kikapcsolja; utána feladja, kézi bekapcsolásnak veszi, és a napló szól. Ha közben a terv szerint úgyis mennie kell, visszaveszi.
- **Az Azonnal magától visszaáll**, ha az eszköz elérte a célt, vagy a nem megszakítható futás lement.
- **Bojler komfort-alsóhatár** (új, választható): ha a víz ez alá hűl, az ártól függetlenül azonnal fűt, amíg el nem éri.
- **Fázisonkénti korlát** (3 fázisnál, választható): a három fázis teljesítménymérőjével és eszközönként a fázissal (L1/L2/L3 vagy háromfázisú) fázisonként nézi a kismegszakítót. Az ismeretlen fázisú eszköz óvatosan a legterheltebb fázishoz igazodik. Mérők nélkül marad az összesített korlát.
- **Hálózati vételezés** (új, választható szenzor): ebből tudja, mennyit fedez a nap a menő eszközből akkor is, ha a mért többlet nulla – részleges napelem-fedezetnél sem kapcsol ki-be 5 percenként.
- Kártya 1.8.2: az új mezők (Fázis, Komfort-alsóhatár) az eszköz-űrlapon.

## 0.4.4 – 2026-12-18

Három javítás a 0.4.3 átnézése alapján.

- **Kézi kikapcsolás rögtön a bekapcsolás után:** a bekapcsoló parancs után az ütemező azonnal visszaolvassa a kapcsolót. Ha már bekapcsolva látszik, a későbbi „ki” kézi közbenyúlás (a határidőig nem nyúl hozzá) – eddig az első frissítésig sikertelen parancsnak vette, és néhány perc múlva újra bekapcsolta.
- **Napelem-többlet: nem kapcsol ki-be.** A többlet-szenzor a már menő eszköz fogyasztása után mutatja a többletet, ezért a bekapcsolt eszköz eddig „eltüntette” a saját többletét, és kikapcsolt. Most, amíg a mérő még mutat többletet, a menő eszköz a saját fogyasztását is többletként kapja vissza, és bent marad. Ha a mért többlet nullára esik (az eszköz többet vesz fel, mint amennyi a nap), továbbra is kikapcsol a minimális idő után – ilyenkor nem tudni, mennyit fedez a nap.
- **Halott kapcsoló:** a sikertelen bekapcsolásról eszközönként egyszer szól a napló, a következő sikeres bekapcsolásig nem ismétli (eddig 7 percenként, óránként kb. 9 figyelmeztetés). Az újrapróbálás és a Miért? szöveg változatlan.

## 0.4.3 – 2026-12-18

A valódi kapcsolás (Vezérlés) két hiányzó védelme, tesztekkel.

- **Minimális be- és kikapcsolási idő (5–5 perc):** a relé nem kapkod, például ingadozó napelem-többletnél. A tervező veszi figyelembe: a nemrég bekapcsolt eszköz a mostani negyedórát is megkapja (és elsőbbséget kap a keretből), a nemrég kikapcsolt még nem indul. **A korlát előbbre való:** ha a nemrég bekapcsolt eszköz nem fér bele, kikapcsol. Az Azonnal nem várja ki a kikapcsolt időt; a nem megszakítható futásra nem vonatkozik (az úgyis a végéig megy).
- **Türelmi idő a bekapcsolás után (2 perc):** amíg a kapcsoló vissza nem jelez, a „ki” állapot nem kézi közbenyúlás. Ha addig egyszer sem látszott bekapcsolva, a parancs sikertelen volt: nem közbenyúlás, a napló figyelmeztet, és a kikapcsolt idő után újra próbálja. Kézi közbenyúlás csak az, ha bekapcsolva látta, és utána kikapcsolták.
- A Miért? szöveg jelzi, ha a minimális idő vagy a visszajelzésre várás miatt nem vált.

## 0.4.2 – 2026-12-18

Javítások a 0.4.1 átnézése alapján.

- **Árgörbe nélkül** a határidős eszköz a határidő előtti utolsó szabad negyedórákban megy (eddig a legkorábbiakban). Így egy rövid árkiesés (újraindítás, a Rezsikövető frissítése) nem indít el azonnal mindent – a nem megszakítható gépet sem –, a határidő viszont meglesz.
- **Házmérő nélkül** a futó, nem megszakítható gép a mostani negyedórát is foglalja a korlátból (eddig csak a következőktől).
- **Külön töltőáramnál** bekapcsoláskor előbb az áramot állítja, utána kapcsol be (eddig fordítva: pár másodpercig a korábbi árammal tölthetett).
- CI: a koordinátor tesztjei is futnak (Home Assistant telepítve a tesztfutáshoz).

## 0.4.1 – 2026-12-18

Javítások a valódi kapcsoláshoz (Vezérlés). Átnézés alapján; minden pontra teszt.

- **Újraindítás és újratöltés után** kikapcsolja, amit ő kapcsolt be. Eddig az első frissítés még a Vezérlés kapcsoló visszaállása előtt futott, ezért elfelejtette, hogy ő kapcsolta be, és az eszköz bekapcsolva maradt. Újratöltéskor az állapotot azonnal menti (eddig a késleltetett mentés elveszhetett).
- **Töltőáram külön mezőben** (autó): a be/ki a Kapcsolóval megy, a korlát szerinti áramot a Töltőáram állítja. Eddig a „ki” csak a minimumra (tipikusan 6 A) állított, így az autó tovább töltött. Ha a Kapcsoló maga egy 0-nál nagyobb minimumú áram-entitás, az űrlap nem engedi, a meglévő beállításnál pedig figyelmeztet a naplóban.
- **Nincs hamis kézi közbenyúlás** a minimum áramon töltésnél: ilyenkor a kapcsolóállapot „nem tudni”.
- **A korlát számol a futó, nem megszakítható géppel**: a futása végéig foglalja a következő negyedórákat. A saját eszközöket a tervezett (nem a névleges) teljesítménnyel vonja le a házmérőből.
- **Árgörbe nélkül**: határidős eszköz egyenletes árral, a legkorábbi negyedórákban megy („határidő miatt, árgörbe nélkül”), hogy meglegyen. Ha nincs határidő, vagy nincs töltöttség-adat, nem kapcsol se be, se ki: ami megy, megy tovább (eddig kikapcsolta).
- A tervező nem oszt nullával, ha a mostani negyedórában nincs szabad teljesítmény és van napelem-többlet (eddig az egész frissítés elszállt).
- Kártya 1.8.1: az új Töltőáram mező a Vezérlés csoportban.

## 0.4.0 – 2026-12-18

Egy telepítés: az integráció hozza és betölti a **Ház és rezsi** irányítópult-kártyát.

- A kártya (`custom:haz-es-rezsi-kartya`, 1.8.0) az integráció `frontend/` mappájából töltődik be minden oldalon, és Lovelace-erőforrásként is felkerül (a mobilalkalmazás miatt); kézi fájlmásolás és erőforrás-felvétel nem kell. A mellékelt fotó: `/hu_energia_utemezo/haz.jpg`.
- **Tervező**: 24 órás idővonal negyedórás árral, eszközönkénti tervvel, határidővel és a korláttal; Azonnal és Vezérlés gomb eszközönként.
- **Eszköz felvétele és módosítása** a kártyából: az integráció saját űrlapja, a kártya stílusú mezőkkel (típuskártyák, léptetős számmezők, 24 órás idő, entitás-kereső). Csak rendszergazdának.
- Ha a kártyát korábban kézzel telepítetted (`/local/...` erőforrás), azt az erőforrást töröld.

## 0.3.0 – 2026-12-17

Melegvíz: új eszköztípus, a **bojler** (villanybojler vagy melegvizes hőszivattyú).

- Az igényt a víz hőmérsékletéből, a tartály térfogatából és a célhőfokból számolja (1 liter × 1 °C = 1,163 Wh, COP-pal osztva); hiszterézis: csak a cél − hiszterézis alatt kezd fűteni, de ha már fűt, a célig megy.
- **Heti legionella-ciklus** (bekapcsolható, alapból be): ha az elmúlt 7 napban a víz nem érte el a legionella-hőfokot (alap 65 °C), a következő ciklusban arra fűt. Az utolsó elérés ideje újraindítás után is megmarad.
- A fűtés a határidő előtti legolcsóbb negyedórákban vagy napelem-többletből megy, a kismegszakító-korláton belül; megszakítható.
- A Miért? szenzor a víz hőfokát és a legionella-ciklust is kiírja; a terv szolgáltatás és a Tervezett költség attribútumai: `homerseklet`, `cel_c`, `legionella_ciklus`.

## 0.2.0 – 2026-12-17

Valódi kapcsolás, eszközönként bekapcsolható – alapból továbbra is árnyéküzem.

- **Vezérlés** kapcsoló eszközönként (alapból ki). Bekapcsolva az ütemező a beállított kapcsolót a terv szerint kezeli: kapcsoló / input_boolean be-ki, töltőáram (number / input_number, A) a korlát szerinti árammal, nyomógomb (indítás).
- Hibabiztos: csak azt kapcsolja ki, amit ő kapcsolt be; ha kézzel kikapcsolják, a határidőig nem nyúl hozzá; nem elérhető eszközhöz és árgörbe nélkül nem nyúl.
- A nem megszakítható fogyasztó egyszer indul, a futás végéig megy, utána a ciklusban kész.
- Fix igénynél (töltöttség-szenzor nélkül) a ténylegesen leadott energia csökkenti a hátralévő igényt; az állapot újraindítás után megmarad.
- A saját, bekapcsolt eszközök teljesítményét a házmérőből levonja, így nem foglalja kétszer a korlátot.
- Javítás: az árgörbe változásakor az újratervezés a Home Assistant eseményhurkában indul (eddig hibát írt a naplóba).

## 0.1.0 – 2026-12-17

Első változat, árnyéküzemben (nem kapcsol).

- Tervező: legolcsóbb negyedórák a határidő előtt, összefüggő futás a nem megszakítható fogyasztóknak, kismegszakító-korlát (autótöltő árama visszaesik, legalább 6 A), napelem-többlet egyszeri kiosztása, Azonnal kényszer.
- Eszköztípusok alfiókként: autótöltő, házi akku, átidőzíthető fogyasztó.
- Entitások: Következő indulás, Tervezett költség, Miért?, Most menne, Azonnal, Akku üzemmód, Szabad teljesítmény.
- `hu_energia_utemezo.terv` szolgáltatás.
