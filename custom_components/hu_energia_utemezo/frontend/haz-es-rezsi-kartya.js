/* Ház és rezsi kártya – custom:haz-es-rezsi-kartya (régi neve, ugyanez a kártya: custom:energia-kozpont-kartya)
 * Két oszlop (Működés / Költségek), oszloponként hat csempe; ami a háztartásban nincs meg, az halvány, és kiírja, miért.
 * Adat: a Rezsikövető `hu_rezsi.osszesites` és az Energia-ütemező `hu_energia_utemezo.terv` szolgáltatás (5 percenként),
 * valamint a beállított entitások állapota. Saját mérésből nem számol; átvett értékekből csak: W→kW átváltás,
 * D − mostani tarifa különbség, „Eddig” fix díjas fiókok nélkül (összeadás), fix díj neve az időszak hosszából.
 *
 * Minden beállítás elhagyható; a kártyaszerkesztőben (vizuális szerkesztő) is megadható.
 * Az Energia-ütemező integráció hozza és tölti be (0.4.0 óta): külön erőforrást nem kell felvenni.
 *
 * type: custom:haz-es-rezsi-kartya
 * haztartas: Otthon                      # a Rezsikövető háztartás neve (üresen az első)
 * napelem: sensor.x                      # napelem teljesítmény (W/kW) – üresen: halvány
 * akku_soc: sensor.x                     # energiatároló töltöttsége (%)
 * futes: climate.nappali                 # fűtés-termosztát: HC (summary_headline) vagy bármely climate; üresen az első fűtő termosztát
 * futes_koltseg: sensor.x_futes_koltsege_ma
 * futes_fogyasztas: sensor.x_futes_fogyasztasa
 * klima: climate.klima                   # második hőforrás (nem kötelező)
 * klima_teljesitmeny: sensor.x           # 1.20: a klíma mért teljesítménye – ebből látja, hogy megy-e (nem kötelező)
 * melegviz: Kombi kazán                  # szöveg, ha nincs külön melegvíz-kör
 * haz_teljesitmeny: sensor.haz_teljesitmeny_osszesen
 * szabad_teljesitmeny: sensor.energia_utemezo_szabad_teljesitmeny
 * tarifa_ajanlo: sensor.x_tarifa_ajanlo_12_honap
 * d_kulonbseg: sensor.x_d_arszabassal_kulonbseg_12_honap
 * argorbe: sensor.x_argorbe              # 1.3: a felugró ablak ár-grafikonjához (Rezsikövető Árgörbe, pontok)
 * kep: /hu_energia_utemezo/haz.jpg       # fotó a házrajz helyett (nem kötelező)
 * teljes: true                          # önálló dashboard (panel nézet): teljes magasság, középre igazítva
 */
const VERZIO = "1.21.1";
/* 1.20.0: klíma mért teljesítménye – sok klíma „idle”-t jelez, miközben alacsony fokozaton fűt */
/* 1.14.0: hosszú távú megtakarítás és tanulás (Energia-ütemező 1.4.0+) */
/* 1.13.0: kísérleti egzakt összevetés sora (Energia-ütemező 1.3.0+) */
/* 1.12.0: előrejelzés pontossága (Energia-ütemező 1.2.0+) */
/* 1.11.0: energiamérleg sor (Energia-ütemező 1.1.0+): hálózat, napelem, energiatároló, ház */
/* 1.10.0: megtakarítás a napi átlagárhoz képest (negatív: drágább volt) */
const ALLAPOT = { rendben: "rendben", figyelmeztetes: "figyelmeztetés", hiba: "hiba" };
const FRISSITES_MS = 5 * 60 * 1000;

const ft = (v) => (v === null || v === undefined || isNaN(v) ? "–" : Math.round(Number(v)).toLocaleString("hu-HU") + " Ft");
const szam = (v, t = 1) => (v === null || v === undefined || isNaN(v) ? "–" : Number(v).toLocaleString("hu-HU", { maximumFractionDigits: t, minimumFractionDigits: t }));
const ido = (s) => { if (!s) return "–"; const d = new Date(s); return isNaN(d) ? String(s) : d.toLocaleTimeString("hu-HU", { hour: "2-digit", minute: "2-digit" }); };
const nap = (s) => { if (!s) return "–"; const d = new Date(s); return isNaN(d) ? String(s) : d.toLocaleDateString("hu-HU", { month: "short", day: "numeric" }); };
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
/* 1.3: kis SVG-grafikonok a felugró ablakba */
const SZ = 520, MA = 130, BAL = 38, ALUL = 18;
const oraTxt = (ms) => new Date(ms).toLocaleTimeString("hu-HU", { hour: "2-digit", minute: "2-digit" });
function vonalGraf(sorok, { egys = "", hatar = null, tizedes = 1 } = {}) {
  const pts = sorok.flatMap((s) => s.pts);
  if (pts.length < 2) return "";
  const t0 = Math.min(...pts.map((p) => p.t)), t1 = Math.max(...pts.map((p) => p.t));
  let lo = Math.min(...pts.map((p) => p.v), hatar ?? Infinity), hi = Math.max(...pts.map((p) => p.v), hatar ?? -Infinity);
  if (hi - lo < 0.5) { hi += 0.25; lo -= 0.25; }
  const x = (t) => BAL + (t - t0) / Math.max(t1 - t0, 1) * (SZ - BAL - 6), y = (v) => 6 + (hi - v) / (hi - lo) * (MA - ALUL - 10);
  const ut = sorok.map((s) => {
    let d = s.pts.map((p, i) => i === 0 ? `M${x(p.t).toFixed(1)} ${y(p.v).toFixed(1)}`
      : s.lepcso ? `H${x(p.t).toFixed(1)}V${y(p.v).toFixed(1)}` : `L${x(p.t).toFixed(1)} ${y(p.v).toFixed(1)}`).join(" ");
    if (s.lepcso && s.pts.length) d += ` H${x(t1).toFixed(1)}`;
    return `<path d="${d}" fill="none" stroke="${s.szin}" stroke-width="${s.vastag || 2}" ${s.szagg ? 'stroke-dasharray="4 4"' : ""} stroke-linejoin="round"/>`;
  }).join("");
  const h = hatar !== null ? `<line x1="${BAL}" x2="${SZ - 6}" y1="${y(hatar)}" y2="${y(hatar)}" stroke="#ff8a65" stroke-dasharray="5 4"/><text x="${SZ - 8}" y="${y(hatar) + 13}" text-anchor="end" class="gt piros">korlát ${szam(hatar, tizedes)} ${egys}</text>` : "";
  return `<svg viewBox="0 0 ${SZ} ${MA}" class="graf">
    <line x1="${BAL}" x2="${SZ - 6}" y1="${y(hi)}" y2="${y(hi)}" class="racsv"/><line x1="${BAL}" x2="${SZ - 6}" y1="${y(lo)}" y2="${y(lo)}" class="racsv"/>
    <text x="${BAL - 4}" y="${y(hi) + 4}" text-anchor="end" class="gt">${szam(hi, tizedes)}</text><text x="${BAL - 4}" y="${y(lo) + 4}" text-anchor="end" class="gt">${szam(lo, tizedes)}</text>
    ${h}${ut}
    <text x="${BAL}" y="${MA - 3}" class="gt">${oraTxt(t0)}</text><text x="${SZ - 6}" y="${MA - 3}" text-anchor="end" class="gt">${oraTxt(t1)}</text></svg>`;
}
/* 1.6: tervező – 24 órás idővonal: felül a negyedórás ár, alatta eszközönként a tervezett futás (határidővel),
   alul az összes tervezett teljesítmény a kismegszakító-korláttal */
const TIPUS = { auto: "autótöltő", akku: "energiatároló", bojler: "bojler", fogyaszto: "fogyasztó" };
const TSZIN = { auto: "#2ee6e6", akku: "#8cff6b", bojler: "#ffb347", fogyaszto: "#b48cff" };
function negyedIdo(s, most) {
  const m = /^(\d\d)-(\d\d) (\d\d):(\d\d)$/.exec(s || ""); if (!m) return null;
  const n = new Date(most), d = new Date(n.getFullYear(), +m[1] - 1, +m[2], +m[3], +m[4]);
  if (d - n > 200 * 864e5) d.setFullYear(d.getFullYear() - 1); else if (n - d > 200 * 864e5) d.setFullYear(d.getFullYear() + 1);
  return d.getTime();
}
/* 1.9: ütemezésen kívüli futás egy sorban (csempe) */
const kulsoSor = (n, e) => `${n}: megy ${ido(e.kulso.kezdes)} óta${e.kulso.szunet ? " (szünetel)" : ", " + szam(e.kulso.kw, 2) + " kW"}, ${szam(e.kulso.kwh, 2)} kWh${e.kulso.koltseg_ft != null ? ", " + ft(e.kulso.koltseg_ft) : ""}`;
function tervezoGraf(arak, eszk, korlat, most) {
  const W = SZ, BT = 118, JT = 6, tm = Math.floor(most / 9e5) * 9e5, t1 = tm + 864e5, sz = W - BT - JT;
  /* 1.9: ütemezésen kívüli futás – a grafikon a kezdetétől mutat (legfeljebb 6 órával korábbról) */
  const kk = eszk.map(([, e]) => e.kulso ? new Date(e.kulso.kezdes).getTime() : NaN).filter((t) => !isNaN(t));
  const t0 = Math.max(Math.min(tm, ...kk.map((t) => Math.floor(t / 9e5) * 9e5)), tm - 216e5), NQ = Math.round((t1 - t0) / 9e5), qw = sz / NQ;
  const x = (t) => BT + (t - t0) / (t1 - t0) * sz;
  const vag = (s, n) => s.length > n ? s.slice(0, n - 1) + "…" : s;
  let o = "", y = 6;
  /* ár */
  const p = arak.filter((q) => q.v != null && q.t + 9e5 > t0 && q.t < t1);
  const AM = 58;
  if (p.length) {
    const lo = Math.min(...p.map((q) => q.v)), hi = Math.max(...p.map((q) => q.v)), egy = hi - lo < 0.01;
    const hh = (v) => egy ? AM * 0.45 : 6 + (v - lo) / (hi - lo) * (AM - 6);
    o += p.map((q) => { const h = hh(q.v); return `<rect x="${Math.max(x(q.t), BT).toFixed(1)}" y="${(y + AM - h).toFixed(1)}" width="${Math.max(qw - 0.8, 0.8).toFixed(1)}" height="${h.toFixed(1)}" rx="1" fill="${egy ? "#2ee6e6" : q.v - lo < (hi - lo) * 0.2 ? "#8cff6b" : q.v - lo > (hi - lo) * 0.8 ? "#ff8a65" : "#2ee6e6"}" opacity=".8"/>`; }).join("");
    o += `<text x="4" y="${y + 16}" class="tg fo">Ár</text><text x="4" y="${y + 34}" class="tg">${egy ? szam(hi, 1) : szam(lo, 0) + "–" + szam(hi, 0)}</text><text x="4" y="${y + 52}" class="tg">Ft/kWh</text>`;
  } else o += `<text x="4" y="${y + 20}" class="tg fo">Ár</text><text x="${BT}" y="${y + 26}" class="tg">nincs árgörbe (argorbe:)</text>`;
  y += AM + 10;
  /* eszközök */
  const SV = 28, ossz = new Array(NQ).fill(0);
  eszk.forEach(([n, e]) => {
    const szin = TSZIN[e.tipus] || "#2ee6e6";
    o += `<rect x="${BT}" y="${y}" width="${sz}" height="${SV - 4}" rx="3" class="sav"/><text x="4" y="${y + 17}" class="tg fo">${esc(vag(n, 11))}</text>`;
    (e.negyedek || []).forEach((q, i) => {
      const t = negyedIdo(q, most); if (t === null || t + 9e5 <= t0 || t >= t1) return;
      const k = Math.floor((t - t0) / 9e5); if (k >= 0 && k < NQ) ossz[k] += Number(e.kw_negyed?.[i] ?? 0) || 0;
      o += `<rect x="${Math.max(x(t), BT).toFixed(1)}" y="${y + 1}" width="${Math.max(qw - 0.6, 1).toFixed(1)}" height="${SV - 6}" rx="2" fill="${szin}"/>`;
    });
    if (e.kulso) { /* ütemezésen kívüli futás: csíkos sáv a kezdetétől mostanáig, felirattal */
      const kt = Math.max(new Date(e.kulso.kezdes).getTime(), t0), xa = x(kt), xb = Math.max(x(most), xa + 6);
      o += `<rect x="${xa.toFixed(1)}" y="${y + 1}" width="${(xb - xa).toFixed(1)}" height="${SV - 6}" rx="2" fill="url(#kulso)" stroke="${szin}" stroke-width="1.5"/>`;
      o += `<text x="${(xb + 5).toFixed(1)}" y="${y + 17}" class="tg kulso">kézi ${ido(e.kulso.kezdes)}-tól · ${e.kulso.szunet ? "szünetel" : szam(e.kulso.kw, 2) + " kW"} · ${szam(e.kulso.kwh, 2)} kWh</text>`;
      for (let t = Math.floor(kt / 9e5) * 9e5; t <= most; t += 9e5) { const k = Math.floor((t - t0) / 9e5); if (k >= 0 && k < NQ && !e.kulso.szunet) ossz[k] += Number(e.kulso.kw) || 0; }
    }
    const hd = e.hatarido ? new Date(e.hatarido).getTime() : null;
    if (hd && hd > t0 && hd <= t1) o += `<line x1="${x(hd).toFixed(1)}" x2="${x(hd).toFixed(1)}" y1="${y - 2}" y2="${y + SV - 2}" stroke="#ff8a65" stroke-width="2"/>`;
    y += SV;
  });
  if (!eszk.length) { o += `<text x="${BT}" y="${y + 12}" class="tg">nincs eszköz az ütemezőben</text>`; y += SV; }
  /* összes tervezett teljesítmény a korláttal */
  y += 4; const OM = 40, mx = Math.max(korlat || 0, ...ossz, 0.1);
  o += `<text x="4" y="${y + 17}" class="tg fo">Összesen</text><text x="4" y="${y + 35}" class="tg">kW</text>`;
  o += ossz.map((v, k) => v > 0 ? `<rect x="${(BT + k * qw).toFixed(1)}" y="${(y + OM - v / mx * OM).toFixed(1)}" width="${Math.max(qw - 0.6, 1).toFixed(1)}" height="${(v / mx * OM).toFixed(1)}" fill="#cfe9ff" opacity=".55"/>` : "").join("");
  if (korlat) o += `<line x1="${BT}" x2="${W - JT}" y1="${y}" y2="${y}" stroke="#ff8a65" stroke-dasharray="5 4"/><text x="${W - JT}" y="${y + 16}" text-anchor="end" class="tg piros">korlát ${szam(korlat, 1)} kW</text>`;
  o += `<line x1="${BT}" x2="${W - JT}" y1="${y + OM}" y2="${y + OM}" class="racsv"/>`;
  y += OM + 4;
  /* óra-rács és „most” */
  let racs = "";
  for (let t = Math.ceil(t0 / 108e5) * 108e5; t <= t1; t += 108e5) {
    racs += `<line x1="${x(t).toFixed(1)}" x2="${x(t).toFixed(1)}" y1="4" y2="${y}" class="racsv"/>` + (Math.abs(x(t) - x(most)) < 34 ? "" : `<text x="${x(t).toFixed(1)}" y="${y + 17}" text-anchor="middle" class="tg">${new Date(t).getHours()}h</text>`);
  }
  const xm = x(most).toFixed(1);
  const minta = `<defs><pattern id="kulso" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="rgba(255,255,255,.08)"/><rect width="4" height="8" fill="rgba(255,255,255,.45)"/></pattern></defs>`;
  return `<svg viewBox="0 0 ${W} ${y + 22}" class="graf">${minta}${racs}${o}<line x1="${xm}" x2="${xm}" y1="2" y2="${y}" stroke="#ffffff" stroke-width="1.5"/><text x="${xm}" y="${y + 17}" text-anchor="middle" class="tg fo">most</text></svg>`;
}
function oszlopGraf(pontok, most) {
  const p = pontok.filter((q) => q.v !== null && q.t + 15 * 60000 > most).slice(0, 96);
  if (p.length < 2) return "";
  const lo = Math.min(...p.map((q) => q.v)), hi = Math.max(...p.map((q) => q.v)), egyenl = hi - lo < 0.01;
  const w = (SZ - BAL - 6) / p.length, y = (v) => egyenl ? 40 : 8 + (hi - v) / (hi - lo) * (MA - ALUL - 30);
  const osz = p.map((q, i) => `<rect x="${(BAL + i * w + 0.5).toFixed(1)}" y="${y(q.v).toFixed(1)}" width="${Math.max(w - 1, 1).toFixed(1)}" height="${(MA - ALUL - y(q.v)).toFixed(1)}" rx="1" fill="${q.v - lo < 0.01 ? "#8cff6b" : q.v - hi > -0.01 ? "#ff8a65" : "#2ee6e6"}" opacity="${i === 0 ? 1 : 0.75}"/>`).join("");
  const cimke = [0, Math.floor(p.length / 2), p.length - 1].map((i) => `<text x="${BAL + i * w + (i === p.length - 1 ? w : 0)}" y="${MA - 3}" ${i === p.length - 1 ? 'text-anchor="end"' : ""} class="gt">${oraTxt(p[i].t)}</text>`).join("");
  return `<svg viewBox="0 0 ${SZ} ${MA}" class="graf">${osz}
    <text x="${BAL - 4}" y="${y(hi) + 8}" text-anchor="end" class="gt">${szam(hi, 0)}</text>${egyenl ? "" : `<text x="${BAL - 4}" y="${y(lo) + 2}" text-anchor="end" class="gt">${szam(lo, 0)}</text>`}${cimke}</svg>`;
}

const TARIFA = { "villany/a1": "A1", "villany/a2": "A2", "villany/d": "D", "villany/h": "H", "villany/geo": "GEO" };
const OK = { azonnal: "azonnal (kézzel kérve)", tobblet: "napelem-többletből", legolcsobb: "a legolcsóbb negyedórákban", hatarido: "határidő miatt", nem_fer: "nem fér bele a korlátba", nincs_ar: "nincs árgörbe", ar_nelkul: "határidő miatt, árgörbe nélkül", nincs_igeny: "nincs igény", nincs_soc: "nincs töltöttség-adat", fut: "fut" };
const HVAC = { heating: "fűt", idle: "nem fűt", off: "ki", cooling: "hűt", drying: "szárít", fan: "ventilátor" };
/* 1.4.1: ha a termosztát nem ad hvac_action-t, az üzemmódja (state) magyarul */
const MOD = { heat: "fűtés be", cool: "hűtés be", heat_cool: "fűtés-hűtés", auto: "automatikus", off: "ki", dry: "szárítás", fan_only: "ventilátor" };
const allapot = (s) => { const a = s.attributes; const t = HVAC[a.hvac_action] || MOD[s.state] || s.state; return t; };
/* 1.20.0: klíma – ha van mért teljesítmény, az dönt (sok klíma „idle”-t jelez, miközben alacsony fokozaton fűt);
   mérés nélkül fűtés üzemmódban az „idle” = „fűtés be, a klíma szerint most nem fűt” */
const KLIMA_KUSZOB_W = 50;
const MEGY = { heat: "fűt", cool: "hűt", dry: "szárít", fan_only: "ventilátor", heat_cool: "megy", auto: "megy" };
const klimaAllapot = (s, w) => {
  if (s.state === "off") return "ki";
  if (w !== null && w !== undefined) {
    if (w >= KLIMA_KUSZOB_W) return `${MEGY[s.state] || "megy"} (${Math.round(w)} W)`;
    return s.state === "heat" ? "fűtés be, most nem fűt" : s.state === "cool" ? "hűtés be, most nem hűt" : allapot(s);
  }
  if (s.attributes.hvac_action === "idle" && s.state === "heat") return "fűtés be, a klíma szerint most nem fűt";
  return allapot(s);
};
const nagy = (t) => t ? t[0].toUpperCase() + t.slice(1) : t;
const ARFORRAS = { kedvezmenyes: "rezsicsökkentett (fix)", piaci: "piaci (fix)", mvm: "MVM dinamikus", hupx: "HUPX tőzsdei", ora: "órás tarifa" };
const datum = (s) => { if (!s) return "–"; const d = new Date(s); return isNaN(d) ? String(s) : d.toLocaleDateString("hu-HU", { year: "numeric", month: "short", day: "numeric" }); };
const SZERK = {
  haztartas: ["Háztartás", "A Rezsikövető háztartás neve; üresen az első háztartás"],
  futes: ["Fűtés-termosztát", "Bármely termosztát; üresen az első fűtésre képes (HC Thermostat előnyben)"],
  klima: ["Klíma (második hőforrás)", "Nem kötelező"],
  klima_teljesitmeny: ["Klíma teljesítménye", "W vagy kW, pl. a klíma biztosítékának mérője – ebből látja, hogy fűt-e; nem kötelező"],
  futes_koltseg: ["Fűtés mai költsége (Ft)", "Pl. a HC Thermostat költség-szenzora; nem kötelező"],
  futes_fogyasztas: ["Fűtés fogyasztása", "Pl. a HC Thermostat fogyasztás-szenzora; nem kötelező"],
  melegviz: ["Melegvíz (szöveg)", "Ha nincs ütemezett bojler, pl. „Kombi kazán”"],
  haz_teljesitmeny: ["Ház teljesítménye most", "W vagy kW"],
  szabad_teljesitmeny: ["Szabad teljesítmény", "Az Energia-ütemező szabad teljesítmény szenzora"],
  napelem: ["Napelem teljesítménye", "W vagy kW; üresen a csempe halvány"],
  akku_soc: ["Energiatároló töltöttsége (%)", ""],
  tarifa_ajanlo: ["Tarifa-ajánló (12 hónap)", "Rezsikövető szenzor"],
  d_kulonbseg: ["D árszabással különbség", "Rezsikövető szenzor; a tarifa-ajánló híján"],
  argorbe: ["Árgörbe", "Rezsikövető árgörbe szenzor (a felugró ablak ár-grafikonjához)"],
  kep: ["Kép a házrajz helyett", "A mellékelt fotó: /hu_energia_utemezo/haz.jpg; üresen vonalas házrajz"],
  teljes: ["Teljes oldal", "Önálló vezérlőpulthoz (panel nézet): teljes magasság, középre igazítva"],
};
const TIKON = { auto: "mdi:car-electric", akku: "mdi:home-battery", fogyaszto: "mdi:washing-machine", bojler: "mdi:water-boiler",
  "3f": "mdi:sine-wave", l1: "mdi:numeric-1-circle-outline", l2: "mdi:numeric-2-circle-outline", l3: "mdi:numeric-3-circle-outline" };
const UCSOP = [["Alapadatok", ["nev", "tipus", "teljesitmeny_kw", "eszkoz_fazis", "hatarido", "darabolhato"]], ["Igény", ["soc_entitas", "kapacitas_kwh", "cel_soc", "min_soc", "igeny_kwh"]],
  ["Víz", ["homero", "liter", "cel_c", "komfort_c", "hiszterezis", "legionella", "legionella_c", "cop"]], ["Vezérlés", ["kapcsolo", "aram_entitas", "teljesitmeny_szenzor"]]];
const KOZMU = { villany: "villany", gaz: "gáz", viz: "víz", hulladek: "szemét", tavkozles: "távközlés", tavho: "távhő", csatorna: "csatorna", kozos: "közös költség", hitel: "hitel, lízing", uzemanyag: "üzemanyag", elofizetes: "előfizetések, biztosítások" };

/* 1.15.0: napelemes szimuláció (Energia-ütemező 1.5.0+) – havi oszlopok: fogyasztás, termelés, ebből saját */
const HONAP = ["jan", "febr", "márc", "ápr", "máj", "jún", "júl", "aug", "szept", "okt", "nov", "dec"];
function szimGraf(havonta) {
  const h = Array.from({ length: 12 }, () => ({ f: 0, t: 0, s: 0 }));
  (havonta || []).forEach((m) => { const x = h[m.honap - 1]; x.f += m.fogyasztas; x.t += m.termeles; x.s += m.sajat; });
  const max = Math.max(1, ...h.map((x) => Math.max(x.f, x.t)));
  const W = SZ, H = 150, B = 34, A = 18, cw = (W - B - 4) / 12, bw = cw / 3.6;
  const y = (v) => H - A - (v / max) * (H - A - 8);
  const lep = max > 600 ? 200 : max > 300 ? 100 : 50;
  let g = "";
  for (let v = 0; v <= max; v += lep) g += `<line class="racsv" x1="${B}" x2="${W}" y1="${y(v)}" y2="${y(v)}"/><text class="gt" x="${B - 4}" y="${y(v) + 3.5}" text-anchor="end">${v}</text>`;
  h.forEach((x, i) => {
    const x0 = B + i * cw + cw * 0.12;
    g += `<rect x="${x0}" y="${y(x.f)}" width="${bw}" height="${H - A - y(x.f)}" rx="2" fill="#7f95ad"/>`;
    g += `<rect x="${x0 + bw * 1.1}" y="${y(x.t)}" width="${bw}" height="${H - A - y(x.t)}" rx="2" fill="#ffcf4d"/>`;
    g += `<rect x="${x0 + bw * 2.2}" y="${y(x.s)}" width="${bw}" height="${H - A - y(x.s)}" rx="2" fill="#8cff6b"/>`;
    g += `<text class="gt" x="${B + i * cw + cw / 2}" y="${H - 4}" text-anchor="middle">${HONAP[i]}</text>`;
  });
  return `<svg class="graf" viewBox="0 0 ${W} ${H}" role="img" aria-label="Havi fogyasztás és napelemes termelés">${g}</svg>`;
}
const SZIM_IRANY = [["0", "Dél", "mdi:arrow-down-bold-circle-outline"], ["-45", "Délkelet", "mdi:arrow-bottom-right-bold-circle-outline"], ["45", "Délnyugat", "mdi:arrow-bottom-left-bold-circle-outline"],
  ["-90", "Kelet", "mdi:arrow-right-bold-circle-outline"], ["90", "Nyugat", "mdi:arrow-left-bold-circle-outline"], ["kn", "Kelet–nyugat", "mdi:arrow-left-right-bold-outline"]];
const SZIM_DOLES = [["10", "lapos (10°)"], ["20", "20°"], ["30", "30°"], ["45", "45°"]];
const SZIM_AKKU = [["0", "nincs"], ["5", "5 kWh"], ["10", "10 kWh"], ["15", "15 kWh"]];
const szazalek = (x) => (x == null ? "–" : `${Math.round(x * 100)} %`);
const evTxt = (m) => (m?.ev == null ? "25 éven túl" : `${szam(m.ev, 1)} év`);
const szimSzam = (v) => Number(v).toLocaleString("hu-HU", { maximumFractionDigits: 3 });
const eFt = (v) => (v == null ? "–" : `${Math.round(v / 1000).toLocaleString("hu-HU")} e Ft`);

class EnergiaKozpontKartya extends HTMLElement {
  setConfig(config) {
    this._c = config || {};
    this._fül = this._fül || "energia";
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    /* 1.5: a kártyaszerkesztőben minden változás azonnal látsszon */
    if (this._hass) { this._kulcs = null; if (config?.haztartas !== this._elozoHaz) this._betolt(); this._rajzol(); }
    this._elozoHaz = config?.haztartas;
  }

  /* 1.5: vizuális szerkesztő (HA beépített űrlapja) és kezdő beállítás */
  static getStubConfig() { return {}; }
  static getConfigForm() {
    const ent = (name, domain, extra = {}) => ({ name, selector: { entity: { filter: { domain, ...extra } } } });
    return {
      schema: [
        { name: "haztartas", selector: { text: {} } },
        { type: "expandable", name: "", flatten: true, title: "Fűtés és melegvíz", schema: [
          ent("futes", "climate"), ent("klima", "climate"), ent("klima_teljesitmeny", "sensor", { device_class: "power" }),
          ent("futes_koltseg", "sensor"), ent("futes_fogyasztas", "sensor"),
          { name: "melegviz", selector: { text: {} } } ] },
        { type: "expandable", name: "", flatten: true, title: "Áram és teljesítmény", schema: [
          ent("haz_teljesitmeny", "sensor", { device_class: "power" }), ent("szabad_teljesitmeny", "sensor"),
          ent("napelem", "sensor", { device_class: "power" }), ent("akku_soc", "sensor", { device_class: "battery" }) ] },
        { type: "expandable", name: "", flatten: true, title: "Tarifák (Rezsikövető)", schema: [
          ent("tarifa_ajanlo", "sensor"), ent("d_kulonbseg", "sensor"), ent("argorbe", "sensor") ] },
        { type: "expandable", name: "", flatten: true, title: "Megjelenés", schema: [
          { name: "kep", selector: { text: {} } }, { name: "teljes", selector: { boolean: {} } } ] },
      ],
      computeLabel: (x) => SZERK[x.name]?.[0],
      computeHelper: (x) => SZERK[x.name]?.[1],
    };
  }

  getCardSize() { return 12; }
  getGridOptions() { return { columns: "full", rows: "auto" }; }

  set hass(hass) {
    const elso = !this._hass;
    this._hass = hass;
    if (elso) {
      this._betolt();
      this._ido = setInterval(() => this._betolt(), FRISSITES_MS);
    }
    const kulcs = this._figyelt().map((e) => { const s = hass.states[e]; return s ? s.state + "|" + s.last_updated : "-"; }).join(";");
    if (kulcs !== this._kulcs && !this._urlap?.flow && !this._szimFokusz()) { this._kulcs = kulcs; this._rajzol(); }
  }

  connectedCallback() {
    if (!this._escF) { this._escF = (ev) => { if (ev.key === "Escape" && this._nyitott) { this._urlapMegse(true); this._nyitott = null; this._rajzol(); } }; }
    window.addEventListener("keydown", this._escF);
    if (!this._ro) {
      this._ro = new ResizeObserver(() => { const k = this.clientWidth < 620; if (k !== this._keskeny) { this._keskeny = k; this._rajzol(); } });
      this._ro.observe(this);
    }
  }

  disconnectedCallback() { clearInterval(this._ido); this._ido = null; this._hass = this._hass && null; this._ro?.disconnect(); this._ro = null; window.removeEventListener("keydown", this._escF); }

  _figyelt() {
    const c = this._c;
    return [this._futesId(), ...["napelem", "akku_soc", "futes_koltseg", "futes_fogyasztas", "klima", "klima_teljesitmeny", "haz_teljesitmeny", "szabad_teljesitmeny", "tarifa_ajanlo", "d_kulonbseg"]
      .map((k) => c[k]), ...this._utemKapcsolok()].filter(Boolean);
  }

  /* 1.6: a tervező az ütemezett eszközök csempéjén nyílik (autótöltésen csak, ha van autótöltő) */
  _tervezoKell(k, urlap = false) {
    const e = Object.values(this._utem?.eszkozok || {});
    if (urlap && this._utem && ["auto", "fogyasztas"].includes(k)) return true;
    return k === "auto" ? e.some((x) => x.tipus === "auto") : k === "fogyasztas" ? e.length > 0 : false;
  }
  /* 1.6: az ütemező kapcsolói (Azonnal, Vezérlés) eszközönként */
  _utemKapcsolok() { return Object.entries(this._hass?.entities || {}).filter(([e, x]) => x.platform === "hu_energia_utemezo" && e.startsWith("switch.")).map(([e]) => e); }
  _kapcsolok(nev) {
    const H = this._hass, out = {};
    const dev = Object.values(H.devices || {}).find((d) => d.name_by_user === nev || d.name === nev);
    for (const [eid, en] of Object.entries(H.entities || {})) {
      if (en.platform !== "hu_energia_utemezo" || !eid.startsWith("switch.")) continue;
      const fn = H.states[eid]?.attributes?.friendly_name || "";
      if (dev ? en.device_id !== dev.id : !fn.startsWith(nev)) continue;
      const k = en.translation_key || (/azonnal/i.test(eid) ? "azonnal" : /vezerles/i.test(eid) ? "vezerles" : null);
      if (k === "azonnal" || k === "vezerles") out[k] = eid;
    }
    return out;
  }
  /* 1.6: árgörbe-pontok a tervezőhöz: a beállított argorbe, ennek híján az első Rezsikövető árgörbe */
  _arPontok() {
    const S = this._hass.states;
    const a = (this._c.argorbe && S[this._c.argorbe]) || Object.values(S).find((s) => s.entity_id.startsWith("sensor.") && Array.isArray(s.attributes?.pontok) && s.entity_id.endsWith("_argorbe"));
    return (a?.attributes?.pontok || []).map((q) => ({ t: new Date(q.t).getTime(), v: q.ar == null ? null : Number(q.ar) }));
  }

  async _szolg(domain, service, service_data = {}) {
    try {
      const r = await this._hass.callWS({ type: "call_service", domain, service, service_data, return_response: true });
      return r?.response ?? null;
    } catch (e) { return null; }
  }

  async _betolt() {
    if (!this._hass) return;
    const [rezsi, utem] = await Promise.all([
      this._hass.services?.hu_rezsi?.osszesites ? this._szolg("hu_rezsi", "osszesites") : null,
      this._hass.services?.hu_energia_utemezo?.terv ? this._szolg("hu_energia_utemezo", "terv") : null,
    ]);
    const hh = (rezsi?.haztartasok || []);
    this._haz = hh.find((h) => h.nev === this._c.haztartas) || hh[0] || null;
    this._utem = utem?.utemezok ? Object.values(utem.utemezok)[0] : null;
    this._hazHo = {};  // 1.21.0: a lapozott hónapok adata frissítéskor újra kell
    if (this._honap) this._honapBetolt(this._honap);
    this._frissitve = new Date();
    if (this._utem && this._hass.user?.is_admin) this._alokBetolt();
    if (!this._urlap?.flow && !this._szimFokusz()) this._rajzol();
  }

  /* --- 1.7: eszköz felvétele / módosítása az Energia-ütemező saját űrlapjával (config subentry flow) ------------ */
  async _alokBetolt() {
    try {
      if (!this._utemEntry) this._utemEntry = (await this._hass.callApi("GET", "config/config_entries/entry?domain=hu_energia_utemezo"))?.[0]?.entry_id || null;
      if (!this._utemEntry) return;
      const l = await this._hass.callWS({ type: "config_entries/subentries/list", entry_id: this._utemEntry });
      this._alok = Object.fromEntries((l || []).filter((x) => x.subentry_type === "eszkoz").map((x) => [x.title, x.subentry_id]));
    } catch (e) { this._alok = this._alok || {}; }
  }
  async _urlapForditas() {
    if (this._ford) return;
    const H = this._hass, nyelv = H.language || "hu", ford = {};
    for (const category of ["config_subentries", "selector"]) {
      try { Object.assign(ford, (await H.callWS({ type: "frontend/get_translations", language: nyelv, category, integration: ["hu_energia_utemezo"] }))?.resources || {}); } catch (e) { /* címkék nélkül is megy */ }
    }
    this._ford = ford;
  }
  _f(kulcs, alap) { return this._ford?.[`component.hu_energia_utemezo.${kulcs}`] ?? alap; }
  async _urlapIndit(mod) {
    this._urlap = { tolt: true, mod }; this._rajzol();
    try {
      await Promise.all([this._urlapForditas(), this._utemEntry ? null : this._alokBetolt()]);
      if (!this._utemEntry) throw new Error("Nem találom az Energia-ütemező integrációt");
      const body = { handler: [this._utemEntry, "eszkoz"], show_advanced_options: false };
      if (mod) Object.assign(body, { source: "reconfigure", subentry_id: mod });
      this._urlapLepes(await this._hass.callApi("POST", "config/config_entries/subentries/flow", body), mod);
    } catch (e) { this._urlap = { hiba: e?.body?.message || e?.message || String(e) }; this._rajzol(); }
  }
  _urlapLepes(v, mod) {
    if (v.type === "form") {
      const data = {};
      (v.data_schema || []).forEach((x) => { const sv = x.description?.suggested_value; if (sv !== undefined && sv !== null) data[x.name] = sv; else if (x.default !== undefined) data[x.name] = x.default; });
      this._urlap = { flow: v.flow_id, lepes: v.step_id, schema: v.data_schema || [], data, hibak: v.errors || {}, hely: v.description_placeholders || {}, mod };
    } else {
      const ok = v.type === "create_entry" || v.reason === "reconfigure_successful";
      this._urlap = { kesz: ok ? (v.type === "create_entry" ? "Az eszköz felvéve." : "Elmentve.") : this._f(`config_subentries.eszkoz.abort.${v.reason}`, `Megszakítva: ${v.reason}`), ok };
      if (ok) { this._utemEntry = this._utemEntry; setTimeout(() => this._betolt(), 2500); }
    }
    this._rajzol();
  }
  async _urlapKuld() {
    const u = this._urlap; if (!u?.flow || u.kuld) return;
    const hianyzo = u.schema.filter((x) => x.required && (u.data[x.name] === undefined || u.data[x.name] === ""));
    if (hianyzo.length) { u.hibak = Object.fromEntries(hianyzo.map((x) => [x.name, "kotelezo"])); this._rajzol(); return; }
    const adat = Object.fromEntries(Object.entries(u.data).filter(([, v]) => v !== "" && v !== undefined && v !== null));
    u.kuld = true; this._rajzol();
    try { this._urlapLepes(await this._hass.callApi("POST", `config/config_entries/subentries/flow/${u.flow}`, adat), u.mod); }
    catch (e) { u.kuld = false; u.hiba = e?.body?.message || e?.message || String(e); this._rajzol(); }
  }
  /* 1.17.0: eszköz törlése – a HA saját alfiók-törlése (ugyanaz, mint a Beállítások → Energia-ütemező → ⋮ → Törlés) */
  _torlesIndit(id, nev) { this._urlap = { torles: { id, nev } }; this._rajzol(); }
  async _torlesKuld() {
    const u = this._urlap; if (!u?.torles || u.kuld) return;
    u.kuld = true; u.hiba = null; this._rajzol();
    try {
      await this._hass.callWS({ type: "config_entries/subentries/delete", entry_id: this._utemEntry, subentry_id: u.torles.id });
      if (this._alok) delete this._alok[u.torles.nev];
      this._urlap = { kesz: `${u.torles.nev} törölve.`, ok: true };
      setTimeout(() => this._betolt(), 2500);
    } catch (e) { u.kuld = false; u.hiba = `Nem sikerült törölni: ${e?.message || e?.body?.message || String(e)}`; }
    this._rajzol();
  }
  /* --- 1.21.0: hónaplapozás a Költségek oldalon (Rezsikövető 2.15.0+: hu_rezsi.osszesites honap) ------------------ */
  _mostHo() { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; }
  _hoPlusz(ho, n) { const [e, h] = ho.split("-").map(Number), m = h - 1 + n; return `${e + Math.floor(m / 12)}-${String(((m % 12) + 12) % 12 + 1).padStart(2, "0")}`; }
  /* a kiválasztott hónap háztartás-adata (a mostani hónapnál, vagy amíg tölt: a mai) */
  _hHo() { return (this._honap && this._hazHo?.[this._honap]) || this._haz; }
  _lapozhato() { return !!this._haz?.honapok; }
  _honapLep(n) {
    const hk = this._haz?.honapok; if (!hk) return;
    const most = this._mostHo(), uj = this._hoPlusz(this._honap || most, n);
    if (uj < hk.tol || uj > hk.ig) return;
    this._honap = uj === most ? null : uj;
    if (this._honap && !this._hazHo?.[uj]) this._honapBetolt(uj);
    this._rajzol();
  }
  async _honapBetolt(ho) {
    if (this._hoTolt === ho) return;
    this._hoTolt = ho;
    const r = await this._szolg("hu_rezsi", "osszesites", { honap: ho });
    if (this._hoTolt === ho) this._hoTolt = null;
    const hh = r?.haztartasok || [];
    const h = hh.find((x) => x.nev === this._haz?.nev) || hh[0];
    if (h) { this._hazHo = { ...(this._hazHo || {}), [ho]: h }; }
    if (this._honap === ho && !this._urlap?.flow && !this._szimFokusz()) this._rajzol();
  }
  _honapSav() {
    if (!this._lapozhato()) return "";
    const hk = this._haz.honapok, most = this._mostHo(), ho = this._honap || most;
    const d = new Date(`${ho}-01T12:00:00`), nev = `${d.getFullYear()}. ${d.toLocaleString("hu-HU", { month: "long" })}`;
    const tolt = this._honap && !this._hazHo?.[this._honap];
    const jel = !this._honap ? "ez a hónap" : ho > most ? "várható" : tolt ? "betöltés…" : "elmúlt hónap";
    return `<div class="honapsav" role="group" aria-label="Hónap">
      <button data-ho="-1" aria-label="Előző hónap" ${this._hoPlusz(ho, -1) < hk.tol ? "disabled" : ""}><ha-icon icon="mdi:chevron-left"></ha-icon></button>
      <button class="honev" data-ho="0" ${this._honap ? "" : "disabled"} title="${this._honap ? "Vissza a mostani hónapra" : ""}"><b>${esc(nev)}</b><small>${jel}</small></button>
      <button data-ho="1" aria-label="Következő hónap" ${this._hoPlusz(ho, 1) > hk.ig ? "disabled" : ""}><ha-icon icon="mdi:chevron-right"></ha-icon></button></div>`;
  }

  /* 1.18.1: a tárgyhónap összes számlája – számlázott (a nincs fizetendő, pl. jóváíró számla 0) + számolt, még nem érkezett */
  /* 1.21.1: a mínuszos számla nem számít; a lezárt fiók végszámlája (nem „nincs fizetendő”) mínuszként igen */
  _szOssz(x) { return x.nincs_fizetendo ? 0 : x.osszeg_ft || 0; }
  _targyhoOssz(lista, mi = null) {
    const vannak = lista.filter((f) => f.targyho !== undefined);
    if (!vannak.length) return null;
    let szamlazott = 0, fizetve = 0, varhato = 0;
    vannak.forEach((f) => { (f.targyho?.szamlak || []).forEach((x) => { const o = this._szOssz(x);
      szamlazott += o; if (x.fizetve) fizetve += o; }); varhato += f.targyho?.varhato_ft || 0; });
    const ho = this._honapNev(vannak.find((f) => f.targyho)?.targyho?.ho);
    return { c: `${ho[0].toUpperCase()}${ho.slice(1)} számlák${mi && mi !== "együtt" ? "" : " összesen"}`, e: ft(szamlazott + varhato), ossz: szamlazott + varhato, szamlazott, varhato, th_ho: vannak.find((f) => f.targyho)?.targyho?.ho,
      al: [`számlázott ${ft(szamlazott)}${fizetve ? ` (ebből fizetve ${ft(fizetve)})` : ""}`, varhato ? `számolt, még nem érkezett ~${ft(varhato)}` : null].filter(Boolean).join(" + ") };
  }
  /* 1.18.2: „decemberben”, „januárban” – a hónap neve -ban/-ben raggal */
  _honapBan(ho) {
    const d = ho ? new Date(`${ho}-01T12:00:00`) : new Date();
    return ["januárban", "februárban", "márciusban", "áprilisban", "májusban", "júniusban", "júliusban", "augusztusban",
      "szeptemberben", "októberben", "novemberben", "decemberben"][d.getMonth()];
  }
  /* 1.18.0: a tárgyhónap neve melléknévként („decemberi”) */
  _honapNev(ho) {
    const d = ho ? new Date(`${ho}-01T12:00:00`) : new Date();
    return `${d.toLocaleString("hu-HU", { month: "long" })}i`;
  }
  /* 1.18.0: egy fiók sora a tárgyhavi számla szerint */
  _targyhoSor(f) {
    const th = f.targyho, hitel = f.kozmu === "hitel", teteles = Array.isArray(f.tetelek);
    const kov = f.kovetkezo_szamla?.datum ? `${hitel ? "következő törlesztő" : teteles ? "következő díj" : "következő számla"} ${nap(f.kovetkezo_szamla.datum)}` : null;
    const eves = f.varhato_eves_egyenleg_ft ? `várható éves elszámolás ${f.varhato_eves_egyenleg_ft > 0 ? "+" : ""}${ft(f.varhato_eves_egyenleg_ft)}` : null;
    if (!th) return { c: f.nev, e: "", al: [kov, eves].filter(Boolean).join(" · ") || null };
    const sz = th.szamlak || [];
    if (sz.length) {
      const osszeg = sz.reduce((a, x) => a + this._szOssz(x), 0);
      const rendezve = sz.every((x) => x.fizetve || x.nincs_fizetendo), lejart = sz.some((x) => x.lejart);
      const fiz = sz.filter((x) => x.fizetve).map((x) => x.fizetve_datum).filter(Boolean).sort().pop();
      const nyitott = sz.filter((x) => !x.fizetve && !x.nincs_fizetendo);
      const hatarido = nyitott.map((x) => x.hatarido).filter(Boolean).sort()[0];
      const allapot = rendezve ? (sz.every((x) => x.nincs_fizetendo) ? "nincs fizetendő" : `fizetve${fiz ? " " + nap(fiz) : ""}`)
        : lejart ? `lejárt${hatarido ? " · határidő " + nap(hatarido) : ""}` : `befizetendő${hatarido ? " · határidő " + nap(hatarido) : ""}`;
      return { c: f.nev, e: ft(osszeg), pipa: rendezve, rossz: lejart, varhato: !rendezve && !lejart,
        al: [teteles ? `${sz.length} tétel díja` : `${sz.length > 1 ? sz.length + " számla, " : "számla "}${sz.map((x) => nap(x.kelte)).join(", ")}`, allapot,
          th.varhato_ft ? `még várható ~${ft(th.varhato_ft)}` : null, eves].filter(Boolean).join(" · ") };
    }
    if (th.varhato_ft) return { c: f.nev, e: `~${ft(th.varhato_ft)}`, varhato: true,
      al: [th.elmaradt ? "késik, még nem érkezett meg" : `esedékes, még nem érkezett${th.varhato_datum ? " · várható " + nap(th.varhato_datum) : ""}`, eves].filter(Boolean).join(" · ") };
    return { c: f.nev, e: "", al: [`ebben a hónapban nincs ${hitel ? "törlesztő" : teteles ? "díj" : "számla"}`, kov, eves].filter(Boolean).join(" · ") };
  }
  /* 1.19.0 (Rezsikövető 2.11.1+): az előfizetéses (tételes) fiók tételei behúzott alsorokként, a tárgyhavi logikával –
     e havi díj: összeg (fizetve zöld pipa, lejárt piros, fizetendő narancs dőlt); ha nem ebben a hónapban esedékes:
     összeg nélkül, a következő esedékességgel. feltetelek: a Szerződés felugróban a feltételek (összeg / gyakoriság,
     fizetési mód, szolgáltató) is. */
  _tetelSorok(f, feltetelek = false) {
    if (!Array.isArray(f.tetelek)) return [];
    const GY = { havi: "havonta", negyedeves: "negyedévente", feleves: "félévente", eves: "évente" };
    const FM = { kartya: "bankkártya", beszedes: "csoportos beszedés", atutalas: "átutalás" };
    return f.tetelek.map((t) => {
      const auto = t.fizetve_forras && t.fizetve_forras !== "kezi";
      const feltetel = feltetelek ? [`${ft(t.osszeg_ft)} ${GY[t.gyakorisag] || t.gyakorisag}`, FM[t.fizetesi_mod] || t.fizetesi_mod, t.szolgaltato || null] : [];
      if (!t.e_havi) return { c: t.nev, e: "", behuz: true,
        al: [...feltetel, `ebben a hónapban nincs${t.kovetkezo_datum ? " · következő " + nap(t.kovetkezo_datum) : ""}`].filter(Boolean).join(" · ") };
      const allapot = t.fizetve ? `fizetve${t.fizetve_datum ? " " + nap(t.fizetve_datum) : ""}${auto ? " · automatikus" : ""}`
        : t.lejart ? `lejárt · esedékes ${nap(t.esedekes_datum)}` : `fizetendő · esedékes ${nap(t.esedekes_datum)}`;
      return { c: t.nev, e: ft(t.osszeg_ft), behuz: true, pipa: t.fizetve, rossz: t.lejart, varhato: !t.fizetve && !t.lejart,
        al: [...feltetel, allapot].filter(Boolean).join(" · ") };
    });
  }
  _urlapMegse(csend) {
    const u = this._urlap; if (!u) return;
    if (u.flow) this._hass.callApi("DELETE", `config/config_entries/subentries/flow/${u.flow}`).catch(() => {});
    this._urlap = null;
    if (!csend) this._rajzol();
  }
  _urlapHtml() {
    const u = this._urlap;
    if (u.tolt) return `<div class="p-sor"><div class="p-c">Űrlap betöltése…</div></div>`;
    if (u.torles) return `<div class="p-sor"><div class="p-c">Biztosan törlöd: ${esc(u.torles.nev)}?<div class="p-al">Az ütemezése, a kapcsolói (Azonnal, Vezérlés) és a szenzorai megszűnnek. Magát a gépet nem kapcsolja ki és nem módosítja.</div></div></div>
      ${u.hiba ? `<div class="p-nincs">${esc(u.hiba)}</div>` : ""}
      <div class="p-gombok"><button class="kapcs" data-urlap-vissza><ha-icon icon="mdi:arrow-left"></ha-icon><span><b>Mégse</b></span></button>
        <button class="kapcs be" data-torles-ok ${u.kuld ? "disabled" : ""}><ha-icon icon="mdi:delete-outline"></ha-icon><span><b>${u.kuld ? "Törlés…" : "Törlés"}</b></span></button></div>`;
    if (u.hiba && !u.flow) return `<div class="p-sor"><div class="p-c">Nem sikerült megnyitni az űrlapot<div class="p-al">${esc(u.hiba)}</div></div></div>
      <div class="p-gombok"><button class="kapcs" data-urlap-vissza><ha-icon icon="mdi:arrow-left"></ha-icon><span><b>Vissza a tervhez</b></span></button></div>`;
    if (u.kesz) return `<div class="p-sor"><div class="p-c">${esc(u.kesz)}${u.ok ? '<div class="p-al">A terv pár másodperc múlva frissül.</div>' : ""}</div></div>
      <div class="p-gombok"><button class="kapcs be" data-urlap-vissza><ha-icon icon="mdi:check"></ha-icon><span><b>Vissza a tervhez</b></span></button></div>`;
    const lepes = `config_subentries.eszkoz.step.${u.lepes}`;
    let leiras = this._f(`${lepes}.description`, "");
    Object.entries(u.hely || {}).forEach(([k, v]) => { leiras = leiras.split(`{${k}}`).join(v); });
    return `${leiras ? `<div class="p-leiras">${esc(leiras)}</div>` : ""}
      ${u.hiba ? `<div class="p-nincs">${esc(u.hiba)}</div>` : ""}
      <div class="urlap-hely">${this._mezokHtml()}</div>
      <div class="p-gombok"><button class="kapcs" data-urlap-megse><ha-icon icon="mdi:close"></ha-icon><span><b>Mégse</b></span></button>
        <button class="kapcs be" data-urlap-kuld ${u.kuld ? "disabled" : ""}><ha-icon icon="${u.lepes === "user" ? "mdi:arrow-right" : "mdi:content-save-outline"}"></ha-icon><span><b>${u.kuld ? "Küldés…" : u.lepes === "user" ? "Tovább" : "Mentés"}</b></span></button></div>`;
  }
  _urlapCim() {
    const u = this._urlap; if (!u) return null;
    if (u.torles) return "Eszköz törlése";
    if (!u.lepes) return u.mod ? "Eszköz módosítása" : "Új ütemezett eszköz";
    let c = this._f(`config_subentries.eszkoz.step.${u.lepes}.title`, u.mod ? "Eszköz módosítása" : "Új ütemezett eszköz");
    Object.entries(u.hely || {}).forEach(([k, v]) => { c = c.split(`{${k}}`).join(v); });
    return u.mod && u.lepes === "user" ? "Eszköz módosítása" : c;
  }
  /* 1.8: saját beviteli mezők a flow sémájából (szöveg, típuskártyák, szám léptetővel, idő, kapcsoló, entitás-kereső) */
  _mezokHtml() {
    const u = this._urlap, lepes = `config_subentries.eszkoz.step.${u.lepes}`, S = this._hass.states;
    const mezo = (x) => {
      const n = x.name, tip = Object.keys(x.selector || { text: {} })[0], sel = x.selector?.[tip] || {}, v = u.data[n];
      const lab = esc(this._f(`${lepes}.data.${n}`, n)) + (x.required ? '<em>*</em>' : "");
      const sugo = this._f(`${lepes}.data_description.${n}`, "");
      const h = u.hibak?.[n] ? (u.hibak[n] === "kotelezo" ? "Kötelező kitölteni" : u.hibak[n] === "ido" ? "Óra:perc formában, pl. 7:00" : this._f(`config_subentries.eszkoz.error.${u.hibak[n]}`, u.hibak[n])) : "";
      const lab2 = `<div class="mz-c">${lab}</div>`, al = `${sugo ? `<div class="mz-s">${esc(sugo)}</div>` : ""}${h ? `<div class="mz-h">${esc(h)}</div>` : ""}`;
      if (tip === "select") return `<div class="mz teljes">${lab2}<div class="valaszto">${(sel.options || []).map((o) => { const ov = typeof o === "object" ? o.value : o;
        return `<button type="button" class="vl ${v === ov ? "be" : ""}" data-mezo="${n}" data-tip="select" data-ertek="${esc(ov)}"><ha-icon icon="${TIKON[ov] || "mdi:circle-outline"}"></ha-icon><span>${esc(sel.translation_key ? this._f(`selector.${sel.translation_key}.options.${ov}`, ov) : (o.label || ov))}</span></button>`; }).join("")}</div>${al}</div>`;
      if (tip === "boolean") return `<div class="mz teljes"><button type="button" class="kp-sor ${v ? "be" : ""}" data-mezo="${n}" data-tip="boolean" aria-pressed="${!!v}"><span class="mz-c">${lab}${sugo ? `<small>${esc(sugo)}</small>` : ""}</span><span class="csuszka"><i></i></span></button>${h ? `<div class="mz-h">${esc(h)}</div>` : ""}</div>`;
      if (tip === "number") return `<div class="mz">${lab2}<div class="mz-doboz szamlalo ${h ? "hibas" : ""}"><button type="button" class="lep" data-lep="-1" data-mezo="${n}" aria-label="kevesebb">−</button>
        <input class="mz-in szam" data-mezo="${n}" data-tip="number" inputmode="decimal" autocomplete="off" data-min="${sel.min ?? ""}" data-max="${sel.max ?? ""}" data-step="${sel.step ?? 1}" value="${v == null ? "" : esc(String(v).replace(".", ","))}" placeholder="–">
        ${sel.unit_of_measurement ? `<span class="egys">${esc(sel.unit_of_measurement)}</span>` : ""}<button type="button" class="lep" data-lep="1" data-mezo="${n}" aria-label="több">+</button></div>${al}</div>`;
      if (tip === "time") return `<div class="mz">${lab2}<div class="mz-doboz ${h ? "hibas" : ""}"><ha-icon icon="mdi:clock-outline"></ha-icon><input class="mz-in ido" data-mezo="${n}" data-tip="time" inputmode="numeric" maxlength="5" placeholder="óó:pp" autocomplete="off" value="${esc(String(v || "").slice(0, 5))}"></div>${al}</div>`;
      if (tip === "entity") { const s0 = v && S[v];
        return `<div class="mz teljes ent">${lab2}<div class="mz-doboz ${h ? "hibas" : ""}"><ha-icon icon="mdi:magnify"></ha-icon>
          <input class="mz-in" data-mezo="${n}" data-tip="entity" data-domain="${esc([].concat(sel.domain || []).join(","))}" autocomplete="off" placeholder="Keress névre vagy azonosítóra…" value="${esc(s0 ? s0.attributes.friendly_name || v : v || "")}">
          <button type="button" class="torol" data-torol="${n}" ${v ? "" : "hidden"} aria-label="törlés"><ha-icon icon="mdi:close-circle"></ha-icon></button></div>
          <div class="ent-lista" hidden></div><div class="mz-id">${v ? esc(v) + (s0 ? ` · ${esc(s0.state)} ${esc(s0.attributes.unit_of_measurement || "")}` : "") : ""}</div>${al}</div>`; }
      return `<div class="mz teljes">${lab2}<div class="mz-doboz ${h ? "hibas" : ""}"><input class="mz-in" data-mezo="${n}" data-tip="text" autocomplete="off" value="${esc(v ?? "")}"></div>${al}</div>`;
    };
    const sema = u.schema || [];
    if (sema.length <= 3) return `<div class="mz-racs">${sema.map(mezo).join("")}</div>`;
    const volt = new Set();
    const blokkok = UCSOP.map(([cim, nevek]) => { const m = sema.filter((x) => nevek.includes(x.name)); m.forEach((x) => volt.add(x.name)); return [cim, m]; });
    blokkok.push(["Egyéb", sema.filter((x) => !volt.has(x.name))]);
    return blokkok.filter(([, m]) => m.length).map(([cim, m]) => `<div class="mz-blokk"><div class="mz-fej">${esc(cim)}</div><div class="mz-racs">${m.map(mezo).join("")}</div></div>`).join("");
  }
  _urlapEsemenyek() {
    const u = this._urlap, R = this.shadowRoot; if (!u?.flow) return;
    const szam = (t) => { const v = parseFloat(String(t).replace(/\s/g, "").replace(",", ".")); return isNaN(v) ? undefined : v; };
    const hibaTorol = (n) => { if (u.hibak?.[n]) { delete u.hibak[n]; R.querySelector(`[data-mezo="${n}"]`)?.closest(".mz")?.querySelector(".mz-h")?.remove(); R.querySelector(`[data-mezo="${n}"]`)?.closest(".mz-doboz")?.classList.remove("hibas"); } };
    R.querySelectorAll('.urlap-hely [data-tip="text"]').forEach((el) => el.addEventListener("input", () => { u.data[el.dataset.mezo] = el.value; hibaTorol(el.dataset.mezo); }));
    R.querySelectorAll('.urlap-hely [data-tip="number"]').forEach((el) => {
      el.addEventListener("input", () => { u.data[el.dataset.mezo] = szam(el.value); hibaTorol(el.dataset.mezo); });
      el.addEventListener("blur", () => { const v = u.data[el.dataset.mezo]; el.value = v == null ? "" : String(v).replace(".", ","); });
    });
    R.querySelectorAll(".urlap-hely [data-lep]").forEach((b) => b.addEventListener("click", () => {
      const inp = b.parentElement.querySelector("input"), n = b.dataset.mezo, st = Number(inp.dataset.step) || 1;
      const mn = inp.dataset.min === "" ? -Infinity : Number(inp.dataset.min), mx = inp.dataset.max === "" ? Infinity : Number(inp.dataset.max);
      let v = u.data[n] ?? (Number(b.dataset.lep) > 0 ? mn - st : mx + st); if (!isFinite(v)) v = 0;
      v = Math.min(mx, Math.max(mn, Math.round((v + Number(b.dataset.lep) * st) / st) * st));
      v = Number(v.toFixed(3)); u.data[n] = v; inp.value = String(v).replace(".", ","); hibaTorol(n);
    }));
    R.querySelectorAll('.urlap-hely [data-tip="time"]').forEach((el) => {
      const ertelmez = () => { const m = /^(\d{1,2})(?:[:.\s]?(\d{2}))?$/.exec(el.value.trim()); if (!el.value.trim()) return null;
        if (!m || +m[1] > 23 || +(m[2] || 0) > 59) return undefined; return `${m[1].padStart(2, "0")}:${m[2] || "00"}`; };
      el.addEventListener("input", () => { const t = ertelmez(); if (t) { u.data[el.dataset.mezo] = `${t}:00`; hibaTorol(el.dataset.mezo); } });
      el.addEventListener("blur", () => { const t = ertelmez(), n = el.dataset.mezo;
        if (t === null) delete u.data[n]; else if (t) { el.value = t; u.data[n] = `${t}:00`; }
        else { u.hibak = { ...(u.hibak || {}), [n]: "ido" }; el.closest(".mz-doboz").classList.add("hibas"); el.value = String(u.data[n] || "").slice(0, 5); } });
    });
    R.querySelectorAll('.urlap-hely [data-tip="select"]').forEach((el) => el.addEventListener("click", () => {
      u.data[el.dataset.mezo] = el.dataset.ertek; hibaTorol(el.dataset.mezo);
      el.parentElement.querySelectorAll(".vl").forEach((x) => x.classList.toggle("be", x === el));
    }));
    R.querySelectorAll('.urlap-hely [data-tip="boolean"]').forEach((el) => el.addEventListener("click", () => {
      const v = !u.data[el.dataset.mezo]; u.data[el.dataset.mezo] = v; el.classList.toggle("be", v); el.setAttribute("aria-pressed", v);
    }));
    const norm = (t) => String(t || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    R.querySelectorAll('.urlap-hely [data-tip="entity"]').forEach((el) => {
      const mz = el.closest(".mz"), lista = mz.querySelector(".ent-lista"), n = el.dataset.mezo, dom = el.dataset.domain.split(",").filter(Boolean);
      const mutat = () => {
        const S = this._hass.states, sz = norm(el.value).split(/\s+/).filter(Boolean), kivalasztott = S[u.data[n]]?.attributes?.friendly_name;
        const keres = el.value === kivalasztott ? [] : sz;
        const t = Object.values(S).filter((s) => (!dom.length || dom.includes(s.entity_id.split(".")[0])) && keres.every((w) => norm(s.attributes.friendly_name).includes(w) || s.entity_id.includes(w)))
          .sort((a, b) => (a.attributes.friendly_name || a.entity_id).localeCompare(b.attributes.friendly_name || b.entity_id, "hu")).slice(0, 8);
        lista.innerHTML = t.length ? t.map((s) => `<div class="ent-el ${s.entity_id === u.data[n] ? "be" : ""}" data-eid="${esc(s.entity_id)}"><span>${esc(s.attributes.friendly_name || s.entity_id)}</span><small>${esc(s.entity_id)} · ${esc(s.state)} ${esc(s.attributes.unit_of_measurement || "")}</small></div>`).join("")
          : '<div class="ent-ures">Nincs találat</div>';
        lista.hidden = false;
        requestAnimationFrame(() => lista.scrollIntoView({ block: "nearest", behavior: "smooth" }));
        lista.querySelectorAll(".ent-el").forEach((x) => x.addEventListener("mousedown", (ev) => {
          ev.preventDefault(); const e = x.dataset.eid, s = this._hass.states[e];
          u.data[n] = e; el.value = s?.attributes?.friendly_name || e; lista.hidden = true; hibaTorol(n);
          mz.querySelector(".mz-id").textContent = `${e}${s ? ` · ${s.state} ${s.attributes.unit_of_measurement || ""}` : ""}`;
          mz.querySelector(".torol").hidden = false; el.blur();
        }));
      };
      el.addEventListener("focus", () => { el.select(); mutat(); });
      el.addEventListener("input", mutat);
      el.addEventListener("blur", () => setTimeout(() => { lista.hidden = true; const s = this._hass.states[u.data[n]]; el.value = u.data[n] ? (s?.attributes?.friendly_name || u.data[n]) : ""; }, 150));
      el.addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); lista.querySelector(".ent-el")?.dispatchEvent(new MouseEvent("mousedown")); } });
    });
    R.querySelectorAll(".urlap-hely [data-torol]").forEach((b) => b.addEventListener("click", () => {
      const n = b.dataset.torol, mz = b.closest(".mz"); delete u.data[n]; mz.querySelector("input").value = ""; mz.querySelector(".mz-id").textContent = ""; b.hidden = true;
    }));
    R.querySelector('.urlap-hely [data-tip="text"]')?.focus?.({ preventScroll: true });
  }


  /* --- 1.15.0: napelemes szimuláció („mi lenne, ha…”) az Energia-ütemező napelem_szimulacio szolgáltatásával ------ */
  _szimVan() { return !!this._hass?.services?.hu_energia_utemezo?.napelem_szimulacio; }
  _szimFokusz() { const a = this.shadowRoot?.activeElement; return !!(a && a.tagName === "INPUT" && a.closest?.(".szim")); }
  _szimAllapot() {
    if (!this._szim) {
      /* árak a Rezsikövető villanyfiókjából, ha van (rezsicsökkentett ár csak a keret alatt látszik: különben alapérték) */
      const f = (this._haz?.fiokok || []).find((x) => x.kozmu === "villany" && x.piaci_ar && !x.megszunt);
      const p = { kwp: 4, irany: "0", doles: "30", akku_kwh: "0", export: true, kwp_ar: 380000, akku_ar: 250000, tamogatas: 0, atveteli_ar: 5, inverter_ar_kwp: 75000, akku_csere_szazalek: 70, csere_ev: 12 };
      if (f) { p.piaci_ar = Number(f.piaci_ar); if (f.aktualis_ar && Number(f.aktualis_ar) < Number(f.piaci_ar)) p.rezsi_ar = Number(f.aktualis_ar); p.fiok = f.nev; }
      this._szim = { p, e: null, tolt: false, hiba: null, n: 0 };
    }
    return this._szim;
  }
  async _szimFuttat() {
    const z = this._szimAllapot(), p = z.p, n = ++z.n;
    const d = { kwp: p.kwp, doles: Number(p.doles), akku_kwh: Number(p.akku_kwh), kwp_ar: p.kwp_ar, akku_ar: p.akku_ar, tamogatas: p.tamogatas, atveteli_ar: p.atveteli_ar,
      inverter_ar_kwp: p.inverter_ar_kwp, akku_csere_szazalek: p.akku_csere_szazalek, csere_ev: p.csere_ev };
    if (p.irany === "kn") d.kelet_nyugat = true; else d.irany = Number(p.irany);
    if (!p.export) d.export_kw = 0;
    if (p.rezsi_ar) d.rezsi_ar = p.rezsi_ar;
    if (p.piaci_ar) d.piaci_ar = p.piaci_ar;
    z.tolt = true; z.hiba = null; this._rajzol();
    try {
      const r = await this._hass.callWS({ type: "call_service", domain: "hu_energia_utemezo", service: "napelem_szimulacio", service_data: d, return_response: true });
      if (n !== z.n) return; z.e = r?.response || null;
    } catch (e) { if (n !== z.n) return; z.hiba = e?.message || String(e); }
    z.tolt = false;
    if (this._nyitott === "napelem" && !this._szimFokusz()) this._rajzol();
  }
  _szimKesleltet() { clearTimeout(this._szimIdo); this._szimIdo = setTimeout(() => this._szimFuttat(), 350); }
  _szimHtml() {
    const z = this._szimAllapot(), p = z.p, e = z.e, r = e?.eredmeny, m = r?.megterules;
    const vl = (mezo, lista) => `<div class="valaszto szim-v">${lista.map(([v, t, ik]) => `<button type="button" class="vl ${String(p[mezo]) === v ? "be" : ""}" data-szim-v="${mezo}" data-ertek="${v}">${ik ? `<ha-icon icon="${ik}"></ha-icon>` : ""}<span>${esc(t)}</span></button>`).join("")}</div>`;
    const szamMezo = (mezo, cim, egys, lep, sugo) => `<div class="mz">${`<div class="mz-c">${esc(cim)}</div>`}<div class="mz-doboz szamlalo"><button type="button" class="lep" data-szim-lep="-1" data-mezo="${mezo}" data-step="${lep}" aria-label="kevesebb">−</button>
      <input class="mz-in szam" data-szim-n="${mezo}" inputmode="decimal" autocomplete="off" value="${esc(szimSzam(p[mezo]))}"><span class="egys">${esc(egys)}</span>
      <button type="button" class="lep" data-szim-lep="1" data-mezo="${mezo}" data-step="${lep}" aria-label="több">+</button></div>${sugo ? `<div class="mz-s">${esc(sugo)}</div>` : ""}</div>`;
    const doboz = (c, v, al, jo) => `<div class="sz-d ${jo ? "jo" : ""}"><div class="sz-c">${esc(c)}</div><div class="sz-v">${esc(v)}</div>${al ? `<div class="sz-al">${esc(al)}</div>` : ""}</div>`;
    let ki = `<div class="szim"><div class="p-leiras">Mi lenne, ha lenne napelem? A házmérő elmúlt egy évének óránkénti fogyasztásával és átlagos magyarországi napsütéssel számol – állítsd be, az eredmény azonnal frissül.</div>
      <div class="mz-blokk"><div class="mz-fej">Napelem</div><div class="mz-racs">${szamMezo("kwp", "Teljesítmény", "kWp", 0.5, "≈ 2,2 m² tető / 0,4 kWp panel")}
        <div class="mz teljes"><div class="mz-c">Tájolás</div>${vl("irany", SZIM_IRANY)}</div>
        <div class="mz teljes"><div class="mz-c">Dőlésszög</div>${vl("doles", SZIM_DOLES)}</div></div></div>
      <div class="mz-blokk"><div class="mz-fej">Energiatároló és hálózat</div><div class="mz-racs">
        <div class="mz teljes"><div class="mz-c">Energiatároló</div>${vl("akku_kwh", SZIM_AKKU)}</div>
        <div class="mz teljes"><button type="button" class="kp-sor ${p.export ? "be" : ""}" data-szim-b="export" aria-pressed="${p.export}"><span class="mz-c">Visszatáplálás a hálózatba<small>Ki: a többlet elvész (ahol a hálózat nem fogad be)</small></span><span class="csuszka"><i></i></span></button></div></div></div>
      <div class="mz-blokk"><div class="mz-fej">Költségek – becslés, írd át az árajánlat szerint</div><div class="mz-racs">
        ${szamMezo("kwp_ar", "Napelem ára", "Ft/kWp", 10000, "kivitelezéssel, inverterrel")}${szamMezo("akku_ar", "Energiatároló ára", "Ft/kWh", 10000)}
        ${szamMezo("tamogatas", "Támogatás", "Ft", 100000, "a beruházásból levonva")}${szamMezo("atveteli_ar", "Átvételi ár", "Ft/kWh", 0.5, "a visszatáplált energiáért (bruttó elszámolás)")}</div>
        <div class="mz-fej" style="margin-top:14px">Cserék a futamidő alatt</div><div class="mz-racs">
        ${szamMezo("csere_ev", "Csere gyakorisága", "év", 1, "inverter és tároló ennyi évente; 0 = nem számol cserével")}${szamMezo("inverter_ar_kwp", "Invertercsere ára", "Ft/kWp", 5000, "a csere évében")}
        ${szamMezo("akku_csere_szazalek", "Tárolócsere ára", "%", 5, "a mai tárolóár százalékában")}</div></div>`;
    if (z.hiba) ki += `<div class="p-nincs">A szimuláció nem sikerült: ${esc(z.hiba)}</div>`;
    if (!e) return ki + `<div class="p-graf ures">${z.tolt ? "Számolás… (az első egy-két másodperc)" : "Nincs eredmény"}</div></div>`;
    ki += `<div class="p-csop">Eredmény${z.tolt ? " · számolás…" : ""}</div><div class="sz-racs ${z.tolt ? "tolt" : ""}">
      ${doboz("Megtakarítás", `${eFt(r.megtakaritas_ft)}/év`, `most ${eFt(e.alap_koltseg_ft)}/év a villany`, true)}
      ${doboz("Megtérülés", evTxt(m), `beruházás ${eFt(m?.beruhazas)}${m?.csere_20 ? ` + cserék ${eFt(m.csere_20)}` : ""}`)}
      ${doboz("Éves termelés", `${szam(r.termeles_kwh, 0)} kWh`, `${szam(e.fajlagos_kwh_kwp, 0)} kWh/kWp`)}
      ${doboz("Önellátás", szazalek(r.onellatas), "a fogyasztásból napelemről")}
      ${doboz("Saját felhasználás", szazalek(r.onfogyasztas), "a termelésből a házban")}
      ${doboz("20 év mérlege", eFt(m?.egyenleg_20), m?.csere_20 ? "megtakarítás − beruházás − cserék" : "megtakarítás − beruházás", (m?.egyenleg_20 || 0) > 0)}</div>
      <div class="p-graf">${szimGraf(e.havonta)}<div class="p-jel"><span class="pt" style="background:#7f95ad"></span>fogyasztás <span class="pt" style="background:#ffcf4d"></span>termelés <span class="pt" style="background:#8cff6b"></span>ebből a házban (kWh/hó)</div></div>`;
    const sor = (c, v, al, jo) => `<div class="p-sor"><div class="p-c">${esc(c)}${al ? `<div class="p-al">${esc(al)}</div>` : ""}</div><div class="p-e ${jo ? "jo" : ""}">${esc(v)}</div></div>`;
    ki += `<div class="p-csop">Energiatároló-változatok (${szam(p.kwp, 1)} kWp)</div>` + e.akku_valtozatok.map((v) =>
      sor(v.akku_kwh ? `${szam(v.akku_kwh, 0)} kWh tároló` : "Tároló nélkül", `${eFt(v.megtakaritas_ft)}/év`, `önellátás ${szazalek(v.onellatas)} · megtérülés ${evTxt(v.megterules)}`, Number(p.akku_kwh) === v.akku_kwh)).join("");
    ki += `<div class="p-csop">Méretek (${Number(p.akku_kwh) ? p.akku_kwh + " kWh tárolóval" : "tároló nélkül"})</div>` + e.kwp_valtozatok.map((v) =>
      sor(`${szam(v.kwp, 1)} kWp`, `${eFt(v.megtakaritas_ft)}/év`, `${szam(v.termeles_kwh, 0)} kWh · önellátás ${szazalek(v.onellatas)} · megtérülés ${evTxt(v.megterules)}`, v.kwp === p.kwp)).join("");
    ki += `<div class="p-csop">Részletek (egy év)</div>` + [
      sor("Fogyasztás (házmérő)", `${szam(r.fogyasztas_kwh, 0)} kWh`, e.alap?.nev),
      sor("Napelemről, azonnal", `${szam(r.kozvetlen_kwh, 0)} kWh`),
      r.akkubol_kwh ? sor("Tárolóból", `${szam(r.akkubol_kwh, 0)} kWh`) : "",
      sor("Visszatáplálás", `${szam(r.export_kwh, 0)} kWh`, `${eFt(r.export_bevetel_ft)} átvételi áron`),
      r.elvesz_kwh ? sor("Elvesző többlet", `${szam(r.elvesz_kwh, 0)} kWh`, "visszatáplálás nélkül") : "",
      sor("Vételezés a hálózatból", `${szam(r.vetel_kwh, 0)} kWh`),
      sor("Villanyköltség napelemmel", `${eFt(r.koltseg_ft)}/év`, `most ${eFt(e.alap_koltseg_ft)}/év (alapdíj nélkül)`),
      ...(m?.cserek || []).map((c) => sor(`${nagy(c.mi)}csere a ${c.ev}. évben`, eFt(c.ft), c.ev > 20 ? "a 20 éves mérlegen túl" : null))].join("");
    const a = e.arak, al = e.alap || {};
    ki += `<div class="p-leiras">Feltevések: ${esc(datum(al.tol))} – ${esc(datum(al.ig))} óránkénti fogyasztás (${szam((al.lefedettseg || 0) * 100, 0)} % mért, a többi pótolva);
      átlagos magyarországi besugárzás (déli, 35°: ≈1275 kWh/kWp/év, évről évre ±10 %); havi elszámolás ${szam(a.napi_keret, 2)} kWh/nap rezsikerettel: ${szam(a.rezsi, 2)} Ft/kWh, fölötte ${szam(a.piaci, 2)} Ft/kWh${p.fiok ? ` (${esc(p.fiok)})` : ""};
      visszatáplálás ${szam(a.atveteli, 1)} Ft/kWh. ${a.csere_ev ? `A megtérülés az inverter${Number(p.akku_kwh) ? " és a tároló" : ""} ${a.csere_ev} évenkénti cseréjével számol (inverter ${szam(a.inverter_ar_kwp, 0)} Ft/kWp${Number(p.akku_kwh) ? `, tároló a mai ár ${szam(a.akku_csere_arany * 100, 0)} %-a` : ""}); ` : "Cserével nem számol; "}kamattal nem; évi 0,5 % teljesítménycsökkenéssel igen. A megtérülés az az idő, ahonnan az egyenleg már nem fordul mínuszba. Egy energiatároló a mostani rezsiárak mellett ritkán térül meg.</div></div>`;
    return ki;
  }
  _szimEsemenyek() {
    const R = this.shadowRoot, z = this._szim; if (!z || !R.querySelector(".szim")) return;
    const szamE = (t) => { const v = parseFloat(String(t).replace(/\s/g, "").replace(",", ".")); return isNaN(v) ? null : v; };
    const hatar = { kwp: [0.5, 50], kwp_ar: [0, 2e6], akku_ar: [0, 2e6], tamogatas: [0, 5e7], atveteli_ar: [0, 200], csere_ev: [0, 30], inverter_ar_kwp: [0, 1e6], akku_csere_szazalek: [0, 200] };
    const beall = (mezo, v) => { const [mn, mx] = hatar[mezo]; z.p[mezo] = Number(Math.min(mx, Math.max(mn, v)).toFixed(3)); this._szimKesleltet(); };
    R.querySelectorAll("[data-szim-v]").forEach((b) => b.addEventListener("click", () => {
      z.p[b.dataset.szimV] = b.dataset.ertek; b.parentElement.querySelectorAll(".vl").forEach((x) => x.classList.toggle("be", x === b)); this._szimKesleltet(); }));
    R.querySelectorAll("[data-szim-b]").forEach((b) => b.addEventListener("click", () => {
      const v = !z.p[b.dataset.szimB]; z.p[b.dataset.szimB] = v; b.classList.toggle("be", v); b.setAttribute("aria-pressed", v); this._szimKesleltet(); }));
    R.querySelectorAll("[data-szim-lep]").forEach((b) => b.addEventListener("click", () => {
      const n = b.dataset.mezo, st = Number(b.dataset.step); const v = Math.round((Number(z.p[n]) + Number(b.dataset.szimLep) * st) / st) * st;
      beall(n, v); b.parentElement.querySelector("input").value = szimSzam(z.p[n]); }));
    R.querySelectorAll("[data-szim-n]").forEach((el) => {
      const kesz = () => { const v = szamE(el.value); if (v !== null) beall(el.dataset.szimN, v); el.value = szimSzam(z.p[el.dataset.szimN]); };
      el.addEventListener("change", kesz);
      el.addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); el.blur(); } });
    });
  }

  /* 1.3: 24 órás előzmény a grafikonokhoz (felugró ablak nyitásakor, 5 percig gyorsítótárban) */
  async _elozmeny(entitasok) {
    const kell = entitasok.filter(Boolean);
    if (!kell.length) return;
    const kulcs = kell.join(","), most = Date.now();
    if (this._elo?.kulcs === kulcs && most - this._elo.ido < FRISSITES_MS) return;
    try {
      const r = await this._hass.callWS({ type: "history/history_during_period", start_time: new Date(most - 864e5).toISOString(),
        end_time: new Date(most).toISOString(), entity_ids: kell, minimal_response: false, no_attributes: false, significant_changes_only: false });
      this._elo = { kulcs, ido: most, adat: r };
    } catch (e) { this._elo = { kulcs, ido: most, adat: {} }; }
    if (this._nyitott) this._rajzol();
  }

  _sor(eid, fn) {
    return (this._elo?.adat?.[eid] || []).map((x) => ({ t: (x.lu ?? x.lc ?? 0) * 1000, v: fn(x) })).filter((p) => p.v !== null && !isNaN(p.v));
  }

  _st(k) { const e = this._c[k]; const s = e && this._hass.states[e]; return s && !["unavailable", "unknown"].includes(s.state) ? s : null; }
  /* 1.4: HC nélkül is – a fűtés-termosztát a beállított, ennek híján az első (nem rejtett) fűtő climate entitás */
  _futesId() {
    if (this._c.futes) return this._c.futes;
    const S = this._hass.states, E = this._hass.entities || {};
    const jo = Object.keys(S).filter((e) => e.startsWith("climate.") && e !== this._c.klima && !E[e]?.hidden
      && (S[e].attributes.hvac_modes || []).includes("heat") && !["unavailable", "unknown"].includes(S[e].state));
    return jo.find((e) => E[e]?.platform === "hc_thermostat") || jo.sort()[0] || null;
  }
  _futesSt() { const e = this._futesId(); const s = e && this._hass.states[e]; return s && !["unavailable", "unknown"].includes(s.state) ? s : null; }
  _hc(s) { return !!s && (this._hass.entities?.[s.entity_id]?.platform === "hc_thermostat" || s.attributes.summary_headline != null); }
  _gaz() { return (this._haz?.fiokok || []).find((f) => f.kozmu === "gaz" && !f.megszunt) || null; }
  _num(k) { const s = this._st(k); if (!s) return null; const v = parseFloat(s.state); return isNaN(v) ? null : v; }
  /* 1.3.2: a D-tarifás többletköltség egy forrásból – a tarifa-ajánló (gördülő 12 hónap, D − mostani), ennek híján a
     d_kulonbseg szenzor; így a Dinamikus és a Tarifa-összevetés csempe ugyanazt mutatja */
  _dKul() {
    const a = this._st("tarifa_ajanlo")?.attributes;
    if (a?.tarifak && a.tarifak["villany/d"] != null && a.tarifak[a.jelenlegi] != null)
      return { d: Math.round(a.tarifak["villany/d"] - a.tarifak[a.jelenlegi]), ent: this._c.tarifa_ajanlo };
    return { d: this._num("d_kulonbseg"), ent: this._c.d_kulonbseg };
  }

  /* 1.3.4: fix díjas fiók (szemétszállítás, távközlés): nincs mennyiség, se egységár */
  _fix(f) { return f.egyseg === "db" && !f.eddig_mennyiseg && !f.varhato_mennyiseg && !f.aktualis_ar; }

  /* 1.9.2: a hitel/lízing fiókok (Rezsikövető 2.8.0) törlesztője nem rezsi – külön mutatjuk. A háztartás várható
     összegéből a hitelfiók része a „Rezsi várható összesen” szenzor fiókonkénti bontásából (ennek híján a fiók várható
     összege) jön le; a fizetendő, a lejárt és a határidő fiókonként. Hitelfiók nélkül null.
     1.16.0: a Rezsikövető 2.10.0-tól a fiókok „kategoria” kulcsot kapnak (rezsi | egyeb), és a háztartás „varhato_ft”-je
     eleve csak a rezsi, az egyéb kiadás külön „egyeb_varhato_ft”. Ilyenkor nem vonunk le (különben kétszer jönne le), és
     a szétválasztás a kategória szerint megy (az üzemanyagkártya és a felhasználó által átkapcsolt fiók is jó helyre
     kerül). Régebbi Rezsikövetőnél (nincs kategória) a korábbi kivonás marad. A fizetendő mindig minden fiókot tartalmaz. */
  _hitelBontas(h) {
    const uj = "egyeb_varhato_ft" in (h || {}) || (h?.fiokok || []).some((f) => f.kategoria);
    const egyeb = (f) => (uj ? f.kategoria === "egyeb" : f.kozmu === "hitel");
    const hk = (h?.fiokok || []).filter((f) => egyeb(f) && !f.megszunt);
    if (!hk.length) return null;
    const sz = uj ? null : Object.values(this._hass?.states || {}).find((s) => s.entity_id.startsWith("sensor.") && s.entity_id.endsWith("_rezsi_varhato_osszesen")
      && s.attributes?.fiokok && (s.attributes.friendly_name || "").startsWith(h.nev));
    const resz = (f) => Number(sz?.attributes.fiokok[f.nev] ?? f.varhato_ft) || 0;
    const ossz = (fn) => hk.reduce((a, f) => a + fn(f), 0);
    const hatar = (lista) => lista.map((f) => f.hatarido).filter(Boolean).sort()[0] || null;
    const tobbi = (h.fiokok || []).filter((f) => !egyeb(f) && !f.megszunt);
    const csakHitel = hk.every((f) => f.kozmu === "hitel");
    const hitel = { fiokok: hk, varhato_ft: uj ? Number(h.egyeb_varhato_ft) || 0 : ossz(resz), havi_ft: ossz((f) => Number(f.varhato_ft) || 0),
      fizetendo_ft: ossz((f) => Number(f.fizetendo_ft) || 0), lejart_ft: ossz((f) => Number(f.lejart_ft) || 0), hatarido: hatar(hk),
      // felirat: csak hitel/lízing → a korábbi szöveg; üzemanyag vagy átkapcsolt fiók is → „Egyéb kiadások”
      nev: csakHitel ? "Hitel, lízing" : "Egyéb kiadások", havi_cimke: csakHitel ? "Havi törlesztő" : "Havonta", resz_cimke: csakHitel ? "törlesztők" : "egyéb" };
    const rezsi = { varhato_ft: h.varhato_ft != null ? (uj ? h.varhato_ft : h.varhato_ft - hitel.varhato_ft) : null,
      fizetendo_ft: Math.max(0, (h.fizetendo_ft || 0) - hitel.fizetendo_ft), lejart_ft: Math.max(0, (h.lejart_ft || 0) - hitel.lejart_ft), hatarido: hatar(tobbi.filter((f) => f.fizetendo_ft)) };
    return { hitel, rezsi };
  }

  /* 1.3.4: „Eddig” a fix díjas fiókok nélkül – a háztartás „Rezsi eddig összesen” szenzorának fiókonkénti bontásából;
     ennek híján a Rezsikövető összege */
  _eddig(h) {
    if (!h) return null;
    const fixek = new Set((h.fiokok || []).filter((f) => this._fix(f)).map((f) => f.nev));
    const sz = Object.values(this._hass?.states || {}).find((s) => s.entity_id.startsWith("sensor.") && s.entity_id.endsWith("_rezsi_eddig_osszesen")
      && s.attributes?.fiokok && (s.attributes.friendly_name || "").startsWith(h.nev));
    if (!sz) return h.eddig_ft;
    return Object.entries(sz.attributes.fiokok).filter(([n]) => !fixek.has(n)).reduce((a, [, v]) => a + (Number(v) || 0), 0);
  }

  /* 1.20.0: a klíma állapota – mért teljesítmény előnyben (W), utána a HC összegzése, végül a klíma jelzése */
  _klimaW() { const kw = this._kw("klima_teljesitmeny"); return kw === null ? null : kw * 1000; }
  _klimaSzoveg(kl) { const w = this._klimaW(); return w === null && kl.attributes.summary_headline ? kl.attributes.summary_headline : klimaAllapot(kl, w); }
  _klimaMegy(kl) { const w = this._klimaW(); return w !== null ? kl.state !== "off" && w >= KLIMA_KUSZOB_W : kl.attributes.hvac_action === "heating"; }
  _kw(k) { const s = this._st(k); if (!s) return null; const v = parseFloat(s.state); if (isNaN(v)) return null; return (s.attributes.unit_of_measurement || "").toLowerCase() === "w" ? v / 1000 : v; }

  /* --- a csempék ------------------------------------------------------------------------------------------------ */
  _energia() {
    const c = this._c, u = this._utem, eszk = Object.entries(u?.eszkozok || {});
    const tipus = (t) => eszk.filter(([, e]) => e.tipus === t);
    const pv = this._kw("napelem"), soc = this._num("akku_soc");
    const autok = tipus("auto");
    const futes = this._futesSt(), klima = this._st("klima"), hc = this._hc(futes), gaz = this._gaz();
    const haz = this._kw("haz_teljesitmeny"), szabad = this._num("szabad_teljesitmeny");
    const villany = (this._haz?.fiokok || []).filter((f) => f.kozmu === "villany" && f.argorbe);
    const t = [];
    t.push(pv !== null || soc !== null
      ? { ikon: "mdi:solar-power-variant", cim: "Napelem és energiatároló", ent: c.napelem || c.akku_soc,
          sor: [pv !== null ? `Termelés most ${szam(pv, 2)} kW` : null, soc !== null ? `Energiatároló ${szam(soc, 0)} %` : null] }
      : { ikon: "mdi:solar-power-variant", cim: "Napelem és energiatároló", halvany: true, sor: ["Nincs napelem és energiatároló", this._szimVan() ? "Koppints: mi lenne, ha lenne? – szimuláció" : "Ha lesz: önfogyasztás, többlet, energiatároló-terv"] });
    t.push(autok.length
      ? { ikon: "mdi:car-electric", cim: "Okos autótöltés", sor: autok.map(([n, e]) => e.kulso ? kulsoSor(n, e) : `${n}: ${e.most ? "most tölt" : e.kezdes ? "indul " + ido(e.kezdes) : e.ok}${e.koltseg_ft ? ", " + ft(e.koltseg_ft) : ""}`) }
      : { ikon: "mdi:car-electric", cim: "Okos autótöltés", halvany: true, sor: ["Nincs autótöltő", "Az Energia-ütemezőben vehető fel"] });
    if (futes || gaz) {
      const k = this._num("futes_koltseg"), f = this._st("futes_fogyasztas"), fa = futes?.attributes || {};
      const gazSor = gaz && gaz.eddig_mennyiseg != null ? `Gáz e hónapban ${szam(gaz.eddig_mennyiseg, 1)} ${gaz.egyseg || "m³"} · ${ft(gaz.eddig_ft)}` : null;
      t.push({ ikon: "mdi:thermometer-water", cim: "Fűtés és melegvíz", ent: futes?.entity_id,
        sor: [futes ? (fa.summary_headline || nagy(allapot(futes))) : "Nincs termosztát",
          futes ? `Bent ${szam(fa.current_temperature, 1)} °C · cél ${szam(fa.temperature, 1)} °C` : null,
          hc ? ([k !== null ? `ma ${ft(k)}` : null, f ? `${szam(f.state, 2)} ${f.attributes.unit_of_measurement || ""}` : null].filter(Boolean).join(" · ") || gazSor) : gazSor,
          klima ? `Klíma: ${this._klimaSzoveg(klima)}, bent ${szam(klima.attributes.current_temperature, 1)} °C` : null,
          (() => { const b = tipus("bojler")[0]; return b ? `Melegvíz: ${b[0]} ${b[1].homerseklet != null ? szam(b[1].homerseklet, 0) + " °C" : ""}${b[1].most || b[1].ok === "fut" ? ", fűt" : b[1].kezdes ? ", fűt " + ido(b[1].kezdes) : ""}` : c.melegviz ? `Melegvíz: ${c.melegviz}` : null; })()] });
    } else t.push({ ikon: "mdi:thermometer-water", cim: "Fűtés és melegvíz", halvany: true, sor: ["Nincs termosztát, se gázfiók", "Bármely termosztát vagy Rezsikövető gázfiók"] });
    t.push(haz !== null
      ? { ikon: "mdi:gauge", cim: "Valós idejű mérőadat", ent: c.haz_teljesitmeny,
          sor: [`Ház most ${szam(haz, 2)} kW`, u?.haz_kw !== undefined && u?.haz_kw !== null ? `Ütemező mérője ${szam(u.haz_kw, 2)} kW` : null] }
      : { ikon: "mdi:gauge", cim: "Valós idejű mérőadat", halvany: true, sor: ["Nincs házmérő"] });
    if (villany.length) {
      const sor = villany.map((f) => {
        const a = f.argorbe;
        return a.max_24h - a.min_24h < 0.01
          ? `${f.nev}: egyenletes ${szam(a.most, 2)} Ft/kWh`
          : `${f.nev}: most ${szam(a.most, 2)}, 24 óra ${szam(a.min_24h, 2)}–${szam(a.max_24h, 2)} Ft/kWh`;
      });
      const egyenletes = villany.every((f) => f.argorbe.max_24h - f.argorbe.min_24h < 0.01);
      if (egyenletes) sor.push("Nincs olcsóbb időszak – bármikor ugyanannyi");
      t.push({ ikon: "mdi:calendar-clock", cim: "Legolcsóbb hálózati időpontok", sor });
    } else t.push({ ikon: "mdi:calendar-clock", cim: "Legolcsóbb hálózati időpontok", halvany: true, sor: ["Nincs árgörbe", "Rezsikövető 2.6.0+ villanyfiók kell"] });
    t.push(szabad !== null
      ? { ikon: "mdi:lightning-bolt-circle", cim: "Csúcs- és teljesítménykorlát", ent: c.szabad_teljesitmeny,
          sor: [`Szabad most ${szam(szabad, 2)} kW`, u?.korlat_kw ? `Korlát ${szam(u.korlat_kw, 2)} kW (kismegszakító)` : null] }
      : { ikon: "mdi:lightning-bolt-circle", cim: "Csúcs- és teljesítménykorlát", halvany: true, sor: ["Nincs korlát beállítva", "Energia-ütemező: fázis × amper"] });
    return t;
  }

  _penz() {
    const c = this._c, h = this._hHo(), u = this._utem, mas = !!this._honap;
    const t = [];
    if (h) {
      const hb = this._hitelBontas(h);
      /* 1.18.2: a csempén is a tárgyhónap összes számlája (Rezsikövető 2.10.3+), a várható / eddig helyett */
      const thCsempe = (lista, elotag = "") => { const o = this._targyhoOssz(lista); if (!o) return null;
        const hoBan = this._honapBan(o.th_ho);
        return [`${elotag}${elotag ? hoBan : hoBan[0].toUpperCase() + hoBan.slice(1)} ${ft(o.ossz)}`,
          `számlázott ${ft(o.szamlazott)}${o.varhato ? ` + még nem érkezett ~${ft(o.varhato)}` : ""}`]; };
      const fkAkt = (h.fiokok || []).filter((f) => !f.megszunt || (mas && f.targyho?.szamlak?.length));
      if (hb) {
        const { rezsi: rz, hitel: hi } = hb;
        const thR = thCsempe(fkAkt.filter((f) => !hi.fiokok.includes(f)), "Rezsi "), thH = this._targyhoOssz(hi.fiokok);
        t.push({ ikon: "mdi:file-document-check-outline", cim: "Számla előrejelzése és ellenőrzése",
          sor: [...(thR || [`Rezsi ebben az időszakban várhatóan ${ft(rz.varhato_ft)}`, `Eddig ${ft(this._eddig(h))} (fix díjak nélkül)`]),
            mas ? null : rz.fizetendo_ft ? `Fizetendő rezsi ${ft(rz.fizetendo_ft)}${rz.hatarido ? ", határidő " + nap(rz.hatarido) : ""}` : "Nincs fizetendő rezsiszámla",
            `${hi.nev}: ${thH ? ft(thH.ossz) : ft(hi.havi_ft) + "/hó"}${!mas && hi.fizetendo_ft ? `, fizetendő ${ft(hi.fizetendo_ft)}${hi.hatarido ? " · " + nap(hi.hatarido) : ""}` : ""}`].filter(Boolean) });
      } else
      t.push({ ikon: "mdi:file-document-check-outline", cim: "Számla előrejelzése és ellenőrzése",
        sor: [...(thCsempe(fkAkt) || [`Ebben az időszakban várhatóan ${ft(h.varhato_ft)}`, `Eddig ${ft(this._eddig(h))} (fix díjak nélkül)`]),
          mas ? null : h.fizetendo_ft ? `Fizetendő ${ft(h.fizetendo_ft)}${h.kovetkezo_hatarido ? ", határidő " + nap(h.kovetkezo_hatarido) : ""}` : "Nincs fizetendő számla"].filter(Boolean) });
      const fk = (h.fiokok || []).filter((f) => !f.megszunt || (mas && f.targyho?.szamlak?.length));
      const fajta = [...new Set(fk.map((f) => KOZMU[f.kozmu] || f.kozmu))];
      t.push({ ikon: "mdi:handshake-outline", cim: "Minden szerződéstípus és szolgáltató",
        sor: [`${fk.length} fiók: ${fajta.join(", ")}`, fk.filter((f) => f.kozmu === "villany").map((f) => f.nev).join(" · ") || null] });
    } else {
      t.push({ ikon: "mdi:file-document-check-outline", cim: "Számla előrejelzése és ellenőrzése", halvany: true, sor: ["Nincs Rezsikövető háztartás"] });
      t.push({ ikon: "mdi:handshake-outline", cim: "Minden szerződéstípus és szolgáltató", halvany: true, sor: ["Nincs Rezsikövető háztartás"] });
    }
    const { d, ent: dEnt } = this._dKul();
    const dFiok = (h?.fiokok || []).find((f) => ["mvm", "hupx", "ora"].includes(f.argorbe?.forras));
    if (dFiok) t.push({ ikon: "mdi:chart-bar", cim: "Dinamikus negyedórás ár", sor: [`Most ${szam(dFiok.argorbe.most, 2)} Ft/kWh`, `24 óra ${szam(dFiok.argorbe.min_24h, 2)}–${szam(dFiok.argorbe.max_24h, 2)}`] });
    else t.push({ ikon: "mdi:chart-bar", cim: "Dinamikus negyedórás ár", halvany: true, ent: dEnt,
      sor: ["Nem D-tarifán vagy", d !== null && d !== 0 ? `D-vel ${d > 0 ? "+" : ""}${ft(d)}/év` : null] });
    const fogy = Object.entries(u?.eszkozok || {}).filter(([, e]) => e.tipus !== "auto");
    if (fogy.length) t.push({ ikon: "mdi:clock-fast", cim: "Legolcsóbb fogyasztási időpontok",
      sor: fogy.map(([n, e]) => e.kulso ? kulsoSor(n, e) : `${n}: ${e.ok === "fut" ? "fut" : e.most ? "most" : e.kezdes ? ido(e.kezdes) : "–"}${e.koltseg_ft ? ", " + ft(e.koltseg_ft) : ""}`)
        .concat(Object.values(u.vezerles || {}).some(Boolean) ? [] : ["Árnyéküzem: csak javasol, nem kapcsol"]) });
    else t.push({ ikon: "mdi:clock-fast", cim: "Legolcsóbb fogyasztási időpontok", halvany: true, sor: ["Nincs ütemezett fogyasztó", "Energia-ütemező: eszköz hozzáadása"] });
    const ta = this._st("tarifa_ajanlo");
    if (ta && ta.attributes.tarifak) {
      const a = ta.attributes, jel = a.tarifak[a.jelenlegi];
      const sor = Object.entries(a.tarifak).filter(([k]) => k !== a.jelenlegi)
        .map(([k, v]) => `${TARIFA[k] || k}: ${v - jel > 0 ? "+" : "−"}${ft(Math.abs(v - jel))}/év`);
      t.push({ ikon: "mdi:scale-balance", cim: "Tarifa-összevetés (12 hónap)", ent: c.tarifa_ajanlo,
        sor: [`Most ${TARIFA[a.jelenlegi] || a.jelenlegi}: ${ft(jel)}/év`, ...sor,
          a.legolcsobb === a.jelenlegi ? "A mostani a legolcsóbb" : `Legolcsóbb: ${TARIFA[a.legolcsobb] || a.legolcsobb}`] });
    } else t.push({ ikon: "mdi:scale-balance", cim: "Tarifa-összevetés (12 hónap)", halvany: true, sor: ["Nincs tarifa-ajánló", "A1/A2 villanyfiók, mért fogyasztással"] });
    t.push({ ikon: "mdi:swap-horizontal-circle-outline", cim: "Automatikus szolgáltatóváltás", halvany: true,
      sor: ["Egyetemes szolgáltatásban nem lehet", "Helyette: tarifajavaslat (fent)"] });
    return t;
  }

  /* --- házrajz -------------------------------------------------------------------------------------------------- */
  _haz_svg(van) {
    const o = (b) => (b ? "on" : "off");
    return `<svg viewBox="0 0 640 210" class="haz" aria-hidden="true">
      <defs><linearGradient id="egb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#16325c"/><stop offset="1" stop-color="#0b1b33" stop-opacity="0"/></linearGradient>
      <linearGradient id="vonal" x1="0" x2="1"><stop offset="0" stop-color="#8cff6b"/><stop offset="1" stop-color="#2ee6e6"/></linearGradient></defs>
      <rect width="640" height="210" fill="url(#egb)"/>
      <line x1="20" y1="190" x2="620" y2="190" class="ln"/>
      <g class="${o(van.pv)}"><path d="M150 92 L250 42 L262 48 L162 98 Z M172 81 L272 31 M195 70 L295 20" class="pv"/>
        <path d="M160 86 l90-45 M175 79 l90 -45 M190 72 l90-45" class="pvr"/></g>
      <path d="M110 110 L270 30 L430 110" class="ln vast"/>
      <path d="M130 100 V190 H410 V100" class="ln vast"/>
      <rect x="330" y="40" width="22" height="40" class="ln"/>
      <g class="${o(van.futes)}"><path d="M341 34 q-7-10 0-18 q7 8 0 18" class="lang"/></g>
      <rect x="160" y="125" width="70" height="65" class="ablak ${o(true)}"/><line x1="195" y1="125" x2="195" y2="190" class="ln"/>
      <rect x="260" y="125" width="60" height="40" class="ablak ${o(true)}"/>
      <g class="${o(van.futes)}"><rect x="265" y="172" width="50" height="14" rx="3" class="rad"/><path d="M272 172v14M280 172v14M288 172v14M296 172v14M304 172v14" class="ln"/></g>
      <g class="${o(van.akku)}"><rect x="380" y="130" width="20" height="40" rx="3" class="akku"/><rect x="386" y="125" width="8" height="5" class="akku"/>
        <rect x="384" y="${170 - 32 * (van.soc ?? 0.5)}" width="12" height="${32 * (van.soc ?? 0.5)}" class="tolt"/></g>
      <g class="${o(van.mero)}"><circle cx="125" cy="160" r="12" class="ln mero"/><path d="M125 160 l6-6" class="ln"/></g>
      <path d="M410 110 H560 V190" class="ln"/>
      <g class="${o(van.auto)}"><path d="M440 178 q4-22 22-24 h50 q18 2 26 18 v6 z" class="auto"/><circle cx="462" cy="182" r="8" class="kerek"/><circle cx="522" cy="182" r="8" class="kerek"/>
        <rect x="545" y="135" width="12" height="28" rx="2" class="tolto"/><path d="M551 163 q0 12 -14 14" class="ln"/></g>
      <g class="${o(van.halo)}"><path d="M600 60 L590 190 M610 60 L620 190 M585 80 H625 M588 110 H622" class="ln"/><path d="M560 120 Q585 70 600 60" class="ln szaggat"/></g>
    </svg>`;
  }

  /* --- felugró ablak ------------------------------------------------------------------------------------------- */
  _ablak(k) {
    const t = this._csempek?.[k]; if (!t) return "";
    const sorok = this._reszlet(k, t);
    const html = sorok.map((r) => r.szim ? this._szimHtml() : r.gombok ? `<div class="p-gombok">${r.gombok.map((g) => g.torol ? `<button class="kapcs" data-torol-al="${esc(g.torol)}" data-torol-nev="${esc(g.torolNev)}">
        <ha-icon icon="${g.ikon}"></ha-icon><span><b>${esc(g.nev)}</b><small>${esc(g.sugo)}</small></span></button>` : g.urlap ? `<button class="kapcs" data-urlap="${esc(g.urlap)}">
        <ha-icon icon="${g.ikon}"></ha-icon><span><b>${esc(g.nev)}</b><small>${esc(g.sugo)}</small></span></button>` : `<button class="kapcs ${g.on ? "be" : ""}" data-kapcsol="${esc(g.eid)}" aria-pressed="${g.on}">
        <ha-icon icon="${g.ikon}"></ha-icon><span><b>${esc(g.nev)}: ${g.on ? "be" : "ki"}</b><small>${esc(g.sugo)}</small></span></button>`).join("")}</div>`
      : r.graf !== undefined ? (r.graf ? `<div class="p-graf">${r.graf}${r.jel ? `<div class="p-jel">${r.jel}</div>` : ""}</div>` : `<div class="p-graf ures">${r.ures || "Grafikon betöltése…"}</div>`)
      : r.fej !== undefined
      ? `<div class="p-csop">${esc(r.fej)}</div>`
      : `<div class="p-sor ${r.ent ? "kat" : ""} ${r.halvany ? "halvany" : ""} ${r.behuz ? "behuz" : ""}" ${r.ent ? `data-ent="${esc(r.ent)}"` : ""}>
          <div class="p-c">${esc(r.c)}${r.al ? `<div class="p-al">${esc(r.al)}</div>` : ""}</div>
          <div class="p-e ${r.jo ? "jo" : ""} ${r.rossz ? "rossz" : ""} ${r.varhato ? "varhato" : ""}">${r.pipa ? '<ha-icon class="pipa" icon="mdi:check-circle"></ha-icon>' : ""}${esc(r.e ?? "")}${r.ent ? '<ha-icon icon="mdi:chevron-right"></ha-icon>' : ""}</div></div>`).join("");
    return `<div class="hatter" data-bezar></div>
      <div class="p-ablak ${this._c.teljes ? "nagy-p" : ""}" role="dialog" aria-label="${esc(t.cim)}">
        <div class="p-fej"><div class="ikon kicsi"><ha-icon icon="${this._urlap && this._tervezoKell(k, true) ? (this._urlap.torles ? "mdi:delete-outline" : this._urlap.mod ? "mdi:pencil-outline" : "mdi:plus-circle-outline") : this._tervezoKell(k) ? "mdi:chart-timeline" : t.ikon}"></ha-icon></div><span>${this._urlap && this._tervezoKell(k, true) ? esc(this._urlapCim()) : this._tervezoKell(k) ? "Tervező · Energia-ütemező" : esc(t.cim)}</span>
          <button class="x" data-bezar aria-label="Bezárás"><ha-icon icon="mdi:close"></ha-icon></button></div>
        ${t.halvany && !(this._urlap && this._tervezoKell(k, true)) ? `<div class="p-nincs">${k === "napelem" && this._szimVan() ? "Nincs napelem – de kipróbálhatod, mi lenne, ha lenne." : "Ez a funkció nálatok most nem működik – lent látszik, mi kellene hozzá."}</div>` : ""}
        <div class="lista">${this._urlap && this._tervezoKell(k, true) ? this._urlapHtml() : html || '<div class="p-sor"><div class="p-c">Nincs adat</div></div>'}</div>
        <div class="p-lab">${this._urlap && this._tervezoKell(k, true) ? "Az Energia-ütemező saját űrlapja – a mentéskor az integráció ellenőrzi az értékeket" : `Frissítve ${this._frissitve ? this._frissitve.toLocaleTimeString("hu-HU", { hour: "2-digit", minute: "2-digit" }) : "–"} · a sorokra koppintva az entitás részletei`}</div>
      </div>`;
  }

  _reszlet(k, t) {
    const havi = k === "szamla" || k === "szerzodes", mas = havi && !!this._honap;  // 1.21.0: a lapozott hónap
    const c = this._c, h = havi ? this._hHo() : this._haz, u = this._utem, S = this._hass.states;
    const fk = (h?.fiokok || []).filter((f) => !f.megszunt || (mas && f.targyho?.szamlak?.length));
    const villany = fk.filter((f) => f.kozmu === "villany");
    const eszk = Object.entries(u?.eszkozok || {});
    const r = [];
    const eszkSorok = (lista, gomb = false) => lista.forEach(([n, e]) => {
      r.push({ fej: gomb ? `${n} · ${TIPUS[e.tipus] || e.tipus}` : n });
      if (gomb) {
        const k = this._kapcsolok(n), g = [];
        if (k.azonnal) g.push({ eid: k.azonnal, nev: "Azonnal", ikon: "mdi:play-circle-outline", on: S[k.azonnal]?.state === "on", sugo: "most, a korlátig" });
        if (k.vezerles) g.push({ eid: k.vezerles, nev: "Vezérlés", ikon: "mdi:power-plug-outline", on: S[k.vezerles]?.state === "on", sugo: "valóban kapcsol" });
        const al = this._hass.user?.is_admin ? this._alok?.[n] : null;
        if (al) g.push({ urlap: al, nev: "Módosítás", ikon: "mdi:pencil-outline", sugo: "a beállításai" });
        if (al) g.push({ torol: al, torolNev: n, nev: "Törlés", ikon: "mdi:delete-outline", sugo: "az ütemezésből" }); /* 1.17.0 */
        if (g.length) r.push({ gombok: g });
      }
      r.push({ c: "Állapot", e: e.kulso ? (e.kulso.szunet ? "megy, ütemezésen kívül (szünetel)" : "megy, ütemezésen kívül") : e.ok === "fut" ? "fut" : e.most ? "most menne" : e.kezdes ? "vár" : "–", jo: e.most || e.ok === "fut" || !!e.kulso });
      if (e.kulso) {
        const k = e.kulso;
        r.push({ c: "Ütemezésen kívül", e: `${ido(k.kezdes)} óta`, al: `${k.perc} perce · nem az ütemező indította` });
        r.push({ c: "Teljesítmény most", e: k.szunet ? "szünetel" : `${szam(k.kw, 2)} kW`, al: k.mert ? "mért" : "névleges (nincs teljesítmény-szenzor)" });
        r.push({ c: "Eddigi fogyasztás", e: `${szam(k.kwh, 2)} kWh`, al: k.mert ? null : "becsült" });
        if (k.koltseg_ft != null) r.push({ c: "Eddigi költség", e: ft(k.koltseg_ft), al: "a negyedórás árakon" });
      }
      r.push({ c: "Miért", e: OK[e.ok] || e.ok || "–", al: e.miert || null });
      if (e.kezdes) r.push({ c: "Tervezett idő", e: `${ido(e.kezdes)} – ${ido(e.vege)}`, al: e.negyedek?.length ? `${e.negyedek.length} negyedóra` : null });
      if (e.koltseg_ft != null) r.push({ c: "Tervezett költség", e: ft(e.koltseg_ft), al: e.most_koltseg_ft != null && e.most_koltseg_ft !== e.koltseg_ft ? `ha most indulna: ${ft(e.most_koltseg_ft)}` : null });
      if (e.atlag_ar) r.push({ c: "Átlagár", e: `${szam(e.atlag_ar, 2)} Ft/kWh` });
      if (e.igeny_kwh != null) r.push({ c: "Igény", e: `${szam(e.igeny_kwh, 2)} kWh` });
      if (e.soc != null) r.push({ c: "Töltöttség", e: `${szam(e.soc, 0)} %` });
      if (e.hatarido) r.push({ c: "Határidő", e: `${nap(e.hatarido)} ${ido(e.hatarido)}` });
      if (e.homerseklet != null) r.push({ c: "Víz most", e: `${szam(e.homerseklet, 1)} °C`, al: e.cel_c != null ? `cél ${szam(e.cel_c, 0)} °C${e.legionella_ciklus ? " (legionella)" : ""}` : null });
      /* 1.16.1: a korábbi futások, a napi és a havi összesítés nem látszik a kártyán (az adat a szolgáltatásban megvan) */
      if (!gomb && u?.vezerles && n in u.vezerles) r.push({ c: "Vezérlés", e: u.vezerles[n] ? "be – kapcsol" : "ki – csak javasol", jo: u.vezerles[n] });
    });
    switch (k) {
      case "napelem": {
        const pv = this._kw("napelem"), soc = this._num("akku_soc");
        r.push({ c: "Napelem-termelés", e: pv !== null ? `${szam(pv, 2)} kW` : "nincs", ent: c.napelem, halvany: pv === null });
        r.push({ c: "Energiatároló", e: soc !== null ? `${szam(soc, 0)} %` : "nincs", ent: c.akku_soc, halvany: soc === null });
        if (!t.halvany || u?.tobblet_kw) r.push({ c: "Többlet most (ütemező)", e: u ? `${szam(u.tobblet_kw || 0, 2)} kW` : "–" });
        const ak = eszk.filter(([, e]) => e.tipus === "akku");
        if (ak.length) eszkSorok(ak);
        if (t.halvany && this._szimVan()) r.unshift({ szim: true });
        if (t.halvany) { r.push({ fej: "Mi kellene hozzá" }); r.push({ c: "Napelem teljesítmény-szenzor", e: "napelem:" }); r.push({ c: "Energiatároló töltöttség-szenzor (%)", e: "akku_soc:" }); r.push({ c: "Energiatároló az Energia-ütemezőben", e: "eszköz: energiatároló" }); }
        break;
      }
      case "auto": case "fogyasztas": if (this._tervezoKell(k)) {
        const elso = k === "auto" ? (e) => e.tipus === "auto" : (e) => e.tipus !== "auto";
        const sor = [...eszk].sort(([, a], [, b]) => elso(b) - elso(a));
        r.push({ graf: tervezoGraf(this._arPontok(), sor, u.korlat_kw, Date.now()),
          jel: "Felül a negyedórás ár (zöld olcsó, narancs drága), alatta eszközönként a tervezett futás, piros vonal: határidő; alul az összes tervezett teljesítmény a korláttal" });
        r.push({ fej: "Ütemező" });
        const vez = Object.values(u.vezerles || {}).some(Boolean);
        r.push({ c: "Üzem", e: vez ? "vezérel" : "árnyéküzem", al: vez ? "a Vezérlés-kapcsolós eszközöket valóban kapcsolja" : "csak javasol, semmit nem kapcsol", jo: vez });
        if (u.korlat_kw) r.push({ c: "Korlát (kismegszakító)", e: `${szam(u.korlat_kw, 2)} kW` });
        const szb = this._num("szabad_teljesitmeny"); if (szb !== null) r.push({ c: "Szabad most", e: `${szam(szb, 2)} kW`, ent: c.szabad_teljesitmeny, jo: true });
        if (u.tobblet_kw) r.push({ c: "Napelem-többlet most", e: `${szam(u.tobblet_kw, 2)} kW` });
        r.push({ c: "Árforrás", e: ARFORRAS[u.arforras] || u.arforras || "–" });
        const al = u.allapot; /* 1.10.0: az ütemező állapota (0.6.0+), közös optimalizálás (0.7.0+), előrejelzés (0.8.0+) */
        if (al) {
          const okok = [al.vak?.length ? `nincs friss mérés: ${al.vak.join(", ")}` : null, al.tulterheles ? `túlterhelés (${Math.round(al.terheles_arany * 100)} %)` : null,
            al.tuske ? "rövid túlterhelési csúcs" : null, al.elavult?.length && !al.vak?.length ? `elavult: ${al.elavult.join(", ")}` : null,
            al.sikertelen?.length ? `sikertelen kapcsolás: ${al.sikertelen.join(", ")}` : null,
            Object.keys(al.kapcsolasi_hiba || {}).length ? `kapcsolási hiba: ${Object.keys(al.kapcsolasi_hiba).join(", ")}` : null,
            al.van_ar === false ? "nincs árgörbe" : null].filter(Boolean);
          r.push({ c: "Állapot", e: ALLAPOT[al.allapot] || al.allapot || "–", al: okok.join(" · ") || null, jo: al.allapot === "rendben" });
          const o = al.optimalizalas;
          if (o && o.proba > 1) r.push({ c: "Közös optimalizálás", e: o.javitott ? (o.megtakaritas_ft >= 0.5 ? `${ft(o.megtakaritas_ft)} olcsóbb` : "kevesebb marad ki") : "a mohó terv a legjobb",
            al: `${o.proba} sorrendet próbált · mohó ${ft(o.moho_ft)}${o.moho_hiany_kwh ? `, ${szam(o.moho_hiany_kwh, 1)} kWh kimaradna` : ""}`, jo: o.javitott });
          if (al.pv_tobblet_kwh_24h) r.push({ c: "Várható napelem-többlet", e: `${szam(al.pv_tobblet_kwh_24h, 1)} kWh`, al: "a következő 24 órában (előrejelzés)" });
        }
        const gz = u.gazdasagossag?.idei; /* 1.14.0: hosszú távú gazdaságosság */
        if (gz?.db) r.push({ c: "Idén", e: gz.megtakaritas_ft != null ? `${ft(gz.megtakaritas_ft)} megtakarítás` : `${szam(gz.kwh, 1)} kWh`,
          al: [`${gz.db} futás, ${szam(gz.kwh, 1)} kWh`, gz.atlag_ar != null ? `átlag ${szam(gz.atlag_ar, 1)} Ft/kWh` : null,
            gz.napi_atlag_ar != null ? `a napi átlag ${szam(gz.napi_atlag_ar, 1)}` : null,
            gz.megtakaritas_szazalek != null ? `${szam(gz.megtakaritas_szazalek, 1)} %` : null].filter(Boolean).join(" · "), jo: (gz.megtakaritas_ft || 0) > 0 });
        const tn = al?.tanulas;
        if (tn) { const pv = Object.values(tn.pv_szorzo || {}), pr = Object.values(tn.profil_szorzo || {});
          r.push({ c: "Tanulás", e: [pv.length ? `napelem ×${szam(pv.reduce((a, b) => a + b, 0) / pv.length, 2)}` : null,
            pr.length ? `profil ×${szam(pr.reduce((a, b) => a + b, 0) / pr.length, 2)}` : null].filter(Boolean).join(", ") || "–",
            al: `az előrejelzés és a tény összevetéséből · ${pv.length + pr.length} óra korrigálva` }); }
        const ez = al?.egzakt; /* 1.13.0: kísérleti egzakt (MILP) összevetés */
        if (ez) r.push({ c: "Egzakt összevetés", e: ez.allapot === "nem_elerheto" ? "nem elérhető" : ez.allapot === "hiba" ? "hiba"
            : ez.egzakt_hiany_kwh < ez.heurisztika_hiany_kwh - 0.05 ? `${szam(ez.heurisztika_hiany_kwh - ez.egzakt_hiany_kwh, 1)} kWh-val kevesebb maradna ki`
            : ez.kulonbseg_ft >= 0.5 ? `${ft(ez.kulonbseg_ft)} olcsóbb lehetne` : "a használt terv optimális",
          al: ez.ido_s != null ? `kísérleti, nem vezérel · ${ez.ido.slice(11, 16)} · ${szam(ez.ido_s, 1)} mp` : "kísérleti, nem vezérel", jo: ez.kulonbseg_ft < 0.5 });
        const pp = al?.pv_pontossag, fp = al?.profil_pontossag; /* 1.12.0: előrejelzés és tény */
        if (pp?.arany != null) r.push({ c: "Napelem-előrejelzés pontossága", e: `tény ${Math.round(pp.arany * 100)} %`,
          al: `az előrejelzéshez képest · ${pp.napok} nap, ${szam(pp.teny_kwh, 1)} / ${szam(pp.elore_kwh, 1)} kWh · átl. eltérés ${Math.round(pp.mae_szazalek)} %`, jo: Math.abs(pp.arany - 1) < 0.15 });
        if (fp?.arany != null) r.push({ c: "Fogyasztási profil pontossága", e: `tény ${Math.round(fp.arany * 100)} %`,
          al: `a profilhoz képest · ${fp.napok} nap · átl. eltérés ${Math.round(fp.mae_szazalek)} %`, jo: fp.arany <= 1.05 });
        const m = u.merleg; /* 1.11.0: egységes energiamérleg */
        if (m && m.teljes && m.halozat_kw != null) {
          const h = m.halozat_kw;
          const resz = [m.pv_kw ? `napelem ${szam(m.pv_kw, 2)} kW` : null,
            m.akku_kw ? `tároló ${m.akku_kw > 0 ? "tölt" : "merít"} ${szam(Math.abs(m.akku_kw), 2)} kW` : null,
            m.haz_kw != null ? `ház ${szam(m.haz_kw, 2)} kW${m.utemezett_kw ? ` (ütemezett ${szam(m.utemezett_kw, 2)})` : ""}` : null,
            m.onellatas_szazalek != null && m.pv_kw ? `önellátás ${Math.round(m.onellatas_szazalek)} %` : null].filter(Boolean);
          r.push({ c: "Energiamérleg", e: Math.abs(h) < 0.005 ? "hálózat 0 kW" : h > 0 ? `vétel ${szam(h, 2)} kW` : `betáplálás ${szam(-h, 2)} kW`,
            al: resz.join(" · ") || null });
        }
        eszkSorok(sor, true);
        if (this._hass.user?.is_admin) r.push({ gombok: [{ urlap: "uj", nev: "Eszköz hozzáadása", ikon: "mdi:plus-circle-outline", sugo: "autó, energiatároló, bojler, fogyasztó" }] });
        break;
      }
      if (k === "fogyasztas") { r.push({ fej: "Mi kellene hozzá" }); r.push({ c: "Energia-ütemező → eszköz hozzáadása", e: "fogyasztó, bojler, energiatároló" });
        if (u && this._hass.user?.is_admin) r.push({ gombok: [{ urlap: "uj", nev: "Eszköz hozzáadása", ikon: "mdi:plus-circle-outline", sugo: "autó, energiatároló, bojler, fogyasztó" }] }); break; }
      { const au = eszk.filter(([, e]) => e.tipus === "auto");
        if (au.length) eszkSorok(au);
        if (!au.length && u && this._hass.user?.is_admin) r.push({ gombok: [{ urlap: "uj", nev: "Eszköz hozzáadása", ikon: "mdi:plus-circle-outline", sugo: "típus: autótöltő" }] });
        else { r.push({ fej: "Mi kellene hozzá" }); r.push({ c: "Autótöltő (kapcsoló vagy áramerősség-szám)", e: "nincs" }); r.push({ c: "Energia-ütemező → eszköz hozzáadása", e: "típus: autó" }); r.push({ c: "Az autó töltöttsége (nem kötelező)", e: "SOC-szenzor" }); }
        r.push({ fej: "Hálózat" }); r.push({ c: "Szabad teljesítmény most", e: this._num("szabad_teljesitmeny") !== null ? `${szam(this._num("szabad_teljesitmeny"), 2)} kW` : "–", ent: c.szabad_teljesitmeny }); }
        break;
      case "futes": {
        const f = this._futesSt(), kl = this._st("klima"), hc = this._hc(f), fid = f?.entity_id;
        if (f) {
          const a = f.attributes;
          const tf = (x) => x.a?.current_temperature == null ? null : Number(x.a.current_temperature);
          const cf = (x) => x.a?.temperature == null ? null : Number(x.a.temperature);
          r.push({ graf: this._elo ? vonalGraf([{ pts: this._sor(fid, cf), szin: "#8cff6b", lepcso: true, szagg: true, vastag: 1.5 }, { pts: this._sor(fid, tf), szin: "#ffb347" }], { egys: "°C" }) : null,
            jel: "Bent (narancs) és a cél (zöld szaggatott), elmúlt 24 óra", ures: "Nincs előzmény" });
          r.push({ fej: a.friendly_name || "Fűtés" });
          r.push({ c: "Most", e: a.summary_headline || allapot(f), ent: fid, jo: a.hvac_action === "heating" });
          (a.summary_lines || []).forEach((l) => r.push({ c: l, e: "" }));
          r.push({ c: "Bent", e: `${szam(a.current_temperature, 1)} °C` });
          r.push({ c: "Cél", e: `${szam(a.temperature, 1)} °C` });
          if (a.preset_mode && a.preset_mode !== "none") r.push({ c: "Üzemmód", e: ({ auto: "ütemezett", eco: "takarékos", comfort: "komfort", away: "távol", home: "otthon", sleep: "alvás", boost: "gyorsfűtés", activity: "aktív" })[a.preset_mode] || a.preset_mode });
          if (a.demand != null) r.push({ c: "Hőigény", e: `${szam(a.demand, 0)} %` });
          const ko = this._num("futes_koltseg"), fo = this._st("futes_fogyasztas");
          if (ko !== null) r.push({ c: "Fűtés költsége ma", e: ft(ko), ent: c.futes_koltseg });
          if (fo) r.push({ c: "Fűtés fogyasztása", e: `${szam(fo.state, 2)} ${fo.attributes.unit_of_measurement || ""}`, ent: c.futes_fogyasztas });
          const gaz = fk.find((x) => x.kozmu === "gaz");
          (gaz?.reszszamlak || []).forEach((rs) => r.push({ c: `Részszámla: ${rs.nev}`, e: `${szam(rs.honap_mennyiseg, 2)} ${rs.egyseg} · ${ft(rs.honap_koltseg_ft)}`, al: `a gáz ${szam(rs.reszarany, 1)} %-a ebben a hónapban` }));
        } else r.push({ c: "Termosztát", e: "nincs", al: "bármely fűtő termosztát (climate) megadható: futes:", halvany: true });
        const gz = this._gaz();
        if (!hc && gz) {
          const eg = gz.egyseg || "m³";
          r.push({ fej: `${/^g[áa]z$/i.test(gz.nev) ? "Gáz" : "Gáz – " + gz.nev} (Rezsikövető)` });
          if (gz.eddig_mennyiseg != null) r.push({ c: "E hónapban eddig", e: `${szam(gz.eddig_mennyiseg, 1)} ${eg} · ${ft(gz.eddig_ft)}`, al: gz.idoszak ? `${datum(gz.idoszak[0])} óta` : null });
          if (gz.varhato_mennyiseg != null) r.push({ c: "Várható a hónapban", e: `${szam(gz.varhato_mennyiseg, 0)} ${eg} · ${ft(gz.varhato_ft)}` });
          if (gz.aktualis_ar) r.push({ c: "Mostani ár", e: `${szam(gz.aktualis_ar, 2)} Ft/${eg}` });
          if (gz.hatralevo_keret_mert != null) r.push({ c: "Kedvezményes keretből hátra", e: `${szam(gz.hatralevo_keret_mert, 0)} ${gz.mert_egyseg || eg}` });
        }
        if (kl) {
          const a = kl.attributes;
          r.push({ fej: a.friendly_name || "Klíma" });
          r.push({ c: "Most", e: this._klimaSzoveg(kl), ent: c.klima_teljesitmeny || c.klima, jo: this._klimaMegy(kl) });
          r.push({ c: "Bent", e: `${szam(a.current_temperature, 1)} °C` });
          if (a.temperature != null) r.push({ c: "Cél", e: `${szam(a.temperature, 1)} °C` });
        }
        const boj = eszk.filter(([, e]) => e.tipus === "bojler");
        if (boj.length) { boj.forEach(([n, e]) => r.push({ fej: `Melegvíz – ${n}`, }, { c: "Víz most", e: e.homerseklet != null ? `${szam(e.homerseklet, 1)} °C` : "–" }, { c: "Cél", e: e.cel_c != null ? `${szam(e.cel_c, 0)} °C${e.legionella_ciklus ? " (legionella)" : ""}` : "–" })); eszkSorok(boj); }
        else { r.push({ fej: "Melegvíz" }); r.push({ c: "Forrás", e: c.melegviz || "nincs megadva" }); }
        if (!hc) {
          r.push({ fej: "HC Thermostattal ezek is lennének" });
          [["Miért fűt – magyarázat", "a döntés indoka szövegesen"], ["Hőigény", "%, a szabályozó kimenete"], ["A fűtés mai költsége és fogyasztása", "Ft és m³, a kazán égési idejéből"],
            ["A gáz szétosztása", "fűtés és melegvíz részszámlára"], ["Időjárás-követő, árkövető előfűtés", "ablaknyitás-, jelenlét-figyelés"]]
            .forEach(([cc, al]) => r.push({ c: cc, al, e: "", halvany: true }));
        }
        break;
      }
      case "mero": {
        const wk = (x) => { const v = parseFloat(x.s); if (isNaN(v)) return null; const u = (x.a?.unit_of_measurement || S[c.haz_teljesitmeny]?.attributes.unit_of_measurement || "").toLowerCase(); return u === "w" ? v / 1000 : v; };
        r.push({ graf: this._elo ? vonalGraf([{ pts: this._sor(c.haz_teljesitmeny, wk), szin: "#2ee6e6", lepcso: true }], { egys: "kW", tizedes: 1 }) : null,
          jel: "Ház teljesítménye, elmúlt 24 óra (kW)", ures: "Nincs előzmény" });
        const hz = this._kw("haz_teljesitmeny");
        r.push({ c: "Ház most", e: hz !== null ? `${szam(hz, 2)} kW` : "–", ent: c.haz_teljesitmeny });
        if (u?.haz_kw != null) r.push({ c: "Ütemező mérője", e: `${szam(u.haz_kw, 2)} kW`, al: "a saját futó eszközei nélkül" });
        if (u) r.push({ c: "Napelem-többlet", e: `${szam(u.tobblet_kw || 0, 2)} kW` });
        fk.filter((f) => ["villany", "gaz", "viz"].includes(f.kozmu)).forEach((f) => {
          r.push({ fej: f.nev });
          r.push({ c: "Elszámolási időszakban eddig", e: `${szam(f.eddig_mennyiseg, 1)} ${f.egyseg}` });
          r.push({ c: "Várható az időszak végéig", e: `${szam(f.varhato_mennyiseg, 1)} ${f.egyseg}` });
        });
        break;
      }
      case "halozat": {
        const ag = c.argorbe && S[c.argorbe];
        if (ag?.attributes?.pontok) r.push({ graf: oszlopGraf(ag.attributes.pontok.map((q) => ({ t: new Date(q.t).getTime(), v: q.ar == null ? null : Number(q.ar) })), Date.now()),
          jel: `${ag.attributes.friendly_name || "Árgörbe"} – a következő órák ára (Ft/kWh); zöld: legolcsóbb, piros: legdrágább`, ures: "Nincs árgörbe" });
        villany.forEach((f) => {
          const a = f.argorbe || {};
          r.push({ fej: f.nev });
          r.push({ c: "Ár most", e: `${szam(a.most ?? f.aktualis_ar, 2)} Ft/kWh` });
          if (a.min_24h != null) r.push({ c: "Következő 24 óra", e: a.max_24h - a.min_24h < 0.01 ? "egyenletes" : `${szam(a.min_24h, 2)} – ${szam(a.max_24h, 2)} Ft/kWh`, al: a.atlag_24h != null ? `átlag ${szam(a.atlag_24h, 2)} Ft/kWh` : null });
          if (a.forras) r.push({ c: "Árforrás", e: ARFORRAS[a.forras] || a.forras, al: a.ig ? `érvényes ${nap(a.ig)} ${ido(a.ig)}-ig` : null });
          if (f.hatralevo_keret) r.push({ c: "Hátralévő kedvezményes keret", e: `${szam(f.hatralevo_keret, 0)} ${f.keret_egyseg || "kWh"}`, al: f.varhato_keretatlepes ? `várható keretátlépés: ${datum(f.varhato_keretatlepes)}` : null, rossz: !!f.varhato_keretatlepes });
          if (f.piaci_ar) r.push({ c: "Keret fölötti (piaci) ár", e: `${szam(f.piaci_ar, 2)} Ft/kWh` });
        });
        if (!villany.length) r.push({ c: "Nincs villanyfiók árgörbével", e: "" });
        break;
      }
      case "korlat": {
        const wk2 = (x) => { const v = parseFloat(x.s); if (isNaN(v)) return null; const u = (x.a?.unit_of_measurement || S[c.haz_teljesitmeny]?.attributes.unit_of_measurement || "").toLowerCase(); return u === "w" ? v / 1000 : v; };
        r.push({ graf: this._elo ? vonalGraf([{ pts: this._sor(c.haz_teljesitmeny, wk2), szin: "#2ee6e6", lepcso: true }], { egys: "kW", hatar: u?.korlat_kw ?? null, tizedes: 1 }) : null,
          jel: "Ház teljesítménye az elmúlt 24 órában, a korláttal", ures: "Nincs előzmény" });
        r.push({ c: "Korlát (kismegszakító)", e: u?.korlat_kw ? `${szam(u.korlat_kw, 2)} kW` : "–" });
        r.push({ c: "Ház most", e: u?.haz_kw != null ? `${szam(u.haz_kw, 2)} kW` : "–" });
        r.push({ c: "Szabad most", e: this._num("szabad_teljesitmeny") !== null ? `${szam(this._num("szabad_teljesitmeny"), 2)} kW` : "–", ent: c.szabad_teljesitmeny, jo: true });
        if (eszk.length) { r.push({ fej: "Ütemezett fogyasztók teljesítménye" }); eszk.forEach(([n, e]) => r.push(e.kulso ? { c: n, e: e.kulso.szunet ? "szünetel" : `${szam(e.kulso.kw, 2)} kW`, al: `ütemezésen kívül, ${ido(e.kulso.kezdes)} óta`, jo: true }
          : { c: n, e: e.kw_negyed?.length ? `${szam(Math.max(...e.kw_negyed), 1)} kW` : "–", al: e.kezdes ? `${ido(e.kezdes)} – ${ido(e.vege)}` : null })); }
        r.push({ fej: "Hogyan működik" }); r.push({ c: "Az ütemező csak annyit indít egyszerre, amennyi a szabad teljesítménybe belefér; az autótöltő árama ehhez igazodik.", e: "" });
        break;
      }
      case "szamla": {
        const hb = h && this._hitelBontas(h);
        if (hb) {
          // 1.9.2: rezsi és hitel/lízing külön, alul együtt
          const { rezsi: rz, hitel: hi } = hb;
          r.push({ fej: `${h.nev} · rezsi` });
          const thR = this._targyhoOssz(fk.filter((f) => !hi.fiokok.includes(f)), "rezsi");
          if (thR) r.push(thR); else {
            r.push({ c: "Várható ebben az időszakban", e: ft(rz.varhato_ft) });
            r.push({ c: "Eddig", e: ft(this._eddig(h)), al: "a fix díjas fiókok (havi-, negyedéves díj) nélkül" }); }
          if (!mas) r.push({ c: "Fizetendő", e: ft(rz.fizetendo_ft), al: rz.hatarido ? `legközelebbi határidő: ${datum(rz.hatarido)}` : null, rossz: rz.lejart_ft > 0 });
          if (!mas && rz.lejart_ft) r.push({ c: "Lejárt", e: ft(rz.lejart_ft), rossz: true });
          r.push({ fej: hi.nev });
          const thH = this._targyhoOssz(hi.fiokok, hi.resz_cimke);
          r.push(thH || { c: hi.havi_cimke, e: ft(hi.havi_ft) });
          if (!mas) r.push({ c: "Fizetendő", e: ft(hi.fizetendo_ft), al: hi.hatarido ? `esedékes: ${datum(hi.hatarido)}` : null, rossz: hi.lejart_ft > 0 });
          if (!mas && hi.lejart_ft) r.push({ c: "Lejárt", e: ft(hi.lejart_ft), rossz: true });
          r.push({ fej: "Együtt" });
          const thE = thR && thH ? this._targyhoOssz(fk, "együtt") : null;
          r.push(thE ? { ...thE, al: `rezsi ${ft(thR.ossz)} + ${hi.resz_cimke} ${ft(thH.ossz)} · ${thE.al}` }
            : { c: "Várható ebben az időszakban", e: ft(rz.varhato_ft + hi.varhato_ft), al: `rezsi ${ft(rz.varhato_ft)} + ${hi.resz_cimke} ${ft(hi.varhato_ft)}` });
          if (!mas) r.push({ c: "Fizetendő", e: ft(h.fizetendo_ft), al: h.kovetkezo_hatarido ? `legközelebbi határidő: ${datum(h.kovetkezo_hatarido)}` : null, rossz: h.lejart_ft > 0 });
        } else if (h) {
          r.push({ fej: h.nev });
          const th = this._targyhoOssz(fk);
          if (th) r.push(th); else {
            r.push({ c: "Várható ebben az időszakban", e: ft(h.varhato_ft) });
            r.push({ c: "Eddig", e: ft(this._eddig(h)), al: "a fix díjas fiókok (havi-, negyedéves díj) nélkül" }); }
          if (!mas) r.push({ c: "Fizetendő", e: ft(h.fizetendo_ft), al: h.kovetkezo_hatarido ? `legközelebbi határidő: ${datum(h.kovetkezo_hatarido)}` : null, rossz: h.lejart_ft > 0 });
          if (!mas && h.lejart_ft) r.push({ c: "Lejárt", e: ft(h.lejart_ft), rossz: true });
        }
        if (h && fk.some((f) => f.targyho !== undefined)) {
          // 1.18.0 (Rezsikövető 2.10.3+): fiókonként a tárgyhónap számlája – megérkezett: normál; még nem érkezett, de
          // e hónapban esedékes: narancs dőlt; több hónapos ütemnél, ha nem ebben a hónapban esedékes: nincs összeg
          r.push({ fej: `Fiókonként · ${this._honapNev(fk.find((f) => f.targyho)?.targyho?.ho)} számla` });
          fk.forEach((f) => r.push(this._targyhoSor(f), ...this._tetelSorok(f)));
          r.push({ c: "", al: `normál: megérkezett számla · narancs dőlt: e hónapban esedékes, még nem érkezett${fk.some((f) => Array.isArray(f.tetelek)) ? " (tételnél: még nem fizetett)" : ""} · zöld pipa: fizetve${fk.some((f) => Array.isArray(f.tetelek)) ? " · behúzva: az előfizetések tételei" : ""}`, e: "", halvany: true });
        } else if (h) {
          r.push({ fej: "Fiókonként · eddig / várható" });
          // 1.3.3: fix díjas fiók (szemétszállítás, távközlés, közös költség): nincs napra arányosított rész, a teljes díj
          const fix = (f) => this._fix(f);
          const utem = (f) => { const i = f.idoszak || []; if (i.length < 2) return "díj";
            const ho = Math.round((new Date(i[1]) - new Date(i[0])) / 2629800000);
            if (f.kozmu === "hitel") return ho === 1 ? "havi törlesztő" : "törlesztő";
            return ho === 1 ? "havidíj" : ho === 3 ? "negyedéves díj" : ho === 12 ? "éves díj" : `${ho} havi díj`; };
          fk.forEach((f) => r.push({ c: f.nev, e: fix(f) ? `${ft(f.varhato_ft)} ${utem(f)}` : `${ft(f.eddig_ft)} / ${ft(f.varhato_ft)}`,
            al: [f.fizetendo_ft ? `fizetendő ${ft(f.fizetendo_ft)}${f.hatarido ? " · " + nap(f.hatarido) : ""}` : null,
              f.kovetkezo_szamla?.datum ? `${f.kozmu === "hitel" ? "következő törlesztő" : "következő számla"} ${nap(f.kovetkezo_szamla.datum)}${f.kovetkezo_szamla.osszeg_ft ? " ~" + ft(f.kovetkezo_szamla.osszeg_ft) : ""}` : null,
              f.varhato_eves_egyenleg_ft ? `várható éves elszámolás ${f.varhato_eves_egyenleg_ft > 0 ? "+" : ""}${ft(f.varhato_eves_egyenleg_ft)}` : null].filter(Boolean).join(" · ") || null,
            rossz: f.lejart_ft > 0 }));
        }
        break;
      }
      case "szerzodes": {
        fk.forEach((f) => {
          r.push({ fej: `${f.nev} · ${KOZMU[f.kozmu] || f.kozmu}` });
          if (Array.isArray(f.tetelek)) {
            // 1.19.0: előfizetéses fiók – a havi díj, a tárgyhavi díj és tételenként a feltételek
            r.push({ c: "Havi díj", e: ft(f.havi_dij_ft || 0), al: `évente ${ft(f.eves_dij_ft || 0)} · ${f.tetelek.length} tétel` });
            if (f.targyho !== undefined) { const ho = this._honapNev(f.targyho?.ho); r.push({ ...this._targyhoSor(f), c: `${ho[0].toUpperCase()}${ho.slice(1)} díj` }); }
            r.push(...this._tetelSorok(f, true));
            return;
          }
          if (f.aktualis_ar) r.push({ c: "Aktuális ár", e: `${szam(f.aktualis_ar, 2)} Ft/${f.egyseg}` });
          if (f.piaci_ar) r.push({ c: "Keret fölötti ár", e: `${szam(f.piaci_ar, 2)} Ft/${f.egyseg}` });
          if (f.hatralevo_keret) r.push({ c: "Hátralévő keret", e: `${szam(f.hatralevo_keret, 0)} ${f.keret_egyseg || ""}`, al: f.hatralevo_keret_mert ? `≈ ${szam(f.hatralevo_keret_mert, 0)} ${f.mert_egyseg}` : null });
          // 1.18.3: a tárgyhavi számla (Rezsikövető 2.10.3+) a Számla felugró logikájával, az időszak eddig / várható helyett
          if (f.targyho !== undefined) { const ho = this._honapNev(f.targyho?.ho); r.push({ ...this._targyhoSor(f), c: `${ho[0].toUpperCase()}${ho.slice(1)} számla` }); }
          else r.push({ c: "Ebben az időszakban", e: `${ft(f.eddig_ft)} / várható ${ft(f.varhato_ft)}` });
        });
        break;
      }
      case "dinamikus": {
        const { d, ent: dEnt } = this._dKul();
        r.push({ c: "D-tarifával 12 hónap alatt", e: d !== null ? `${d > 0 ? "+" : ""}${ft(d)}` : "–", al: "a tarifa-összevetés szerint (utolsó 12 hónap)", ent: dEnt, rossz: d > 0, jo: d < 0 });
        villany.forEach((f) => r.push({ c: `${f.nev} árforrása`, e: ARFORRAS[f.argorbe?.forras] || f.argorbe?.forras || "–" }));
        r.push({ fej: "Mi kellene hozzá" });
        r.push({ c: "Dinamikus (negyedórás) villanyszerződés", e: "nincs" });
        r.push({ c: "A Rezsikövetőben árforrás: MVM / HUPX", e: "" });
        r.push({ c: d > 0 ? "A mostani fogyasztással a D-tarifa drágább lenne." : "A mostani fogyasztással a D-tarifa olcsóbb lehet.", e: "" });
        break;
      }
      case "tarifa": {
        const ta = this._st("tarifa_ajanlo");
        if (ta?.attributes?.tarifak) {
          const a = ta.attributes, jel = a.tarifak[a.jelenlegi];
          Object.entries(a.tarifak).sort((x, y) => x[1] - y[1]).forEach(([kk, v]) => r.push({ c: `${TARIFA[kk] || kk}${kk === a.jelenlegi ? " (mostani)" : ""}${kk === a.legolcsobb ? " – legolcsóbb" : ""}`,
            e: `${ft(v)}/év`, al: kk === a.jelenlegi ? null : `${v - jel > 0 ? "+" : "−"}${ft(Math.abs(v - jel))} a mostanihoz képest`, jo: kk === a.legolcsobb, ent: c.tarifa_ajanlo }));
          r.push({ fej: "Alap" });
          r.push({ c: "Időszak", e: `${datum(a.tol)} – ${datum(a.ig)}` });
          if (a.mennyiseg != null) r.push({ c: "Fogyasztás", e: `${szam(a.mennyiseg, 0)} kWh` });
          if (a.lefedettseg != null) r.push({ c: "Mért adat lefedettsége", e: `${szam(a.lefedettseg, 0)} %` });
        }
        break;
      }
      case "valtas": {
        r.push({ c: "Egyetemes szolgáltatásban (rezsicsökkentett ár) szolgáltatót váltani nem lehet.", e: "" });
        r.push({ c: "Tarifát (A1 / A2 / D) válthatsz", e: "lásd Tarifa-összevetés" });
        const ta = this._st("tarifa_ajanlo");
        if (ta?.attributes?.legolcsobb) r.push({ c: "Javaslat most", e: ta.attributes.legolcsobb === ta.attributes.jelenlegi ? "maradj" : `${TARIFA[ta.attributes.legolcsobb] || ta.attributes.legolcsobb}`, ent: c.tarifa_ajanlo });
        break;
      }
    }
    return r;
  }

  _csempe(t) {
    const sor = (t.sor || []).filter(Boolean).map((s, i) => `<div class="${i ? "kis" : "fo"}">${esc(s)}</div>`).join("");
    return `<div class="csempe ${t.halvany ? "halvany" : ""}" data-k="${t.k}" role="button" tabindex="0" title="Részletek">
      <button class="ikon" data-k="${t.k}" aria-label="${esc(t.cim)} – részletek"><ha-icon icon="${t.ikon}"></ha-icon></button>
      <div class="szoveg"><div class="cim">${esc(t.cim)}</div>${sor}</div></div>`;
  }

  _oszlop(cim, csempek, penz = false) {
    return `<div class="oszlop${penz ? " penz" : ""}"><div class="fej">${cim}</div>${penz ? this._honapSav() : ""}${csempek.map((t) => this._csempe(t)).join("")}</div>`;
  }

  _rajzol() {
    if (!this._hass || !this.shadowRoot) return;
    const en = this._energia(), pe = this._penz();
    ["napelem", "auto", "futes", "mero", "halozat", "korlat"].forEach((k, i) => { en[i].k = k; });
    ["szamla", "szerzodes", "dinamikus", "fogyasztas", "tarifa", "valtas"].forEach((k, i) => { pe[i].k = k; });
    this._csempek = Object.fromEntries([...en, ...pe].map((t) => [t.k, t]));
    const reg = this.shadowRoot.querySelector(".lista")?.scrollTop || 0;
    const autok = Object.values(this._utem?.eszkozok || {}).some((e) => e.tipus === "auto");
    const soc = this._num("akku_soc");
    const van = { pv: this._kw("napelem") !== null, akku: soc !== null, soc: soc !== null ? soc / 100 : null, auto: autok,
      futes: !!this._futesSt(), mero: this._kw("haz_teljesitmeny") !== null, halo: !!this._haz };
    const elerheto = [...en, ...pe].filter((t) => !t.halvany).length;
    const keskeny = this._keskeny ?? this.clientWidth < 620;
    const oszlopok = keskeny
      ? `<div class="fulek"><button data-ful="energia" class="${this._fül === "energia" ? "akt" : ""}">Működés</button><button data-ful="penz" class="${this._fül === "penz" ? "akt" : ""}">Költségek</button></div>
         <div class="racs egy">${this._fül === "energia" ? this._oszlop("Mi történik a házban", en) : this._oszlop("Mibe kerül", pe, true)}</div>`
      : `<div class="racs">${this._oszlop("Mi történik a házban", en)}${this._oszlop("Mibe kerül", pe, true)}</div>`;
    const vez = Object.values(this._utem?.vezerles || {}).some(Boolean);
    this.shadowRoot.innerHTML = `<style>${STILUS}</style><ha-card class="${this._c.teljes ? "teljes" : ""}">
      <div class="cimsor"><div class="nagy"><span class="feher">Ház</span><span class="zold"> és rezsi</span></div>
        <div class="alcim"><span class="vonal"></span>${esc(this._c.haztartas || this._haz?.nev || "Otthon")} · mi történik, és mibe kerül<span class="vonal"></span></div></div>
      ${this._c.kep ? `<div class="foto"><img src="${esc(this._c.kep)}" alt=""></div>` : this._haz_svg(van)}
      ${oszlopok}
      <div class="figyelo"><ha-icon icon="mdi:monitor-dashboard"></ha-icon><span>Valós idejű felügyelet · ${elerheto}/12 funkció aktív · ${vez ? "ütemező vezérel" : "ütemező árnyéküzemben"} · ${this._frissitve ? "frissítve " + this._frissitve.toLocaleTimeString("hu-HU", { hour: "2-digit", minute: "2-digit" }) : "betöltés…"}</span></div>
      <div class="szlogen">Több saját energia. Kevesebb rezsi.</div>
      <div class="lab">Helyben fut – felhő csak ahol kell</div>
      ${this._nyitott ? this._ablak(this._nyitott) : ""}
    </ha-card>`;
    this.shadowRoot.querySelectorAll("[data-ful]").forEach((b) => b.addEventListener("click", () => { this._fül = b.dataset.ful; this._rajzol(); }));
    this.shadowRoot.querySelectorAll(".honapsav [data-ho]").forEach((b) => b.addEventListener("click", (ev) => {
      ev.stopPropagation(); const n = Number(b.dataset.ho);
      if (n) this._honapLep(n); else if (this._honap) { this._honap = null; this._rajzol(); } }));
    /* 1.21.0: a Költségek oszlopon jobbra-balra húzás = előző / következő hónap (balra húzva a következő) */
    const po = this.shadowRoot.querySelector(".oszlop.penz");
    if (po && this._lapozhato()) {
      let x0 = null, y0 = 0;
      po.addEventListener("touchstart", (ev) => { const t = ev.touches[0]; x0 = t.clientX; y0 = t.clientY; }, { passive: true });
      po.addEventListener("touchend", (ev) => {
        if (x0 === null) return; const t = ev.changedTouches[0], dx = t.clientX - x0, dy = t.clientY - y0; x0 = null;
        if (Math.abs(dx) > 50 && Math.abs(dx) > 1.5 * Math.abs(dy)) { this._huzva = Date.now(); this._honapLep(dx < 0 ? 1 : -1); }
      }, { passive: true });
    }
    this.shadowRoot.querySelectorAll(".csempe[data-k]").forEach((el) => {
      const nyit = (ev) => { ev.stopPropagation(); if (this._huzva && Date.now() - this._huzva < 500) return; this._urlapMegse(true); this._nyitott = el.dataset.k; this._rajzol();
        const c = this._c, kell = { futes: [this._futesId()], mero: [c.haz_teljesitmeny], korlat: [c.haz_teljesitmeny] }[this._nyitott];
        if (kell) this._elozmeny(kell);
        if (this._nyitott === "napelem" && this._csempek?.napelem?.halvany && this._szimVan() && !this._szimAllapot().e && !this._szim.tolt) this._szimFuttat(); };
      el.addEventListener("click", nyit);
      el.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); nyit(ev); } });
    });
    this.shadowRoot.querySelectorAll("[data-bezar]").forEach((el) => el.addEventListener("click", () => { this._urlapMegse(true); this._nyitott = null; this._rajzol(); }));
    this.shadowRoot.querySelectorAll("[data-urlap]").forEach((el) => el.addEventListener("click", (ev) => { ev.stopPropagation(); this._urlapIndit(el.dataset.urlap === "uj" ? null : el.dataset.urlap); }));
    this.shadowRoot.querySelectorAll("[data-torol-al]").forEach((el) => el.addEventListener("click", (ev) => { ev.stopPropagation(); this._torlesIndit(el.dataset.torolAl, el.dataset.torolNev); }));
    this.shadowRoot.querySelector("[data-torles-ok]")?.addEventListener("click", () => this._torlesKuld());
    this.shadowRoot.querySelector("[data-urlap-megse]")?.addEventListener("click", () => this._urlapMegse());
    this.shadowRoot.querySelector("[data-urlap-vissza]")?.addEventListener("click", () => { this._urlap = null; this._rajzol(); });
    this.shadowRoot.querySelector("[data-urlap-kuld]")?.addEventListener("click", () => this._urlapKuld());
    this._urlapEsemenyek();
    this._szimEsemenyek();
    this.shadowRoot.querySelectorAll("[data-kapcsol]").forEach((el) => el.addEventListener("click", async (ev) => {
      ev.stopPropagation(); el.disabled = true;
      try { await this._hass.callService("switch", "toggle", { entity_id: el.dataset.kapcsol }); } catch (e) { /* a következő frissítés úgyis mutatja */ }
      setTimeout(() => this._betolt(), 1500);
    }));
    this.shadowRoot.querySelectorAll(".lista [data-ent]").forEach((el) => el.addEventListener("click", () => {
      this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: el.dataset.ent } }));
    }));
    const l = this.shadowRoot.querySelector(".lista");
    if (l && reg) {
      // a ha-card tartalma csak a saját (aszinkron) kirajzolása után kap magasságot: addig a görgetés nem állítható
      l.scrollTop = reg;
      const kartya = this.shadowRoot.querySelector("ha-card");
      Promise.resolve(kartya?.updateComplete).then(() => { if (l.isConnected) l.scrollTop = reg; });
      requestAnimationFrame(() => { if (l.isConnected && l.scrollTop !== reg) l.scrollTop = reg; });
    }
  }
}

const STILUS = `
:host{display:block}
ha-card{background:radial-gradient(120% 80% at 50% 0%,#17345f 0%,#0b1b33 55%,#081428 100%);color:#fff;border-radius:18px;overflow:hidden;padding:14px 14px 12px;border:1px solid rgba(46,230,230,.18)}
.cimsor{text-align:center;margin-bottom:2px}.nagy{font-size:34px;font-weight:900;letter-spacing:.5px;line-height:1.05}
.feher{color:#fff}.zold{background:linear-gradient(90deg,#8cff6b,#2ee6e6);-webkit-background-clip:text;background-clip:text;color:transparent}
.alcim{display:flex;align-items:center;justify-content:center;gap:10px;font-size:15px;font-weight:600;opacity:.92;margin-top:4px}
.vonal{display:inline-block;width:34px;height:2px;background:linear-gradient(90deg,#8cff6b,#2ee6e6);border-radius:2px}
.foto{margin:6px -14px 8px;position:relative}.foto img{display:block;width:100%;max-height:340px;object-fit:cover;object-position:50% 60%;-webkit-mask-image:linear-gradient(to bottom,transparent 0,#000 14%,#000 72%,transparent 100%);mask-image:linear-gradient(to bottom,transparent 0,#000 14%,#000 72%,transparent 100%)}
ha-card.teljes{max-width:1180px;margin:0 auto;min-height:calc(100vh - var(--header-height,56px) - 16px);box-sizing:border-box;padding:18px 22px 16px}
ha-card.teljes .foto{margin:6px -22px 10px}ha-card.teljes .foto img{max-height:420px}
@media (min-width:900px){ha-card.teljes .nagy{font-size:48px}ha-card.teljes .alcim{font-size:18px}ha-card.teljes .cim{font-size:17px}ha-card.teljes .fo{font-size:14.5px}ha-card.teljes .kis{font-size:13px}ha-card.teljes .fej{font-size:18px}ha-card.teljes .ikon{flex-basis:54px;height:54px}ha-card.teljes .szlogen{font-size:24px}}
.haz{width:100%;max-width:760px;max-height:230px;height:auto;display:block;margin:4px auto 6px}
.haz .ln{fill:none;stroke:#cfe9ff;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;opacity:.85}.haz .vast{stroke-width:3}
.haz .szaggat{stroke-dasharray:5 5}
.haz .on .ln,.haz .on{opacity:1}.haz .off{opacity:.22;filter:grayscale(1)}
.haz .pv{fill:#1c4f8c;stroke:#2ee6e6;stroke-width:2}.haz .pvr{stroke:#2ee6e6;stroke-width:1;opacity:.6}
.haz .lang{fill:#ffb347;stroke:#ff8a00;stroke-width:1.5}
.haz .ablak{fill:#ffcf73;stroke:#cfe9ff;stroke-width:2;opacity:.9}
.haz .rad{fill:none;stroke:#ff8a65;stroke-width:2}
.haz .akku{fill:#0f2a4a;stroke:#8cff6b;stroke-width:2}.haz .tolt{fill:#8cff6b}
.haz .mero{stroke:#2ee6e6}
.haz .auto{fill:#dfe8f2;stroke:#cfe9ff;stroke-width:2}.haz .kerek{fill:#0b1b33;stroke:#cfe9ff;stroke-width:2}.haz .tolto{fill:#0f2a4a;stroke:#8cff6b;stroke-width:2}
.racs{display:grid;grid-template-columns:1fr 1fr;gap:12px}.racs.egy{grid-template-columns:1fr}
.oszlop{border:1.5px solid rgba(46,230,230,.55);border-radius:16px;background:rgba(8,22,44,.55);padding:0 10px 6px;box-shadow:0 0 18px rgba(46,230,230,.12) inset}
.honapsav{display:flex;align-items:center;justify-content:space-between;gap:6px;margin:0 0 6px}
.honapsav button{background:none;border:0;color:#cfe9ff;cursor:pointer;padding:4px;border-radius:10px;display:flex;align-items:center;justify-content:center;font:inherit}
.honapsav button[disabled]{opacity:.25;cursor:default}.honapsav button:not([disabled]):hover{background:rgba(46,230,230,.12)}
.honapsav .honev{flex:1;flex-direction:column;line-height:1.15}.honapsav .honev[disabled]{opacity:1}
.honapsav .honev b{font-size:15px;color:#fff}.honapsav .honev small{font-size:11.5px;opacity:.75}
.oszlop.penz{touch-action:pan-y}
.fej{margin:0 -10px 6px;padding:9px 10px;border-radius:14px 14px 18px 18px;background:linear-gradient(90deg,#8cff6b,#2ee6e6);color:#06162b;font-weight:900;text-align:center;font-size:15.5px;letter-spacing:.3px;text-transform:uppercase}
.csempe{display:flex;gap:12px;align-items:center;padding:9px 2px;border-bottom:1px solid rgba(207,233,255,.12);cursor:default}
.csempe:last-child{border-bottom:none}.csempe[data-ent]{cursor:pointer}
.ikon{flex:0 0 46px;height:46px;border-radius:12px;border:2px solid #2ee6e6;display:flex;align-items:center;justify-content:center;background:rgba(46,230,230,.07);box-shadow:0 0 10px rgba(46,230,230,.25)}
.ikon ha-icon{--mdc-icon-size:26px;color:#8cff6b}
.szoveg{min-width:0}.cim{font-weight:800;font-size:15px;line-height:1.2}.fo{font-size:13px;color:#d7f3ff;margin-top:2px}.kis{font-size:12px;color:#9fb8d0;margin-top:1px}
.halvany{opacity:.38;filter:grayscale(.9)}.halvany .ikon{box-shadow:none}
.fulek{display:flex;gap:8px;margin:2px 0 10px}.fulek button{flex:1;border:1.5px solid #2ee6e6;background:transparent;color:#fff;border-radius:999px;padding:7px;font-weight:800;font-size:14px;cursor:pointer}
.fulek button.akt{background:linear-gradient(90deg,#8cff6b,#2ee6e6);color:#06162b;border-color:transparent}
.figyelo{display:flex;align-items:center;justify-content:center;gap:10px;margin:12px 0 8px;font-size:13px;color:#cfe9ff;text-align:center}
.figyelo ha-icon{color:#8cff6b;--mdc-icon-size:26px}
.szlogen{border-radius:999px;background:linear-gradient(90deg,#8cff6b,#2ee6e6);color:#06162b;font-weight:900;text-align:center;font-size:18px;padding:9px 12px}
.lab{text-align:center;font-size:13px;font-weight:600;margin-top:7px;opacity:.85}
.csempe{border-radius:10px;transition:background .15s}.csempe:hover{background:rgba(46,230,230,.06)}
button.ikon{cursor:pointer;padding:0;font:inherit;transition:transform .1s,box-shadow .15s}button.ikon:hover{box-shadow:0 0 16px rgba(140,255,107,.55)}button.ikon:active{transform:scale(.94)}
.csempe{cursor:pointer!important}
.hatter{position:fixed;inset:0;background:rgba(3,10,22,.66);backdrop-filter:blur(3px);z-index:20}
.p-ablak{position:fixed;left:50%;top:50%;transform:translate(-50%,-50%);z-index:21;width:min(560px,94vw);max-height:86vh;display:flex;flex-direction:column;
  background:radial-gradient(120% 80% at 50% 0%,#17345f 0%,#0b1b33 60%,#081428 100%);border:1.5px solid rgba(46,230,230,.6);border-radius:18px;box-shadow:0 0 30px rgba(46,230,230,.25);color:#fff;overflow:hidden}
.p-ablak.nagy-p{width:min(680px,94vw)}
.p-fej{display:flex;align-items:center;gap:12px;padding:10px 12px;background:linear-gradient(90deg,#8cff6b,#2ee6e6);color:#06162b;font-weight:900;font-size:17px;text-transform:uppercase;letter-spacing:.3px}
.p-fej span{flex:1}.ikon.kicsi{flex:0 0 36px;height:36px;border-color:#06162b;background:rgba(6,22,43,.12);box-shadow:none}.ikon.kicsi ha-icon{color:#06162b;--mdc-icon-size:22px}
.x{background:none;border:none;color:#06162b;cursor:pointer;padding:4px;border-radius:8px}.x:hover{background:rgba(6,22,43,.15)}
.p-nincs{padding:8px 14px;font-size:13px;color:#ffd27a;background:rgba(255,190,80,.08);border-bottom:1px solid rgba(255,190,80,.2)}
.lista{overflow:auto;padding:4px 14px 8px}
.p-csop{margin:12px 0 2px;font-size:12px;font-weight:800;text-transform:uppercase;letter-spacing:.6px;color:#8cff6b}
.p-sor{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:8px 2px;border-bottom:1px solid rgba(207,233,255,.1);font-size:14px}
.p-sor.behuz{padding-left:20px;font-size:13px;border-bottom-style:dashed}.p-sor.behuz .p-c{opacity:.9}
.p-sor.kat{cursor:pointer;border-radius:8px}.p-sor.kat:hover{background:rgba(46,230,230,.08)}
.p-c{color:#d7f3ff;min-width:0}.p-al{font-size:12px;color:#9fb8d0;margin-top:2px}
.p-e{font-weight:800;white-space:nowrap;text-align:right;display:flex;align-items:center;gap:2px}.p-e ha-icon{--mdc-icon-size:18px;color:#2ee6e6}
.p-e.jo{color:#8cff6b}.p-e.rossz{color:#ff8a65}.p-e.varhato{color:#ffb74d;font-style:italic;font-weight:700}.p-e ha-icon.pipa{color:#8cff6b;margin-right:4px}
.p-lab{padding:7px 14px 10px;font-size:11.5px;color:#9fb8d0;border-top:1px solid rgba(207,233,255,.1)}
.p-graf{margin:10px 0 4px;padding:8px 6px 4px;border-radius:12px;background:rgba(8,22,44,.6);border:1px solid rgba(46,230,230,.25)}
.p-graf.ures{font-size:12.5px;color:#9fb8d0;text-align:center;padding:14px}
.graf{width:100%;height:auto;display:block}.graf .gt{fill:#9fb8d0;font-size:10.5px}.graf .gt.piros{fill:#ff8a65}.graf .racsv{stroke:rgba(207,233,255,.15)}
.p-leiras{font-size:12.5px;color:#9fb8d0;padding:8px 2px 4px;line-height:1.45}.urlap-hely{padding:4px 0 8px}
.mz-blokk{margin-top:10px;padding:12px;border-radius:14px;background:rgba(8,22,44,.45);border:1px solid rgba(46,230,230,.16)}
.mz-fej{font-size:11.5px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#8cff6b;margin-bottom:10px}
.mz-racs{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px 14px}
.mz{display:flex;flex-direction:column;gap:5px;min-width:0;position:relative}.mz.teljes{grid-column:1/-1}
.mz-c{font-size:13px;font-weight:600;color:#cfe9ff}.mz-c em{color:#ff8a65;font-style:normal;margin-left:2px}
.mz-s{font-size:11.5px;color:#9fb8d0;line-height:1.35}.mz-h{font-size:11.5px;color:#ff8a65}.mz-id{font-size:11px;color:#9fb8d0;font-family:ui-monospace,monospace;min-height:0}
.mz-doboz{display:flex;align-items:center;gap:6px;padding:0 10px;height:44px;border-radius:12px;background:rgba(6,18,38,.85);border:1px solid rgba(207,233,255,.18);transition:border-color .15s,box-shadow .15s}
.mz-doboz:focus-within{border-color:#2ee6e6;box-shadow:0 0 0 3px rgba(46,230,230,.16)}.mz-doboz.hibas{border-color:#ff8a65}
.mz-doboz ha-icon{--mdc-icon-size:19px;color:#9fb8d0;flex:none}
.mz-in{flex:1;min-width:0;height:100%;background:none;border:none;outline:none;color:#fff;font:inherit;font-size:15px;color-scheme:dark}
.mz-in::placeholder{color:#6f8aa6}
.mz-in.ido{font-variant-numeric:tabular-nums;font-weight:600;letter-spacing:.04em}.szamlalo{padding:0 4px}.szamlalo .szam{text-align:center;font-variant-numeric:tabular-nums;font-weight:600}
.lep{flex:none;width:34px;height:34px;border-radius:10px;border:none;background:rgba(46,230,230,.12);color:#2ee6e6;font-size:20px;line-height:1;cursor:pointer}
.lep:hover{background:rgba(46,230,230,.24)}.egys{font-size:13px;color:#9fb8d0;flex:none}
.valaszto{display:grid;grid-template-columns:repeat(auto-fit,minmax(118px,1fr));gap:8px}
.vl{display:flex;flex-direction:column;align-items:center;gap:6px;padding:12px 6px;border-radius:14px;border:1px solid rgba(207,233,255,.18);background:rgba(6,18,38,.85);color:#cfe9ff;font:inherit;font-size:12.5px;cursor:pointer;text-align:center}
.vl ha-icon{--mdc-icon-size:28px;color:#9fb8d0}.vl:hover{border-color:rgba(46,230,230,.5)}
.vl.be{border-color:#8cff6b;background:rgba(140,255,107,.1);box-shadow:0 0 14px rgba(140,255,107,.18)}.vl.be ha-icon{color:#8cff6b}
.kp-sor{width:100%;display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border-radius:12px;border:1px solid rgba(207,233,255,.18);background:rgba(6,18,38,.85);font:inherit;cursor:pointer;text-align:left}
.kp-sor .mz-c{display:flex;flex-direction:column;gap:3px}.kp-sor small{font-size:11.5px;font-weight:400;color:#9fb8d0}
.csuszka{flex:none;width:44px;height:24px;border-radius:12px;background:rgba(207,233,255,.18);position:relative;transition:background .15s}
.csuszka i{position:absolute;top:3px;left:3px;width:18px;height:18px;border-radius:50%;background:#cfe9ff;transition:left .15s}
.kp-sor.be .csuszka{background:#8cff6b}.kp-sor.be .csuszka i{left:23px;background:#06162b}
.torol[hidden]{display:none}.torol{flex:none;border:none;background:none;padding:0;cursor:pointer;display:flex}.torol ha-icon{color:#9fb8d0}
.ent-lista{position:absolute;left:0;right:0;top:72px;z-index:5;max-height:260px;overflow:auto;border-radius:12px;background:#0a1d38;border:1px solid rgba(46,230,230,.4);box-shadow:0 12px 30px rgba(0,0,0,.5)}
.ent-el{padding:8px 12px;cursor:pointer;display:flex;flex-direction:column;gap:2px;border-bottom:1px solid rgba(207,233,255,.06)}
.ent-el span{font-size:14px;color:#fff}.ent-el small{font-size:11px;color:#9fb8d0;font-family:ui-monospace,monospace}
.ent-el:hover,.ent-el.be{background:rgba(46,230,230,.12)}.ent-ures{padding:10px 12px;font-size:13px;color:#9fb8d0}
.p-gombok{display:flex;gap:8px;padding:6px 0 8px;flex-wrap:wrap}
.kapcs{flex:1 1 140px;display:flex;align-items:center;gap:8px;padding:8px 10px;border-radius:12px;border:1px solid rgba(207,233,255,.25);background:rgba(8,22,44,.6);color:#cfe9ff;font:inherit;cursor:pointer;text-align:left}
.kapcs span{display:flex;flex-direction:column}.kapcs b{font-size:13.5px}.kapcs small{font-size:11px;color:#9fb8d0}
.kapcs.be{border-color:#8cff6b;background:rgba(140,255,107,.12)}.kapcs.be ha-icon{color:#8cff6b}.kapcs:disabled{opacity:.5}
.graf .tg{fill:#9fb8d0;font-size:15px}.graf .tg.fo{fill:#cfe9ff;font-weight:600}.graf .tg.piros{fill:#ff8a65}.graf .tg.kulso{fill:#fff;font-size:13px}.graf .sav{fill:rgba(207,233,255,.06)}
.p-jel{font-size:11.5px;color:#9fb8d0;padding:2px 4px 2px}
.szim .mz-blokk:first-of-type{margin-top:4px}.szim-v{grid-template-columns:repeat(auto-fit,minmax(92px,1fr))}.szim-v .vl{padding:9px 4px}.szim-v .vl ha-icon{--mdc-icon-size:22px}
.sz-racs{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin:6px 0 4px;transition:opacity .2s}.sz-racs.tolt{opacity:.55}
.sz-d{padding:10px 12px;border-radius:12px;background:rgba(8,22,44,.6);border:1px solid rgba(46,230,230,.25)}.sz-d.jo{border-color:rgba(140,255,107,.55)}
.sz-c{font-size:11.5px;color:#9fb8d0;text-transform:uppercase;letter-spacing:.05em;font-weight:700}.sz-v{font-size:20px;font-weight:900;margin-top:3px}.sz-d.jo .sz-v{color:#8cff6b}.sz-al{font-size:11.5px;color:#9fb8d0;margin-top:2px}
.pt{display:inline-block;width:9px;height:9px;border-radius:2px;margin:0 3px 0 8px;vertical-align:middle}
`;

if (!customElements.get("haz-es-rezsi-kartya")) customElements.define("haz-es-rezsi-kartya", EnergiaKozpontKartya);
/* a régi típusnév is marad, hogy a meglévő vezérlőpultok ne törjenek el */
if (!customElements.get("energia-kozpont-kartya")) customElements.define("energia-kozpont-kartya", class extends EnergiaKozpontKartya {});
window.customCards = window.customCards || [];
window.customCards.push({ type: "haz-es-rezsi-kartya", name: "Ház és rezsi", description: "Működés és költségek egy kártyán – Rezsikövető, Energia-ütemező, bármely termosztát", preview: true });
console.info(`%c HÁZ ÉS REZSI %c ${VERZIO} `, "background:#2ee6e6;color:#06162b;font-weight:700", "");
