# Változásnapló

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
