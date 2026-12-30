// 1.21.0: a Költségek oldal hónaplapozása (Rezsikövető 2.15.0 osszesites honap). Futtatás: node tests/js/honap_lapozas_1210.mjs
// (a pytest hívja). Minden adat kitalált.
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const tarolt = {};
globalThis.HTMLElement = class {};
globalThis.customElements = { get: (n) => tarolt[n], define: (n, k) => { tarolt[n] = k; } };
globalThis.window = globalThis;
globalThis.console = { ...console, info() {} };
new Function(readFileSync(new URL("../../custom_components/hu_energia_utemezo/frontend/haz-es-rezsi-kartya.js", import.meta.url), "utf8"))();
const Kartya = tarolt["haz-es-rezsi-kartya"];

const most = (() => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; })();
const fiok = (o) => ({ megszunt: false, lejart_ft: 0, fizetendo_ft: 3000, eddig_ft: 1000, varhato_ft: 2000, ...o });
const szla = (o) => ({ kelte: "2026-11-05", osszeg_ft: 10000, hatarido: "2026-11-20", fizetve: true, fizetve_datum: "2026-11-10", nincs_fizetendo: false, lejart: false, ...o });
const haz = (ho, fiokok) => ({ nev: "Minta", eddig_ft: 1, varhato_ft: 2, fizetendo_ft: 3000, lejart_ft: 0, honapok: { tol: "2026-01", ig: "2099-12" }, fiokok, _ho: ho });

const k = new Kartya(); k._c = {}; k._utem = null;
const hivasok = [];
k._hass = { states: {}, user: {}, callWS: async (m) => { hivasok.push(m.service_data); return { response: { haztartasok: [haz(m.service_data.honap, [
  fiok({ nev: "Gáz", kozmu: "gaz", targyho: { ho: m.service_data.honap, szamlak: [szla()], varhato_ft: 0 } }),
  fiok({ nev: "Régi", kozmu: "viz", megszunt: true, targyho: { ho: m.service_data.honap, szamlak: [szla({ osszeg_ft: 500 })], varhato_ft: 0 } })])] } }; } };
k._haz = haz(most, [fiok({ nev: "Gáz", kozmu: "gaz", targyho: { ho: most, szamlak: [], varhato_ft: 4000 } })]);
k._rajzol = () => {};
k._szimFokusz = () => false;

// mostani hónap: a mai adat, fizetendő sorral
let cs = k._penz()[0];
assert.ok(cs.sor.some((x) => /^Fizetendő/.test(x)), "mostani hónapban van fizetendő sor");
// balra húzás = következő, jobbra = előző hónap; a lapozott hónap adatát a honap paraméterrel kéri
k._honapLep(-1);
const elozo = k._hoPlusz(most, -1);
assert.equal(k._honap, elozo);
await new Promise((r) => setTimeout(r, 0));
assert.deepEqual(hivasok.at(-1), { honap: elozo });
cs = k._penz()[0];
assert.match(cs.sor[0], /10[\s ]?500 Ft$/, "a megszűnt fiók múlt havi számlája is benne van");
assert.ok(!cs.sor.some((x) => /^Fizetendő|Nincs fizetendő/.test(x)), "múlt hónapban nincs fizetendő sor");
const r = k._reszlet("szamla", {});
assert.ok(!r.some((x) => x.c === "Fizetendő"), "a felugróban sincs fizetendő");
assert.ok(r.some((x) => x.c === "Régi"));
// a többi csempe felugrója a mai adatból
assert.equal(k._hHo()._ho, elozo);
// vissza a mostanira
k._honapLep(1); assert.equal(k._honap, null); assert.equal(k._hHo(), k._haz);
// határok: a következő hónapnál tovább nem
k._haz.honapok = { tol: most, ig: k._hoPlusz(most, 1) };
k._honapLep(-1); assert.equal(k._honap, null, "a legelső hónapnál nem megy vissza");
k._honapLep(1); assert.equal(k._honap, k._hoPlusz(most, 1));
k._honapLep(1); assert.equal(k._honap, k._hoPlusz(most, 1), "a következő hónapnál tovább nem");
assert.equal(k._hoPlusz("2026-12", 1), "2027-01"); assert.equal(k._hoPlusz("2027-01", -1), "2026-12"); assert.equal(k._hoPlusz("2027-01", -13), "2025-12");
// régi Rezsikövető (honapok nélkül): nincs lapozó sáv
const regi = new Kartya(); regi._haz = { fiokok: [] }; assert.equal(regi._honapSav(), "");
assert.match(k._honapSav(), /várható/);
console.log("OK");
