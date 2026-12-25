// 1.16.0: a Ház és rezsi kártya a 2.9.x (kategória nélküli) és a 2.10.0 (kategóriás) Rezsikövető-válasszal is ugyanazt
// a rezsi- és egyéb-összeget adja, kettős levonás nélkül. Futtatás: node tests/js/kategoria_160.mjs (a pytest hívja).
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const tarolt = {};
globalThis.HTMLElement = class {};
globalThis.customElements = { get: (n) => tarolt[n], define: (n, k) => { tarolt[n] = k; } };
globalThis.window = globalThis;
globalThis.console = { ...console, info() {} };
const kod = readFileSync(new URL("../../custom_components/hu_energia_utemezo/frontend/haz-es-rezsi-kartya.js", import.meta.url), "utf8");
new Function(kod)();
const Kartya = tarolt["haz-es-rezsi-kartya"];

const fiok = (o) => ({ megszunt: false, lejart_ft: 0, fizetendo_ft: 0, kovetkezo_szamla: null, idoszak: ["2026-12-01", "2027-01-01"], ...o });
const alap = () => [
  fiok({ nev: "Villany", kozmu: "villany", egyseg: "kWh", eddig_ft: 7000, varhato_ft: 16000, fizetendo_ft: 15000, hatarido: "2027-01-10" }),
  fiok({ nev: "Autólízing", kozmu: "hitel", egyseg: "db", varhato_ft: 98000, fizetendo_ft: 98000, hatarido: "2027-01-05" }),
];
// 2.9.x: a háztartás várható összege mindent tartalmaz, kategória nincs
const regi = { nev: "Minta", eddig_ft: 7000, varhato_ft: 114000, fizetendo_ft: 113000, lejart_ft: 0, kovetkezo_hatarido: "2027-01-05", fiokok: alap() };
// 2.10.0: a várható csak a rezsi, az egyéb külön; a fizetendő továbbra is minden fiók
const uj = { nev: "Minta", eddig_ft: 7000, varhato_ft: 16000, egyeb_eddig_ft: 0, egyeb_varhato_ft: 98000, egyeb_esedekes_ft: 98000,
  fizetendo_ft: 113000, lejart_ft: 0, kovetkezo_hatarido: "2027-01-05",
  fiokok: alap().map((f) => ({ ...f, kategoria: f.kozmu === "hitel" ? "egyeb" : "rezsi" })) };

const kartya = (h) => { const k = new Kartya(); k._c = {}; k._hass = { states: {}, user: {} }; k._haz = h; k._utem = null; return k; };
const bontas = (h) => kartya(h)._hitelBontas(h);
const szamla = (h) => JSON.stringify(kartya(h)._reszlet("szamla", {}));
const penz = (h) => JSON.stringify(kartya(h)._penz().filter((t) => t.cim.startsWith("Számla")));

// 1. villany + hitel: régi és új ugyanazt mutatja (rezsi 16 000, hitel 98 000, fizetendő külön és együtt)
const a = bontas(regi), b = bontas(uj);
assert.equal(a.rezsi.varhato_ft, 16000);
assert.equal(b.rezsi.varhato_ft, 16000, "kettős levonás");
assert.equal(b.hitel.varhato_ft, 98000);
for (const k of ["fizetendo_ft", "lejart_ft", "hatarido"]) assert.equal(b.rezsi[k], a.rezsi[k], k);
for (const k of ["varhato_ft", "havi_ft", "fizetendo_ft", "hatarido", "nev"]) assert.equal(b.hitel[k], a.hitel[k], k);
assert.equal(szamla(uj), szamla(regi));
assert.equal(penz(uj), penz(regi));
assert.match(szamla(uj), /Hitel, lízing/);

// 2. üzemanyag (és átkapcsolt fiók): a kategória szerint; régi Rezsikövetőben az üzemanyag a rezsiben maradt
const uzem = fiok({ nev: "Tankolás", kozmu: "uzemanyag", egyseg: "db", varhato_ft: 30000, fizetendo_ft: 0 });
const uj2 = { ...uj, egyeb_varhato_ft: 128000, fiokok: [...uj.fiokok, { ...uzem, kategoria: "egyeb" }] };
const c = bontas(uj2);
assert.equal(c.rezsi.varhato_ft, 16000);
assert.equal(c.hitel.varhato_ft, 128000);
assert.equal(c.hitel.nev, "Egyéb kiadások");
assert.match(szamla(uj2), /Egyéb kiadások/);
assert.match(szamla(uj2), /rezsi 16[\s .]?000 Ft \+ egyéb 128[\s .]?000 Ft/);
// a felhasználó rezsinek kapcsolta a hitelt: nincs egyéb blokk, a régi egyszerű nézet
const uj3 = { ...uj, varhato_ft: 114000, egyeb_varhato_ft: 0, fiokok: uj.fiokok.map((f) => ({ ...f, kategoria: "rezsi" })) };
assert.equal(bontas(uj3), null);

// 3. hitel nélkül: nincs bontás, a nézet ugyanaz régivel és újjal
const r0 = { ...regi, varhato_ft: 16000, fiokok: [alap()[0]] };
const u0 = { ...uj, egyeb_varhato_ft: null, egyeb_esedekes_ft: null, egyeb_eddig_ft: null, fiokok: [{ ...alap()[0], kategoria: "rezsi" }] };
assert.equal(bontas(r0), null);
assert.equal(bontas(u0), null);
assert.equal(szamla(u0), szamla(r0));
console.log("OK");
