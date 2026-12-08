/* PROYECTO: Diputado de Distrito
 * CLASE: prueba de fallos de red del Explorar de la V4 (T-537, F-7 de T-509)
 * VERSIÓN: 1.0.0 · FECHA: 2026-11-28 · ESTADO: candidato · ANTERIOR: (ninguna)
 * CAMBIOS: 1.0.0: un fallo de red de una provincia no se muestra como «sin distrito certificado»; «Reintentar» la pinta; la petición colgada avisa a los 20 s.
 *   Arnés: mismo navegador simulado que pruebas/tests/test_visor_v4_explorar.js, sin datos de doble vuelta. Esperados: literales. */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path"), vm = require("node:vm");
const ROOT = path.resolve(__dirname, "../..");
const source = fs.readFileSync(path.join(ROOT, "web/visor/v4/mapa/explorar.js"), "utf8");
const dvSource = fs.readFileSync(path.join(ROOT, "web/visor/v4/mapa/dv.js"), "utf8");
const provincias = JSON.parse(fs.readFileSync(path.join(ROOT, "web/visor/v2/datos/provincias.json"), "utf8"));
const comunidades = JSON.parse(fs.readFileSync(path.join(ROOT, "web/visor/v2/datos/comunidades.json"), "utf8"));
const index = JSON.parse(fs.readFileSync(path.join(ROOT, "datos/abiertos/INDEX.json"), "utf8"));
const NAC = Object.keys(index.territorios).filter(k => /^nac\d{2}$/.test(k)).sort();
assert.equal(NAC.length, 52);
const sq = (x, y) => ({ type: "Polygon", coordinates: [[[x, y], [x + .01, y], [x + .01, y + .01], [x, y + .01], [x, y]]] });
const fixtures = {};
NAC.forEach((k, n) => { const t = index.territorios[k];
  fixtures["../datos/" + t.geojson.ruta] = { type: "FeatureCollection",
    features: t.distritos.map((x, j) => ({ type: "Feature", geometry: sq(n, j * .02), properties: { distrito: x.distrito, district_pop: x.poblacion, section_count: 1 } })) }; });
Object.assign(fixtures, {
  "../v2/datos/provincias.json": provincias, "../v2/datos/comunidades.json": comunidades, "../datos/INDEX.json": index,
  "../v2/datos/secciones/INDEX.json": { provincias: {} }, "../v2/datos/territorial.json": { provincias: {} }, "calendario.json": {}
});
const clave = nombre => { const e = Object.entries(index.territorios).find(([, v]) => v.provincia === nombre); assert.ok(e, nombre); return e[0]; };
const ruta = k => "../datos/" + index.territorios[k].geojson.ruta;
const el = {}, group = {};
function element(id) {
  if (id === "level" && !el[id]) el[id] = { id, value: "provincia", options: ["comunidad", "provincia", "distrito"].map(value => ({ value, disabled: false, removeAttribute(k) { delete this[k]; } })) };
  return el[id] || (el[id] = { id, value: "", hidden: false, checked: true, innerHTML: "", textContent: "", dataset: {}, style: {},
    setAttribute(k, v) { this[k] = v; }, addEventListener(k, fn) { this[k] = fn; }, replaceChildren(...c) { this.children = c; },
    appendChild(c) { (this.children ??= []).push(c); return c; }, querySelectorAll() { return []; } });
}
for (const [id, opts] of [["scope", ["nacional", "autonomico"]], ["system", ["proporcional", "mayoritario"]], ["view", ["territorial", "electoral"]], ["regla", ["tres", "dos", "base", "primero"]]])
  group["#" + id + " button"] = opts.map(value => ({ dataset: { value }, setAttribute(k, v) { this[k] = v; } }));
group["[data-panel]"] = ["territorio", "resultados", "comparar", "evolucion"].map(panel => ({ dataset: { panel }, setAttribute(k, v) { this[k] = v; } }));
const doc = { getElementById: element, querySelectorAll: q => group[q] || [], createElement: tag => ({ tag, textContent: "", setAttribute(k, v) { this[k] = v; } }),
  body: { dataset: {} }, documentElement: {} };
let map; const popups = [];
class Popup { constructor(o) { this.o = o; popups.push(this); } setLngLat(l) { this.l = l; return this; } setHTML(h) { this.html = h; return this; } addTo() { return this; } on() {} remove() { this.removed = true; } }
class FakeMap {
  constructor() { this.sources = new Map(); this.layers = new Map(); this.handlers = {}; this.hit = []; this.fitted = 0; map = this; queueMicrotask(() => this.handlers.load?.()); }
  addControl() {} on(ev, ...a) { this.handlers[ev] = a.at(-1); }
  addSource(id, s) { this.sources.set(id, { data: s.data, setData(n) { this.data = n; } }); } getSource(id) { return this.sources.get(id); }
  addLayer(l) { this.layers.set(l.id, { ...l, layout: { visibility: "visible", ...l.layout }, paint: { ...l.paint } }); } getLayer(id) { return this.layers.get(id); }
  getLayoutProperty(id, k) { return this.layers.get(id).layout[k]; } setLayoutProperty(id, k, v) { this.layers.get(id).layout[k] = v; }
  setPaintProperty(id, k, v) { this.layers.get(id).paint[k] = v; } fitBounds() { this.fitted++; } getZoom() { return 5; } setFilter(id, f) { this.layers.get(id).filter = f; } queryRenderedFeatures() { return this.hit; }
}
const libre = { Map: FakeMap, NavigationControl: class {}, Popup };
// Red simulada: `caidas` falla una vez con error de red; `colgadas` no responde nunca (solo termina al abortarse por el límite de tiempo).
let pendiente = 0;
const contar = p => { pendiente++; return Promise.resolve(p).finally(() => { pendiente--; }); };
const caidas = new Set(), colgadas = new Set(), sinPublicar = new Set(), timers = new Map(); let idT = 0;
class AC { constructor() { this.signal = { listeners: [] }; } abort() { this.signal.listeners.forEach(f => f()); } }
const sandbox = { document: doc, maplibregl: libre, console, location: { search: "" }, history: { replaceState() {} }, TextDecoder, crypto: crypto.webcrypto,
  AbortController: AC, setTimeout: (fn, ms) => { timers.set(++idT, { fn, ms }); return idT; }, clearTimeout: id => { timers.delete(id); },
  getComputedStyle: () => ({ getPropertyValue: () => "" }),
  fetch: (key, opt) => contar((async () => {
    if (caidas.delete(key)) throw new TypeError("Failed to fetch");
    if (colgadas.has(key)) return new Promise((_, rej) => opt.signal.listeners.push(() => rej({ name: "AbortError" })));
    const ok = Object.hasOwn(fixtures, key) && !sinPublicar.has(key); return { ok, status: ok ? 200 : 404, json: async () => fixtures[key] };
  })()) };
sandbox.window = sandbox; sandbox.globalThis = sandbox;
vm.runInNewContext(dvSource, sandbox, { filename: "dv.js" });
const marker = "  init();\n})();";
assert.ok(source.includes(marker), "cambió el arranque del Explorar");
vm.runInNewContext(source.replace(marker, "  globalThis.__T__={S,D,DVD,prepareArea};\n  init();\n})();"), sandbox, { filename: "explorar.js", timeout: 10000 });
const flush = async () => { const t0 = Date.now(); for (let quietas = 0; quietas < 10;) { if (Date.now() - t0 > 15000) throw new Error("el Explorar no se estabiliza"); await new Promise(r => setImmediate(r)); quietas = pendiente === 0 ? quietas + 1 : 0; } };
const nota = () => element("map-notice").textContent, boton = () => (element("map-notice").children || []).find(c => c.tag === "button");
const n = k => index.territorios[k].distritos.length;
const dibujados = () => map.getSource("distritos").data.features.length;
const total = NAC.reduce((s, k) => s + n(k), 0);
// Quita una provincia ya cargada para obligar a pedirla otra vez en el siguiente pintado.
const olvidar = k => { const f = provincias.features.find(p => p.properties.nombre === index.territorios[k].provincia); sandbox.__T__.D.allDistricts.delete(f.properties.cod); sandbox.__T__.D.districtCache.delete(f.properties.cod); };

(async () => {
  await flush();
  const t = sandbox.__T__;
  assert.equal(doc.body.dataset.ready, "1", "el mapa debe arrancar");
  assert.equal(dibujados(), total, "con red sana se pintan todos los distritos");
  assert.doesNotMatch(nota(), /certificado|No se han podido cargar/);
  // 1. Un corte de red pasajero en una provincia: se avisa como fallo de red, no como «sin distrito certificado», y «Reintentar» la pinta.
  const mad = clave("Madrid");
  olvidar(mad); caidas.add(ruta(mad)); t.prepareArea(); await flush();
  assert.match(nota(), /No se han podido cargar \(red o servidor, no es que falten\): Madrid \(Failed to fetch\)\./);
  assert.doesNotMatch(nota(), /certificado/);
  assert.equal(t.D.districtFailures.size, 0); assert.equal(t.D.districtRetry.size, 1);
  assert.equal(dibujados(), total - n(mad), "sin Madrid mientras falla");
  assert.ok(boton() && boton().textContent === "Reintentar", "botón Reintentar");
  boton().onclick(); await flush();
  assert.equal(dibujados(), total, "tras Reintentar la provincia se pinta");
  assert.equal(nota(), ""); assert.equal(t.D.districtRetry.size, 0);
  // 2. Petición colgada: el límite es de 20 s y a su cumplirse avisa (sin esperar 20 s reales: el temporizador es simulado).
  const bcn = clave("Barcelona");
  olvidar(bcn); colgadas.add(ruta(bcn)); t.prepareArea();
  for (let i = 0; i < 50; i++) await new Promise(r => setImmediate(r));
  const vivos = [...timers.values()].filter(x => x.ms === 20000);
  assert.equal(vivos.length, 1, "una sola petición colgada con su límite de 20000 ms");
  assert.equal(timers.size, vivos.length, "las demás peticiones ya cancelaron su temporizador");
  vivos[0].fn(); await flush();
  assert.match(nota(), /sin respuesta en 20 s/); assert.match(nota(), /Barcelona/); assert.doesNotMatch(nota(), /certificado/);
  assert.ok(boton(), "el aviso de tiempo agotado también ofrece Reintentar");
  colgadas.delete(ruta(bcn)); boton().onclick(); await flush();
  assert.equal(dibujados(), total); assert.equal(nota(), "");
  // 3. Lo que de verdad no está publicado (HTTP 404) sigue diciéndose «sin distrito certificado» y no ofrece reintentar.
  const sev = clave("Sevilla");
  olvidar(sev); sinPublicar.add(ruta(sev)); t.prepareArea(); await flush();
  assert.match(nota(), /Provincias sin distrito certificado: Sevilla\./);
  assert.equal(boton(), undefined); assert.equal(t.D.districtRetry.size, 0);
  console.log("OK visor v4 explorar: fallos de red avisados aparte, Reintentar y límite de 20 s");
})().catch(e => { console.error(e); process.exitCode = 1; });
