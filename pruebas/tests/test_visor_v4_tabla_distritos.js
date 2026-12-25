/* PROYECTO: Diputado de Distrito
 * CLASE: prueba de la tabla alternativa por distrito del Explorar de la V4 (M-A6-16, auditoría 18-12-2026)
 * VERSIÓN: 1.0.1 · FECHA: 2026-12-20 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_visor_v4_tabla_distritos_v1.0.0_20261220.js
 * CAMBIOS: 1.0.1 (M-A6-02): el Explorar pide ahora otro script bajo demanda al arrancar (excepciones.js); el documento simulado anota y ejecuta solo los de tabla.js, de modo que «antes de abrir la tabla no
 *   se pide nada» sigue hablando de tabla.js y el resto de la prueba no cambia. 1.0.0: la tabla vive en web/visor/v4/mapa/tabla.js, que el Explorar pide al abrir «Ver tabla alternativa al mapa» (fuera de la carga inicial y del techo de peso). Reutiliza el navegador simulado y los datos de test_visor_v4_explorar.js (todo lo anterior a su `const sandbox`; índice real de los 52 nac y CSV de doble vuelta
 *   sintéticos) y le añade una tabla con botones de verdad (se leen del HTML que escribe el visor). Esperados LITERALES, escritos a mano: Huesca (nac22) tiene 2 distritos de 106.342 y
 *   120.536 habitantes y gana el PP en ambos (datos/abiertos/INDEX.json); su desviación (`relative_deviation` del M06, fijada aquí en -0,0626 y +0,0626) se ve como «−6,3 %» y «+6,3 %».
 *   Comprueba: (0) antes de abrir la tabla no se pide nada y al abrirla se pide tabla.js una sola vez; (1) con Huesca abierta la tabla lista sus 2 distritos con 4 columnas (Distrito, Ganador, Población, Desviación) y debajo sigue la tabla de provincias; (2) con la capa de
 *   doble vuelta el ganador es el bloque con su %, con la de ganador es el partido; (3) abrir un distrito desde su botón (el que activaría Enter) lo abre como un clic en el mapa y NO
 *   recrea la tabla (el foco sigue en su botón; el distrito queda con aria-current); (4) al cargarse los distritos de la provincia pulsada, la tabla se rehace y el foco vuelve al botón de la
 *   provincia; (5) en el ámbito autonómico lista los distritos de la comunidad y sin comunidad da el aviso; (6) las funciones puras (filas, desviación). */
"use strict";
const fs = require("node:fs"), path = require("node:path"), vm = require("node:vm");
const base = fs.readFileSync(path.join(__dirname, "test_visor_v4_explorar.js"), "utf8");
const corte = base.indexOf("const sandbox = {");
if (corte < 0) throw new Error("cambió el montaje de test_visor_v4_explorar.js");
const propio = String.raw`
const NAC_HUESCA = Object.entries(index.territorios).find(([, v]) => v.provincia === "Huesca")[0];
assert.equal(NAC_HUESCA, "nac22");
// M06 de Huesca: el mismo GeoJSON de cuadrados del montaje, con la desviación relativa del producto (literal).
const gjHuesca = fixtures["../datos/" + index.territorios.nac22.geojson.ruta];
gjHuesca.features[0].properties.relative_deviation = -0.0626;
gjHuesca.features[1].properties.relative_deviation = 0.0626;

// Tabla con botones de verdad: se leen del HTML que escribe el Explorar (un botón por cada data-prov y data-distrito).
const tablaSource = fs.readFileSync(path.join(ROOT, "web/visor/v4/mapa/tabla.js"), "utf8");
const pedidos = [];   // <script src="tabla.js"> que el Explorar añade al documento; al añadirse se ejecuta tabla.js en el contexto y se dispara su onload (o su onerror); otros scripts (excepciones.js) se ignoran
let falla = true;
doc.head = { appendChild(sc) { if (sc.src !== "tabla.js") return; pedidos.push(sc); if (falla) { sc.onerror(); return; } vm.runInNewContext(tablaSource, sandbox, { filename: "tabla.js" }); sc.onload(); } };
const tabla = element("results-table");
let html = "", enfocado = null;
Object.defineProperty(tabla, "innerHTML", { configurable: true, get: () => html, set: v => {
  html = v; tabla.recreada = (tabla.recreada || 0) + 1;
  tabla.botones = [...v.matchAll(/<button type='button' data-(prov|distrito)='([^']*)'/g)].map(m => ({ dataset: { [m[1]]: m[2] }, attrs: {},
    setAttribute(k, x) { this.attrs[k] = x; }, removeAttribute(k) { delete this.attrs[k]; }, focus() { enfocado = this; doc.activeElement = this; } }));
} });
tabla.botones = [];
tabla.querySelectorAll = sel => tabla.botones.filter(b => b.dataset[sel.match(/data-(\w+)/)[1]] !== undefined);
tabla.querySelector = sel => tabla.botones.find(b => { const [, k, v] = sel.match(/data-(\w+)='([^']*)'/); return b.dataset[k] === v; }) || null;
tabla.contains = n => tabla.botones.includes(n);
const boton = (k, v) => tabla.botones.find(b => b.dataset[k] === v);
const tablas = () => html.split("<table>").slice(1);   // cada <table> del contenedor
const cabeceras = t => [...t.matchAll(/<th scope='col'>([^<]*)<\/th>/g)].map(m => m[1]);
const filas = t => [...t.matchAll(/<tr><th scope='row'><button type='button' data-distrito='(\d+)'>Distrito \d+<\/button><\/th><td>([^<]*)<\/td><td>([^<]*)<\/td><td>([^<]*)<\/td><\/tr>/g)].map(m => m.slice(1));

const sandbox = { document: doc, maplibregl: libre, console, location: { search: "" }, history: { replaceState() {} }, TextDecoder, crypto: { subtle: { digest: (a, b) => contar(crypto.webcrypto.subtle.digest(a, b)) } },
  getComputedStyle: () => ({ getPropertyValue: () => "" }),
  fetch: key => contar((async () => {
    if (Object.hasOwn(bin, key)) return { ok: true, status: 200, arrayBuffer: async () => ab(bin[key]) };
    const ok = Object.hasOwn(fixtures, key); return { ok, status: ok ? 200 : 404, json: async () => fixtures[key] };
  })()) };
sandbox.window = sandbox; sandbox.globalThis = sandbox;
vm.runInNewContext(dvSource, sandbox, { filename: "dv.js" });
const marker = "  init();\n})();";
assert.ok(source.includes(marker), "cambió el arranque del Explorar");
vm.runInNewContext(source.replace(marker, "  globalThis.__T__={S,D,DVD,openProvince,renderDetail,renderTable,distritosTabla,setShown:x=>{shownDistricts=x;}};\n  init();\n})();"), sandbox, { filename: "explorar.js", timeout: 10000 });
const flush = async () => { const t0 = Date.now(); for (let quietas = 0; quietas < 10;) { if (Date.now() - t0 > 15000) throw new Error("el Explorar no se estabiliza: trabajo pendiente"); await new Promise(r => setImmediate(r)); quietas = pendiente === 0 ? quietas + 1 : 0; } };
const plano = x => JSON.parse(JSON.stringify(x));   // objetos del contexto vm: otro prototipo de Array

(async () => {
  await flush();
  const t = sandbox.__T__;
  assert.equal(doc.body.dataset.ready, "1", "el mapa debe arrancar");
  // 0. La tabla no se pide hasta abrirla (toggle de <details>): cerrada no pide nada; un fallo de carga deja el aviso y se reintenta al reabrir; abierta se pide tabla.js una sola vez.
  assert.equal(pedidos.length, 0); assert.ok(html === "" && sandbox.DDDTabla === undefined);
  const det = element("results-details"); det.open = false; det.toggle(); assert.equal(pedidos.length, 0, "cerrada no pide nada");
  det.open = true; det.toggle(); assert.equal(pedidos.length, 1); assert.equal(pedidos[0].src, "tabla.js");
  assert.equal(tabla.textContent, "No se pudo cargar la tabla."); assert.equal(det.dataset.listo, "", "tras un fallo se puede reintentar");
  falla = false; tabla.textContent = ""; det.toggle(); assert.equal(pedidos.length, 2, "al reabrir se vuelve a pedir"); assert.equal(det.dataset.listo, "1");
  det.toggle(); assert.equal(pedidos.length, 2, "una sola vez");
  // Sin provincia abierta solo está la tabla de provincias (comportamiento de siempre): 52 filas y ninguna tabla de distritos.
  assert.equal(tablas().length, 1);
  assert.deepEqual(cabeceras(tablas()[0]), ["Provincia", "Partido más votado", "% del ganador", "Escaños"]);
  assert.equal(tabla.botones.filter(b => b.dataset.prov !== undefined).length, 52);
  assert.equal(tabla.botones.filter(b => b.dataset.distrito !== undefined).length, 0);

  // 1. Huesca pulsada en la tabla de provincias (con el foco en su botón): al cargar sus distritos, la tabla se rehace con los 2 distritos y el foco vuelve al botón de Huesca.
  const huesca = boton("prov", "22");
  doc.activeElement = huesca; enfocado = null;
  huesca.onclick(); await flush();
  assert.equal(t.S.province, "22");
  const ts = tablas();
  assert.equal(ts.length, 2, "tabla de distritos y, debajo, la de provincias");
  assert.match(ts[0], /<caption>Distritos de Huesca \(2\)<\/caption>/);
  assert.deepEqual(cabeceras(ts[0]), ["Distrito", "Ganador", "Población", "Desviación"]);   // 4 columnas
  assert.equal(filas(ts[0]).length, 2);
  assert.match(ts[1], /<caption>/); assert.ok(cabeceras(ts[1]).includes("Provincia"));
  assert.equal(boton("prov", "22"), enfocado, "tras rehacer la tabla el foco vuelve al botón de la provincia");
  assert.notEqual(boton("prov", "22"), huesca, "es un botón nuevo (la tabla se rehizo)");

  // 2. Contenido (capa «Doble vuelta» por defecto, regla «Tres bloques»: Izquierdas gana en 2.ª vuelta con 40 de 70 = 57,1 %; población y desviación, literales).
  assert.deepEqual(filas(ts[0]), [["1", "Izquierdas · 57,1 %", "106.342", "−6,3 %"], ["2", "Izquierdas · 57,1 %", "120.536", "+6,3 %"]]);
  // Con la capa «Partido más votado» el ganador es el partido (INDEX real de Huesca: PP en los dos).
  element("layer").value = "ganador"; element("layer").onchange({ target: element("layer") }); await flush();
  assert.deepEqual(filas(tablas()[0]), [["1", "PP", "106.342", "−6,3 %"], ["2", "PP", "120.536", "+6,3 %"]]);

  // 3. Teclado: el botón de un distrito (el que activa Enter) lo abre como un clic en el mapa y NO recrea la tabla.
  const d2 = boton("distrito", "2"), recreada = tabla.recreada, popups0 = popups.length;
  doc.activeElement = d2; enfocado = null;
  d2.onclick(); await flush();
  assert.equal(t.S.unit.kind, "distrito"); assert.equal(t.S.unit.properties.distrito, 2); assert.equal(t.S.selected, 2); assert.equal(t.S.level, "distrito");
  assert.equal(popups.length, popups0 + 1, "abre la ventana del distrito"); assert.equal(popups.at(-1).o.focusAfterOpen, false, "la ventana no se lleva el foco de la tabla");
  assert.match(popups.at(-1).html, /Distrito 2 · Huesca/);
  assert.equal(map.getLayer("dist-sel").filter[0], "all");
  assert.equal(tabla.recreada, recreada, "la tabla no se recrea al seleccionar (conserva el foco)");
  assert.equal(boton("distrito", "2"), d2); assert.equal(doc.activeElement, d2);
  assert.equal(d2.attrs["aria-current"], "true"); assert.equal(boton("distrito", "1").attrs["aria-current"], undefined);
  assert.match(element("selection-name").textContent, /Distrito 2/);
  assert.match(element("sr-status").textContent, /Distrito 2/, "se anuncia la selección");
  boton("distrito", "1").onclick(); await flush();
  assert.equal(t.S.unit.properties.distrito, 1); assert.equal(tabla.recreada, recreada);
  assert.equal(d2.attrs["aria-current"], undefined); assert.equal(boton("distrito", "1").attrs["aria-current"], "true");

  // 4. Funciones puras: filas por número de distrito, población ausente y desviación (con la clave del M06 si aún no hay «deviation»).
  const f = (p) => ({ properties: p });
  assert.deepEqual(plano(sandbox.DDDTabla.filas([f({ distrito: 10, population: 1234567, deviation: 0.1 }), f({ distrito: 2, population: null, relative_deviation: -0.2549 })], p => "G" + p.distrito, x => x.toLocaleString("es-ES"))),
    [{ distrito: 2, ganador: "G2", poblacion: "—", desviacion: "−25,5 %" }, { distrito: 10, ganador: "G10", poblacion: "1.234.567", desviacion: "+10 %" }]);
  for (const [x, esperado] of [[0, "0 %"], [null, "—"], [undefined, "—"], ["", "—"], ["x", "—"], [-0.00004, "0 %"], [0.01234, "+1,2 %"]]) assert.equal(sandbox.DDDTabla.fmtDesv(x), esperado, String(x));
  assert.equal(sandbox.DDDTabla.filas([f({ distrito: 1, population: 5 })], () => "", String)[0].desviacion, "—");

  // 5. Ámbito autonómico: con comunidad y distritos publicados, su tabla (sin la de provincias); sin comunidad, el aviso.
  t.S.scope = "autonomico"; t.S.system = "mayoritario"; t.S.region = ""; t.S.province = null; t.S.unit = { kind: "pais", properties: {} };
  t.setShown({ features: [] }); t.renderTable();
  assert.equal(tablas().length, 0); assert.match(html, /^<p class='small-note'>La tabla de provincias está disponible en el ámbito nacional; en el autonómico, elige una comunidad/);
  t.S.region = "aragon"; // t220: no es id (clave de comunidad del visor)
  t.setShown({ features: [f({ distrito: 2, ganador: "PSOE", population: 100200, relative_deviation: 0.01 }), f({ distrito: 1, ganador: "PP", population: 99800, relative_deviation: -0.01 })] });
  t.renderTable();
  assert.equal(tablas().length, 1); assert.match(tablas()[0], /<caption>Distritos de Aragón \(2\)<\/caption>/);
  assert.deepEqual(cabeceras(tablas()[0]), ["Distrito", "Ganador", "Población", "Desviación"]);
  assert.deepEqual(filas(tablas()[0]), [["1", "No disponible para la elección/vista", "99.800", "−1 %"], ["2", "No disponible para la elección/vista", "100.200", "+1 %"]]);
  // 6. El HTML escapa lo que llega de los datos.
  t.setShown({ features: [f({ distrito: 1, ganador: "<img src=x onerror=alert(1)>", population: 1, deviation: 0 })] });
  t.S.scope = "nacional"; t.S.region = ""; t.S.layer = "ganador"; t.S.province = "22"; t.setShown({ features: [f({ province: "22", distrito: 1, ganador: "<img src=x onerror=alert(1)>", population: 1, deviation: 0 })] }); t.renderTable();
  assert.ok(!html.includes("<img"), "sin HTML sin escapar"); assert.ok(html.includes("&lt;img"));
  console.log("OK visor v4 tabla por distrito (Huesca: 2 distritos y 4 columnas, foco, teclado, autonómico y funciones puras)");
})().catch(e => { console.error(e); process.exit(1); });
`;
vm.runInThisContext("(function(require,__dirname){" + base.slice(0, corte) + propio + "\n})", { filename: "test_visor_v4_tabla_distritos.js" })(require, __dirname);
