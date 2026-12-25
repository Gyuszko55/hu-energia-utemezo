// 1.19.0: az előfizetéses (tételes) fiók tételei behúzott alsorokként a Számla és a Szerződés felugróban
// (Rezsikövető 2.11.1+ osszesites: fiókonként tetelek, havi_dij_ft, eves_dij_ft). Minden adat kitalált.
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const tarolt = {};
globalThis.HTMLElement = class {};
globalThis.customElements = { get: (n) => tarolt[n], define: (n, k) => { tarolt[n] = k; } };
globalThis.window = globalThis;
globalThis.console = { ...console, info() {} };
new Function(readFileSync(new URL("../../custom_components/hu_energia_utemezo/frontend/haz-es-rezsi-kartya.js", import.meta.url), "utf8"))();
const Kartya = tarolt["haz-es-rezsi-kartya"];

const tetel = (o) => ({ kulcs: "k", szolgaltato: "", gyakorisag: "havi", gyakorisag_honap: 1, nap: 5, honap: null, fizetesi_mod: "kartya",
  havi_ft: 0, eves_ft: 0, e_havi: true, esedekes_datum: "2026-12-05", kovetkezo_datum: "2027-01-05", sorszam: "T-k-2026-12",
  fizetve: false, fizetve_datum: null, fizetve_forras: null, lejart: false, ...o });
const tetelek = [
  tetel({ nev: "Biztosítás", osszeg_ft: 9000, gyakorisag: "negyedeves", fizetesi_mod: "atutalas", esedekes_datum: "2026-12-01", lejart: true, szolgaltato: "Minta Zrt." }),
  tetel({ nev: "Lakásbiztosítás", osszeg_ft: 52000, gyakorisag: "eves", e_havi: false, esedekes_datum: null, kovetkezo_datum: "2027-03-15", fizetesi_mod: "atutalas" }),
  tetel({ nev: "Mobil", osszeg_ft: 1500, nap: 28, fizetesi_mod: "atutalas", esedekes_datum: "2026-12-28" }),
  tetel({ nev: "Streaming", osszeg_ft: 4490, fizetve: true, fizetve_datum: "2026-12-05", fizetve_forras: "kartya" }),
];
const szla = (o) => ({ kelte: "2026-12-05", osszeg_ft: 1000, hatarido: "2026-12-05", fizetve: false, fizetve_datum: null, nincs_fizetendo: false, lejart: false, ...o });
const elof = { nev: "Előfizetések", kozmu: "elofizetes", kategoria: "egyeb", megszunt: false, egyseg: "db", eddig_ft: 0, varhato_ft: 14990,
  fizetendo_ft: 10500, lejart_ft: 9000, idoszak: ["2026-12-01", "2027-01-01"], kovetkezo_szamla: { datum: "2026-12-28", osszeg_ft: 1500 },
  tetelek, havi_dij_ft: 13323, eves_dij_ft: 159880,
  targyho: { ho: "2026-12", varhato_ft: 0, szamlak: [
    szla({ osszeg_ft: 9000, kelte: "2026-12-01", hatarido: "2026-12-01", lejart: true, nev: "Biztosítás" }),
    szla({ osszeg_ft: 1500, kelte: "2026-12-28", hatarido: "2026-12-28", nev: "Mobil" }),
    szla({ osszeg_ft: 4490, fizetve: true, fizetve_datum: "2026-12-05", nev: "Streaming" })] } };
const gaz = { nev: "Gáz", kozmu: "gaz", kategoria: "rezsi", megszunt: false, eddig_ft: 1, varhato_ft: 2, fizetendo_ft: 0, lejart_ft: 0,
  targyho: { ho: "2026-12", varhato_ft: 5000, szamlak: [] } };
const h = { nev: "Minta", eddig_ft: 1, varhato_ft: 2, egyeb_varhato_ft: 14990, fizetendo_ft: 10500, lejart_ft: 9000, fiokok: [gaz, elof] };
const kartya = () => { const k = new Kartya(); k._c = {}; k._hass = { states: {}, user: {} }; k._haz = h; k._utem = null; return k; };

// Számla felugró: a fiók sora, utána a tételek behúzva, ábécérendben
const r = kartya()._reszlet("szamla", {});
const i = r.findIndex((x) => x.c === "Előfizetések" && !x.behuz);
assert.ok(i > 0, "a fiók sora");
assert.match(r[i].al, /^3 tétel díja · lejárt/); assert.equal(r[i].rossz, true);
const al = r.slice(i + 1, i + 5);
assert.deepEqual(al.map((x) => x.c), ["Biztosítás", "Lakásbiztosítás", "Mobil", "Streaming"]);
assert.ok(al.every((x) => x.behuz), "behúzva");
assert.equal(al[0].rossz, true); assert.match(al[0].al, /^lejárt · esedékes/); assert.match(al[0].e, /^9[\s ]?000 Ft$/);
assert.equal(al[1].e, ""); assert.match(al[1].al, /^ebben a hónapban nincs · következő/);
assert.equal(al[2].varhato, true); assert.match(al[2].al, /^fizetendő · esedékes/);
assert.equal(al[3].pipa, true); assert.match(al[3].al, /^fizetve .* · automatikus$/); assert.ok(!al[3].varhato);
assert.ok(!r.some((x) => x.behuz && x.c === "Gáz"), "a mérős fióknak nincs alsora");
// kézi fizetés: nincs „automatikus”
const k2 = kartya(); k2._haz = { ...h, fiokok: [{ ...elof, tetelek: [tetel({ nev: "X", osszeg_ft: 100, fizetve: true, fizetve_datum: "2026-12-03", fizetve_forras: "kezi" })] }] };
assert.doesNotMatch(k2._reszlet("szamla", {}).find((x) => x.behuz).al, /automatikus/);

// Szerződés felugró: havi díj, tárgyhavi díj, tételenként a feltételek
const s = kartya()._reszlet("szerzodes", {});
assert.ok(s.some((x) => x.fej === "Előfizetések · előfizetések, biztosítások"));
const hd = s.find((x) => x.c === "Havi díj"); assert.match(hd.e, /^13[\s ]?323 Ft$/); assert.match(hd.al, /évente 159[\s ]?880 Ft · 4 tétel/);
assert.ok(s.some((x) => x.c === "Decemberi díj"));
const bz = s.find((x) => x.behuz && x.c === "Biztosítás");
assert.match(bz.al, /^9[\s ]?000 Ft negyedévente · átutalás · Minta Zrt\. · lejárt/);
assert.match(s.find((x) => x.behuz && x.c === "Lakásbiztosítás").al, /52[\s ]?000 Ft évente · átutalás · ebben a hónapban nincs/);
// tételes fióknál nincs „Ebben az időszakban” sor, a gáznál a tárgyhavi
assert.ok(!s.some((x) => x.c === "Ebben az időszakban"));

// régi Rezsikövető (tetelek nélkül): nincs alsor
const k3 = kartya(); k3._haz = { ...h, fiokok: [gaz, { ...elof, tetelek: undefined }] };
assert.ok(!k3._reszlet("szamla", {}).some((x) => x.behuz));
assert.ok(!k3._reszlet("szerzodes", {}).some((x) => x.c === "Havi díj"));

assert.equal(kartya()._tetelSorok(elof).length, 4);
console.log("OK");
