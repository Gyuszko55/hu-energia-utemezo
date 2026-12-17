# Energia-ütemező (Home Assistant)

Megtervezi, mikor töltsön az elektromos autó, mikor töltsön vagy merítsen a házi akku, és mikor induljon egy átidőzíthető fogyasztó (mosogatógép, szárító, bojler). Az árat a [Rezsikövető](https://github.com/Gyuszko55/ha-energia-elszamolas-hu) Árgörbe szenzorából veszi, a napelem-többletet a Rezsikövető Napelem-többlet szenzorából.

**Alapból árnyéküzemben fut:** tervez, megmutatja, mit tenne és miért, de **semmit nem kapcsol**. Eszközönként a **Vezérlés** kapcsolóval kapcsolható be a valódi kapcsolás (0.2): kapcsoló, input_boolean, töltőáram (A) vagy nyomógomb. Csak azt kapcsolja ki, amit ő kapcsolt be; kézi közbenyúlás után a határidőig nem nyúl az eszközhöz.

## Mit tud

- **Legolcsóbb negyedórák a határidő előtt.** A2/H/GEO-n a völgyidőszak, D-n a negyedórás ár szerint.
- **Kismegszakító-korlát.** Fázisok × amper × 230 V. A mostani negyedórában a ház mért teljesítményével számol, a jövőben a beállított alapterheléssel. Az autótöltő ilyenkor kisebb árammal tölt (legalább 6 A); a nem szabályozható fogyasztó vár.
- **Napelem-többlet.** Amit a többlet fedez, az átvételi áron számít, és egy negyedórában csak egyszer osztja ki.
- **Azonnal kapcsoló** eszközönként: most, a korlátig.
- **Miért?** szenzor magyar indoklással.

Sorrend minden percben: védelmi korlát → felhasználói kényszer (Azonnal, határidő) → napelem-többlet → legolcsóbb negyedórák → vár. A határidő mindig előbbre való, mint a megtakarítás.

## Eszköztípusok

| Típus | Igény | Megjegyzés |
|---|---|---|
| Autótöltő | (cél − SoC) × kapacitás ÷ 0,9, vagy fix kWh | darabolható, szabályozható áram |
| Házi akku | (cél − SoC) × kapacitás ÷ 0,95, vagy fix kWh | üzemmód: töltés / önfogyasztás / tartás |
| Átidőzíthető fogyasztó | fix kWh (egy futás) | alapból egyben fut |

## Entitások eszközönként

Következő indulás · Tervezett költség (átlagár, megtakarítás a mostani indításhoz képest, negyedórák) · Miért? · Most menne · Azonnal · Vezérlés · (akkunál) Akku üzemmód. Az ütemezőn: Szabad teljesítmény (ha van korlát és házmérő).

Szolgáltatás: `hu_energia_utemezo.terv` (csak válasz) – minden eszköz terve negyedórákkal.

## Feltétel

Rezsikövető 2.6.0+ (Árgörbe), napelemhez 2.7.0+ (Napelem-többlet).
