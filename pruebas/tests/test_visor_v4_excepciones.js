/* PROYECTO: Diputado de Distrito
 * CLASE: prueba de navegador (Playwright) de la V4: aviso «simulación sin valor oficial» y excepciones al suelo de población (M-A6-02; auditoría 20-12)
 * VERSIÓN: 1.0.0 · FECHA: 2026-12-20 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
 * Sirve el sitio como lo deja P40 (/ = web/visor/v4, /v2/ = web/visor/v2, /datos/INDEX.json) con la geometría de cada distrito sintética (tiras dentro de la caja de su provincia: la prueba
 * mide el visor, no los datos) y un INDEX.json PROPIO: el real con los bloques `excepciones` sustituidos por unos fijos (Murcia 7, Baleares 9 y 10, Pontevedra 8 con dos decisiones), de modo que
 * las frases esperadas son literales y no dependen de lo que publique P40 mañana. Sin red externa: lo que no es 127.0.0.1 se responde aquí (204) o se aborta.
 * Mide, con la CSP de la página puesta, y escribe un JSON (las aserciones y los esperados están en test_visor_v4_excepciones.py):
 *   escritorio 1280x720: la franja del aviso entra entera en la primera pantalla y nada la tapa; excepciones.js se pide una vez; lista de España (4 exentos), Murcia, Baleares, Pontevedra y una
 *     provincia sin excepciones (Huesca); en el ámbito autonómico no se afirma nada del suelo; la franja sigue.
 *   distrito: con Murcia 7 abierto, la ventana y el cuadro de cifras traen la fila «Suelo de población» y el panel solo su distrito; con Murcia 1, nada; Pontevedra 8 con las dos decisiones.
 *   INDEX sin bloques `excepciones` (anterior a M-A4CERT-13): el panel no dice nada del suelo (no puede afirmar que no hay).
 *   móvil 390x844: la franja entra entera en la pantalla, el mapa sigue empezando por encima de y = 600, sin desbordamiento ni textos de menos de 12 px.
 * En cada escenario recoge console.error, errores de página, peticiones fallidas o con estado >= 400 y violaciones de CSP. Control negativo: un elemento puesto a 5000 px se mide como fuera de pantalla. */
"use strict";
const http = require("node:http"), fs = require("node:fs"), path = require("node:path");
const { chromium } = require("playwright");
const ROOT = path.resolve(__dirname, "../..");
const V4 = path.join(ROOT, "web/visor/v4"), V2 = path.join(ROOT, "web/visor/v2");
const TIPOS = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".webp": "image/webp", ".json": "application/json", ".png": "image/png",
  ".svg": "image/svg+xml", ".jpg": "image/jpeg", ".ico": "image/x-icon", ".md": "text/plain" };
const REAL = JSON.parse(fs.readFileSync(path.join(ROOT, "datos/abiertos/INDEX.json"), "utf8"));
const provincias = JSON.parse(fs.readFileSync(path.join(V2, "datos/provincias.json"), "utf8"));

// INDEX de la prueba: el real sin ningún bloque `excepciones` y con los cuatro fijos de abajo (todos con distritos que existen en el mapa de su provincia).
const bloque = (circunscripcion, exenciones) => ({ circunscripcion, suelo_poblacion: 100000, contrato: "motor/territorios/prueba.yaml", exenciones });
const dist = (distrito, poblacion, ratio_media) => ({ distrito, poblacion, ratio_media });
function indiceFijo() {
  const idx = JSON.parse(JSON.stringify(REAL));
  for (const e of Object.values(idx.territorios)) delete e.excepciones;
  idx.territorios.nac30.excepciones = bloque("Murcia", [{ tipo: "municipio", codigo: "30003", nombre: "Águilas", decidida_el: "2026-11-02", decidida_por: "propietario", distritos: [dist(7, 36684, 0.3073)] }]);
  idx.territorios.nac07.excepciones = bloque("Baleares", [{ tipo: "particion", codigo: "07-G01", decidida_el: "2026-10-31", decidida_por: "propietario", distritos: [dist(9, 93601, 0.7737), dist(10, 76968, 0.6355)] }]);
  idx.territorios.nac36.excepciones = bloque("Pontevedra", [
    { tipo: "particion", codigo: "36-G01", decidida_el: "2026-12-05", decidida_por: "Ana Pérez", distritos: [dist(8, 88197, 0.7449)] },
    { tipo: "municipio", codigo: "36008", nombre: "Cangas", decidida_el: "2026-11-01", decidida_por: "propietario", distritos: [dist(8, 88197, 0.7449)] }]);
  return idx;
}
const FIJO = indiceFijo();
const SIN_BLOQUES = (() => { const idx = JSON.parse(JSON.stringify(REAL)); for (const e of Object.values(idx.territorios)) delete e.excepciones; return idx; })();

// Geometría sintética: K tiras verticales dentro de la caja de la provincia (propiedades como las del GeoJSON publicado que lee el visor).
function cajaDe(geom) {
  let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  const rec = c => { if (typeof c[0] === "number") { x0 = Math.min(x0, c[0]); x1 = Math.max(x1, c[0]); y0 = Math.min(y0, c[1]); y1 = Math.max(y1, c[1]); } else c.forEach(rec); };
  rec(geom.coordinates); return [x0, y0, x1, y1];
}
function geojsonDe(clave) {
  const t = REAL.territorios[clave];
  const f = provincias.features.find(p => p.properties.nombre === t.provincia);
  const [x0, y0, x1, y1] = cajaDe(f.geometry), n = t.distritos.length, w = (x1 - x0) / n;
  return JSON.stringify({ type: "FeatureCollection", features: t.distritos.map((d, i) => ({ type: "Feature",
    geometry: { type: "Polygon", coordinates: [[[x0 + i * w, y0], [x0 + (i + 1) * w, y0], [x0 + (i + 1) * w, y1], [x0 + i * w, y1], [x0 + i * w, y0]]] },
    properties: { distrito: d.distrito, district_pop: d.poblacion, section_count: 1 } })) });
}
const MINIMOS = { "/v2/datos/territorial.json": { provincias: {} }, "/v2/datos/rotacion.json": {}, "/datos/catalogo_procedencia.json": {},
  "/v2/datos/secciones/INDEX.json": { provincias: {} }, "/data/viewer-results.json": { results: [] } };

function fichero(u, indice) {
  if (u === "/datos/INDEX.json") return { cuerpo: JSON.stringify(indice), tipo: TIPOS[".json"] };
  const g = /^\/datos\/(nac\d{2})\/distritos\.geojson$/.exec(u);
  if (g) return { cuerpo: geojsonDe(g[1]), tipo: TIPOS[".json"] };
  if (Object.hasOwn(MINIMOS, u)) return { cuerpo: JSON.stringify(MINIMOS[u]), tipo: TIPOS[".json"] };
  if (u === "/mapa/datos/INDEX.json") return { cuerpo: JSON.stringify({ schema: "ddd.v4-doble-vuelta/1.1", eleccion: "2023-07", territorios: [] }), tipo: TIPOS[".json"] };
  const base = u.startsWith("/v2/") ? V2 : V4, rel = u.startsWith("/v2/") ? u.slice(4) : u;
  let p = path.join(base, rel);
  if (p.endsWith(path.sep)) p += "index.html";
  if (!p.startsWith(base) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) return null;
  return { cuerpo: fs.readFileSync(p), tipo: TIPOS[path.extname(p)] || "application/octet-stream" };
}
const servidor = indice => http.createServer((req, res) => {
  const r = fichero(decodeURIComponent(req.url.split("?")[0]), indice);
  if (!r) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "content-type": r.tipo }); res.end(r.cuerpo);
});

function vigilar(pag) {
  const r = { errores: [], paginas: [], fallos: [], excepcionesJs: 0 };
  pag.on("console", m => { if (m.type() === "error") r.errores.push(m.text().slice(0, 300)); });
  pag.on("pageerror", e => r.paginas.push(String(e).slice(0, 300)));
  pag.on("requestfailed", q => r.fallos.push("FALLO " + q.url().slice(0, 160)));
  pag.on("response", q => { if (q.status() >= 400) r.fallos.push(q.status() + " " + q.url().slice(0, 160)); });
  pag.on("request", q => { if (new URL(q.url()).pathname === "/mapa/excepciones.js") r.excepcionesJs++; });
  return r;
}
const CSP_INIT = () => { window.__csp = []; document.addEventListener("securitypolicyviolation", e => window.__csp.push(e.violatedDirective + " ← " + (e.blockedURI || "").slice(0, 80))); };
const cerrar = async (pag, r) => ({ errores: [...r.errores], paginas: [...r.paginas], fallos: [...r.fallos], csp: await pag.evaluate(() => window.__csp), excepcionesJs: r.excepcionesJs });
const pausa = (pag, ms = 400) => pag.waitForTimeout(ms);
const listo = pag => pag.waitForFunction(() => document.body.dataset.ready === "1", null, { timeout: 40000 });
const conLibreria = pag => pag.waitForFunction(() => !!window.DDDExcepciones, null, { timeout: 40000 });

async function contexto(b, ancho, alto, movil) {
  const ctx = await b.newContext({ viewport: { width: ancho, height: alto }, ...(movil ? { isMobile: true, hasTouch: true, deviceScaleFactor: 2 } : {}) });
  await ctx.route(u => u.hostname !== "127.0.0.1", r => {
    const h = new URL(r.request().url()).hostname;
    if (h === "datos.diputadodedistrito.es") return r.fulfill({ status: 200, headers: { "access-control-allow-origin": "*", "content-type": "application/json" }, body: JSON.stringify({ version_formato: 99 }) });
    return /^(contador|media)\./.test(h) ? r.fulfill({ status: 204 }) : r.abort();
  });
  await ctx.addInitScript(CSP_INIT);
  return ctx;
}

// La franja del aviso: dónde está, de qué tamaño, qué hay encima de su centro y si entra entera en la pantalla sin desplazarse.
const franja = pag => pag.evaluate(() => {
  const e = document.querySelector(".sim-aviso"); if (!e) return null;
  const q = e.getBoundingClientRect(), c = getComputedStyle(e), medio = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2);
  const app = document.querySelector(".app"), sig = e.nextElementSibling?.getBoundingClientRect();
  return { texto: e.textContent.trim(), rol: e.getAttribute("role"), primero: app?.firstElementChild === e, arriba: Math.round(q.top), abajo: Math.round(q.bottom), izquierda: Math.round(q.left), derecha: Math.round(q.right),
    alto: Math.round(q.height), ventanaAlto: innerHeight, ventanaAncho: innerWidth, desplazamiento: Math.round(scrollY), fuente: parseFloat(c.fontSize), visible: c.display !== "none" && c.visibility !== "hidden" && q.width > 0 && q.height > 0,
    encima: medio === e || e.contains(medio), siguienteArriba: sig ? Math.round(sig.top) : null };
});
// El panel «De dónde sale este mapa»: lo que dice del suelo de población.
const panel = pag => pag.evaluate(() => {
  const p = document.getElementById("prov-content");
  return { titulo: p.querySelector(".exc-lista h3")?.textContent ?? null, frases: [...p.querySelectorAll(".exc-lista li")].map(e => e.textContent), nota: p.querySelector(".exc-nota")?.textContent ?? null,
    marcas: p.querySelectorAll("[data-excepcion]").length, listas: p.querySelectorAll(".exc-lista").length };
});
const buscar = async (pag, nombre) => {
  await pag.fill("#search", nombre); await pag.press("#search", "Enter");
  await pag.waitForFunction(n => document.getElementById("selection-name").textContent.includes(n), nombre, { timeout: 30000 }); await pausa(pag, 600);
};
const filas = pag => pag.evaluate(() => [...document.querySelectorAll(".maplibregl-popup .dv-popup dl > div")].map(d => [d.querySelector("dt").textContent, d.querySelector("dd").textContent]));
const cifras = pag => pag.evaluate(() => [...document.querySelectorAll("#context dl > div")].map(d => [d.querySelector("dt").textContent, d.querySelector("dd").textContent]));

async function escritorio(b, base) {
  const ctx = await contexto(b, 1280, 720, false), pag = await ctx.newPage(), r = vigilar(pag), o = {};
  await pag.goto(base + "/mapa/", { waitUntil: "load" }); await listo(pag); await conLibreria(pag); await pausa(pag, 800);
  o.franja = await franja(pag);
  o.espana = await panel(pag);
  await buscar(pag, "Murcia"); o.murcia = await panel(pag);
  await buscar(pag, "Baleares"); o.baleares = await panel(pag);
  await buscar(pag, "Pontevedra"); o.pontevedra = await panel(pag);
  await buscar(pag, "Huesca"); o.huesca = await panel(pag);
  await pag.click('#scope button[data-value="autonomico"]'); await pausa(pag, 800);
  o.autonomico = { panel: await panel(pag), franja: await franja(pag) };
  // control negativo: la medida de «dentro de la pantalla» distingue un elemento a 5000 px
  o.control = await pag.evaluate(() => { const e = document.createElement("div"); e.style.cssText = "position:absolute;top:5000px;left:0;height:20px;width:100px"; document.body.appendChild(e);
    const q = e.getBoundingClientRect(); return { abajo: Math.round(q.bottom), ventanaAlto: innerHeight }; });
  const sal = { ...(await cerrar(pag, r)), ...o }; await ctx.close(); return sal;
}

async function distrito(b, base, consulta) {
  const ctx = await contexto(b, 1280, 720, false), pag = await ctx.newPage(), r = vigilar(pag);
  await pag.goto(base + "/mapa/?" + consulta, { waitUntil: "load" }); await listo(pag); await conLibreria(pag);
  await pag.waitForSelector(".maplibregl-popup .dv-popup", { timeout: 40000 }); await pausa(pag, 800);
  const sal = { ...(await cerrar(pag, r)), nombre: await pag.textContent("#selection-name"), filas: await filas(pag), cifras: await cifras(pag), panel: await panel(pag) };
  await ctx.close(); return sal;
}

async function sinBloques(b, base) {
  const ctx = await contexto(b, 1280, 720, false), pag = await ctx.newPage(), r = vigilar(pag), o = {};
  await pag.goto(base + "/mapa/", { waitUntil: "load" }); await listo(pag); await conLibreria(pag); await pausa(pag, 800);
  o.espana = await panel(pag);
  await buscar(pag, "Murcia"); o.murcia = await panel(pag);
  const sal = { ...(await cerrar(pag, r)), ...o }; await ctx.close(); return sal;
}

async function movil(b, base) {
  const ctx = await contexto(b, 390, 844, true), pag = await ctx.newPage(), r = vigilar(pag);
  await pag.goto(base + "/mapa/", { waitUntil: "load" }); await listo(pag); await pag.waitForSelector("#tools-toggle:not([hidden])", { timeout: 40000 }); await pausa(pag, 1200);
  const m = await pag.evaluate(() => {
    const mapa = document.getElementById("map").getBoundingClientRect(), textos = [];
    const vis = e => { const c = getComputedStyle(e), q = e.getBoundingClientRect(); return c.visibility !== "hidden" && c.display !== "none" && q.width > 0 && q.height > 0; };
    const aviso = document.querySelector(".sim-aviso"), w = aviso && document.createTreeWalker(aviso, NodeFilter.SHOW_TEXT);  // sin franja no se rompe la medida: lo dice la prueba de Python
    for (let n; w && (n = w.nextNode());) { const e = n.parentElement; if (n.nodeValue.trim() && vis(e)) textos.push(parseFloat(getComputedStyle(e).fontSize)); }
    return { anchoPagina: document.documentElement.scrollWidth, anchoVentana: innerWidth, mapaArriba: Math.round(mapa.top + scrollY), textosDelAviso: textos };
  });
  if (process.env.CAPTURAS_DIR) await pag.screenshot({ path: path.join(process.env.CAPTURAS_DIR, "excepciones-movil-390x844.png") }); // opcional, para mirar el resultado
  const sal = { ...(await cerrar(pag, r)), franja: await franja(pag), medidas: m }; await ctx.close(); return sal;
}

(async () => {
  const srv = servidor(FIJO), srvSin = servidor(SIN_BLOQUES);
  await Promise.all([srv, srvSin].map(s => new Promise(ok => s.listen(0, "127.0.0.1", ok))));
  const base = "http://127.0.0.1:" + srv.address().port, baseSin = "http://127.0.0.1:" + srvSin.address().port;
  const b = await chromium.launch({ args: ["--no-sandbox"] });
  const salida = { esperado: { mapas: Object.keys(FIJO.territorios).length, distritos: Object.values(FIJO.territorios).reduce((s, e) => s + e.distritos.length, 0) } };
  try {
    salida.escritorio = await escritorio(b, base);
    salida.murcia7 = await distrito(b, base, "t=nac30&d=7");
    salida.murcia1 = await distrito(b, base, "t=nac30&d=1");
    salida.pontevedra8 = await distrito(b, base, "t=nac36&d=8");
    salida.sinBloques = await sinBloques(b, baseSin);
    salida.movil = await movil(b, base);
  } finally { await b.close(); srv.close(); srvSin.close(); }
  console.log(JSON.stringify(salida));
})().catch(e => { console.error(e); process.exit(1); });
