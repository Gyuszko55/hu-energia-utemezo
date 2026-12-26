// 1.20.0: a klíma állapota a mért teljesítményből (sok klíma „idle”-t jelez, miközben alacsony fokozaton fűt). Kitalált adatok.
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const tarolt = {};
globalThis.HTMLElement = class {};
globalThis.customElements = { get: (n) => tarolt[n], define: (n, k) => { tarolt[n] = k; } };
globalThis.window = globalThis;
globalThis.console = { ...console, info() {} };
new Function(readFileSync(new URL("../../custom_components/hu_energia_utemezo/frontend/haz-es-rezsi-kartya.js", import.meta.url), "utf8"))();
const Kartya = tarolt["haz-es-rezsi-kartya"];

const kl = (state, action) => ({ entity_id: "climate.garazs", state, attributes: { hvac_action: action, current_temperature: 18.5 } });
const kartya = (states, c) => { const k = new Kartya(); k._c = c; k._hass = { states, user: {} }; return k; };
const W = (v, u = "W") => ({ state: String(v), attributes: { unit_of_measurement: u } });

// mérés: 291 W fűtés üzemmódban, a klíma szerint „idle” → fűt
let k = kartya({ "climate.garazs": kl("heat", "idle"), "sensor.klima_w": W(291) }, { klima: "climate.garazs", klima_teljesitmeny: "sensor.klima_w" });
assert.equal(k._klimaSzoveg(kl("heat", "idle")), "fűt (291 W)");
assert.equal(k._klimaMegy(kl("heat", "idle")), true);
// kW-ban is
k = kartya({ "sensor.klima_w": W(0.8, "kW") }, { klima_teljesitmeny: "sensor.klima_w" });
assert.equal(k._klimaSzoveg(kl("cool", "idle")), "hűt (800 W)");
// készenlét (20 W): nem fűt
k = kartya({ "sensor.klima_w": W(20) }, { klima_teljesitmeny: "sensor.klima_w" });
assert.equal(k._klimaSzoveg(kl("heat", "idle")), "fűtés be, most nem fűt");
assert.equal(k._klimaMegy(kl("heat", "idle")), false);
// kikapcsolva
assert.equal(k._klimaSzoveg(kl("off", "off")), "ki");
// mérés nélkül: a klíma jelzése, de fűtés üzemmódban az idle pontosabban
k = kartya({}, { klima: "climate.garazs" });
assert.equal(k._klimaSzoveg(kl("heat", "idle")), "fűtés be, a klíma szerint most nem fűt");
assert.equal(k._klimaSzoveg(kl("heat", "heating")), "fűt");
console.log("OK");
