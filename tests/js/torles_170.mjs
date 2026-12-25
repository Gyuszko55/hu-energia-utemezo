// 1.17.0: a tervezőben adminnak eszközönként „Törlés” gomb; megerősítés után a HA alfiók-törlését hívja.
// Futtatás: node tests/js/torles_170.mjs (a pytest hívja). Minden adat kitalált.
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

const utem = { eszkozok: { "Mosógép": { tipus: "fogyaszto", ok: "var" } }, korlat_kw: 7 };
const kartya = (admin) => {
  const k = new Kartya(); k._c = {}; k._haz = null; k._utem = utem; k._alok = { "Mosógép": "SUB1" }; k._utemEntry = "ENTRY1";
  k._hivasok = []; k._rajzol = () => {}; k._betolt = () => {};
  k._hass = { states: {}, entities: {}, devices: {}, user: { is_admin: admin },
    callWS: async (m) => { k._hivasok.push(m); return null; } };
  return k;
};
const gombok = (k) => k._reszlet("fogyasztas", {}).filter((r) => r.gombok).flatMap((r) => r.gombok);

// 1. adminnak van Törlés, nem adminnak nincs
const a = kartya(true);
const t = gombok(a).find((g) => g.torol);
assert.ok(t, "nincs Törlés gomb");
assert.equal(t.torol, "SUB1"); assert.equal(t.torolNev, "Mosógép");
assert.equal(gombok(kartya(false)).some((g) => g.torol), false, "nem adminnak is látszik");

// 2. megerősítő lap, cím, majd a törlés a HA alfiók-törlésével
a._torlesIndit("SUB1", "Mosógép");
assert.equal(a._urlapCim(), "Eszköz törlése");
assert.match(a._urlapHtml(), /Biztosan törlöd: Mosógép\?/);
assert.match(a._urlapHtml(), /data-torles-ok/);
assert.equal(a._hivasok.length, 0, "megerősítés előtt nem törölhet");
await a._torlesKuld();
assert.deepEqual(a._hivasok, [{ type: "config_entries/subentries/delete", entry_id: "ENTRY1", subentry_id: "SUB1" }]);
assert.equal(a._urlap.ok, true); assert.match(a._urlap.kesz, /Mosógép törölve/);
assert.equal(a._alok["Mosógép"], undefined);

// 3. hiba esetén a megerősítő lapon marad, hibaüzenettel
const b = kartya(true);
b._hass.callWS = async () => { throw new Error("Unauthorized"); };
b._torlesIndit("SUB1", "Mosógép");
await b._torlesKuld();
assert.ok(b._urlap.torles); assert.equal(b._urlap.kuld, false);
assert.match(b._urlapHtml(), /Nem sikerült törölni: Unauthorized/);
console.log("OK");
