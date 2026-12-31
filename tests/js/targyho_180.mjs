// 1.18.0: a Számla felugró fiókonkénti listája a tárgyhónap számlája szerint (Rezsikövető 2.10.3 targyho mezője).
// Futtatás: node tests/js/targyho_180.mjs (a pytest hívja). Minden adat kitalált.
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const tarolt = {};
globalThis.HTMLElement = class {};
globalThis.customElements = { get: (n) => tarolt[n], define: (n, k) => { tarolt[n] = k; } };
globalThis.window = globalThis;
globalThis.console = { ...console, info() {} };
new Function(readFileSync(new URL("../../custom_components/hu_energia_utemezo/frontend/haz-es-rezsi-kartya.js", import.meta.url), "utf8"))();
const Kartya = tarolt["haz-es-rezsi-kartya"];

const fiok = (o) => ({ megszunt: false, lejart_ft: 0, fizetendo_ft: 0, eddig_ft: 1000, varhato_ft: 2000, idoszak: ["2026-12-01", "2027-01-01"], ...o });
const th = (o) => ({ ho: "2026-12", szamlak: [], varhato_ft: 0, varhato_datum: null, elmaradt: false, ...o });
const szla = (o) => ({ kelte: "2026-12-05", osszeg_ft: 12000, hatarido: "2026-12-20", fizetve: false, fizetve_datum: null, nincs_fizetendo: false, lejart: false, ...o });
const haz = (fiokok) => ({ nev: "Minta", eddig_ft: 1, varhato_ft: 2, fizetendo_ft: 0, lejart_ft: 0, fiokok });
const sorok = (h) => { const k = new Kartya(); k._c = {}; k._hass = { states: {}, user: {} }; k._haz = h; k._utem = null; return k._reszlet("szamla", {}); };
const sor = (h, nev) => sorok(h).find((r) => r.c === nev);

const h = haz([
  fiok({ nev: "Gáz", kozmu: "gaz", targyho: th({ szamlak: [szla({ fizetve: true, fizetve_datum: "2026-12-12" })] }) }),
  fiok({ nev: "Villany", kozmu: "villany", targyho: th({ szamlak: [szla({ osszeg_ft: 9000, hatarido: "2026-12-29" })] }) }),
  fiok({ nev: "Víz", kozmu: "viz", targyho: th({ varhato_ft: 5500, varhato_datum: "2026-12-28" }) }),
  fiok({ nev: "Szemét", kozmu: "hulladek", kovetkezo_szamla: { datum: "2027-01-12", osszeg_ft: 5772 }, targyho: th({}) }),
  fiok({ nev: "Telefon", kozmu: "tavkozles", targyho: th({ szamlak: [szla({ osszeg_ft: 7000, lejart: true, hatarido: "2026-12-10" })] }) }),
]);
const r = sorok(h);
assert.ok(r.some((x) => x.fej === "Fiókonként · decemberi számla"), "fejléc");
// megérkezett és fizetett: normál összeg, zöld pipa
const g = sor(h, "Gáz"); assert.match(g.e, /^12[\s ]?000 Ft$/); assert.equal(g.pipa, true); assert.ok(!g.varhato); assert.match(g.al, /fizetve/);
// megérkezett, nem fizetett: dőlt narancs (1.21.1), határidővel, pipa nélkül
const v = sor(h, "Villany"); assert.match(v.e, /9[\s ]?000 Ft/); assert.equal(v.pipa, false); assert.equal(v.varhato, true); assert.match(v.al, /befizetendő · határidő/);
// még nem érkezett, de esedékes: narancs dőlt (varhato), ~ jellel
const w = sor(h, "Víz"); assert.equal(w.varhato, true); assert.match(w.e, /^~5[\s ]?500 Ft$/); assert.match(w.al, /még nem érkezett/);
// több hónapos ütem, nem ebben a hónapban: nincs összeg
const s = sor(h, "Szemét"); assert.equal(s.e, ""); assert.match(s.al, /ebben a hónapban nincs számla · következő számla/);
// lejárt: rossz jelölés
const t = sor(h, "Telefon"); assert.equal(t.rossz, true); assert.ok(!t.varhato); assert.match(t.al, /lejárt/);
// 1.18.1: a várható / eddig helyett a tárgyhónap összes számlája (számlázott + számolt, még nem érkezett)
const o = sorok(h).find((x) => x.c === "Decemberi számlák összesen");
assert.ok(o, "összesítő sor"); assert.match(o.e, /^33[\s ]?500 Ft$/);
assert.match(o.al, /számlázott 28[\s ]?000 Ft \(ebből fizetve 12[\s ]?000 Ft\) \+ számolt, még nem érkezett ~5[\s ]?500 Ft/);
assert.ok(!sorok(h).some((x) => x.c === "Várható ebben az időszakban" || x.c === "Eddig"), "a régi sorok eltűnnek");
// jóváíró (nincs fizetendő) számla 0-val számít
const jo = sorok(haz([fiok({ nev: "V", kozmu: "villany", targyho: th({ szamlak: [szla({ osszeg_ft: -9000, nincs_fizetendo: true })] }) }),
  fiok({ nev: "G", kozmu: "gaz", targyho: th({ varhato_ft: 1000 }) })])).find((x) => x.c === "Decemberi számlák összesen");
assert.match(jo.e, /^1[\s ]?000 Ft$/);
// 1.21.1: a mínuszos számla a fiók sorában is 0; a lezárt fiók végszámlája (nem „nincs fizetendő”) mínuszként számít
const mh = haz([fiok({ nev: "V", kozmu: "villany", targyho: th({ szamlak: [szla({ osszeg_ft: -9000, nincs_fizetendo: true })] }) }),
  fiok({ nev: "G", kozmu: "gaz", targyho: th({ szamlak: [szla({ osszeg_ft: -4000, fizetve: true })] }) }),
  fiok({ nev: "Z", kozmu: "viz", targyho: th({ szamlak: [szla({ osszeg_ft: 5000, fizetve: true })] }) })]);
assert.match(sor(mh, "V").e, /^0 Ft$/); assert.match(sor(mh, "V").al, /nincs fizetendő/); assert.ok(!sor(mh, "V").varhato);
assert.match(sor(mh, "G").e, /^[-−–]4[\s ]?000 Ft$/);
assert.match(sorok(mh).find((x) => x.c === "Decemberi számlák összesen").e, /^1[\s ]?000 Ft$/);
// régi Rezsikövető (targyho nélkül): a régi eddig / várható nézet
const regi = sorok(haz([fiok({ nev: "Gáz", kozmu: "gaz" })]));
assert.ok(regi.some((x) => x.fej === "Fiókonként · eddig / várható"));
// 1.18.2: a csempén is a tárgyhónap összege
const kk = new Kartya(); kk._c = {}; kk._hass = { states: {}, user: {} }; kk._haz = h; kk._utem = null;
const cs = kk._penz().find((x) => x.cim.startsWith("Számla"));
assert.match(cs.sor[0], /^Decemberben 33[\s ]?500 Ft$/); assert.match(cs.sor[1], /^számlázott 28[\s ]?000 Ft \+ még nem érkezett ~5[\s ]?500 Ft$/);
assert.equal(kk._honapBan("2027-01"), "januárban");
// 1.18.3: a Minden szerződéstípus felugróban is a tárgyhavi számla, a Számla felugró logikájával
const sz2 = kk._reszlet("szerzodes", {});
assert.ok(!sz2.some((x) => x.c === "Ebben az időszakban"), "a régi sor eltűnik");
const vz = sz2.filter((x) => x.c === "Decemberi számla");
assert.equal(vz.length, 5);
assert.equal(vz[0].pipa, true); assert.equal(vz[2].varhato, true); assert.equal(vz[3].e, "");
const regiSz = (() => { const k = new Kartya(); k._c = {}; k._hass = { states: {}, user: {} }; k._haz = haz([fiok({ nev: "Gáz", kozmu: "gaz" })]); k._utem = null; return k._reszlet("szerzodes", {}); })();
assert.ok(regiSz.some((x) => x.c === "Ebben az időszakban"));
console.log("OK");
