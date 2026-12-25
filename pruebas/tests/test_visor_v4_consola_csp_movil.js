/* PROYECTO: Diputado de Distrito
 * CLASE: prueba de navegador (Playwright) de la V4: consola limpia, CSP activa y móvil (M-A6-03, M-A6-06, M-A6-09; auditoría 18-12)
 * VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
 * Sirve el sitio como lo deja P40 (/ = web/visor/v4, /v2/ = web/visor/v2, /datos/INDEX.json = datos/abiertos/INDEX.json) con los ficheros que P40 genera
 * sustituidos por documentos mínimos (territorial, rotación, procedencia, doble vuelta) y la geometría de cada distrito sintética (cuadrados dentro de la caja
 * de su provincia: la prueba mide el visor, no los datos). Sin red externa: lo que no es 127.0.0.1 se responde aquí (contador y medios con 204) o se aborta.
 * Mide, con la CSP de cada página ya puesta (<meta http-equiv>), y escribe un JSON (las aserciones y los esperados literales están en test_visor_v4_consola_csp_movil.py):
 *   portada y comprender · mapa en escritorio (carga, búsqueda, capas, nivel, ámbito, clic en el mapa) · permalink · mapa en móvil 390x844.
 * En cada escenario recoge: console.error, errores de página, peticiones fallidas o con estado >= 400 y violaciones de CSP (securitypolicyviolation).
 * Control negativo: al final inyecta un <script> en línea; la CSP debe bloquearlo (si no, «0 violaciones» no significaría nada). */
"use strict";
const http = require("node:http"), fs = require("node:fs"), path = require("node:path");
const { chromium } = require("playwright");
const ROOT = path.resolve(__dirname, "../..");
const V4 = path.join(ROOT, "web/visor/v4"), V2 = path.join(ROOT, "web/visor/v2");
const TIPOS = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".webp": "image/webp", ".json": "application/json", ".png": "image/png",
  ".svg": "image/svg+xml", ".jpg": "image/jpeg", ".ico": "image/x-icon", ".md": "text/plain" };
const INDEX = fs.readFileSync(path.join(ROOT, "datos/abiertos/INDEX.json"), "utf8");
const provincias = JSON.parse(fs.readFileSync(path.join(V2, "datos/provincias.json"), "utf8"));

// Geometría sintética: K tiras verticales dentro de la caja de la provincia (propiedades como las del GeoJSON publicado que lee el visor).
function cajaDe(geom) {
  let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  const rec = c => { if (typeof c[0] === "number") { x0 = Math.min(x0, c[0]); x1 = Math.max(x1, c[0]); y0 = Math.min(y0, c[1]); y1 = Math.max(y1, c[1]); } else c.forEach(rec); };
  rec(geom.coordinates); return [x0, y0, x1, y1];
}
function geojsonDe(clave) {
  const t = JSON.parse(INDEX).territorios[clave];
  const f = provincias.features.find(p => p.properties.nombre === t.provincia);
  const [x0, y0, x1, y1] = cajaDe(f.geometry), n = t.distritos.length, w = (x1 - x0) / n;
  return JSON.stringify({ type: "FeatureCollection", features: t.distritos.map((d, i) => ({ type: "Feature",
    geometry: { type: "Polygon", coordinates: [[[x0 + i * w, y0], [x0 + (i + 1) * w, y0], [x0 + (i + 1) * w, y1], [x0 + i * w, y1], [x0 + i * w, y0]]] },
    properties: { distrito: d.distrito, district_pop: d.poblacion, section_count: 1 } })) });
}
const MINIMOS = { "/v2/datos/territorial.json": { provincias: {} }, "/v2/datos/rotacion.json": {}, "/datos/catalogo_procedencia.json": {},
  "/v2/datos/secciones/INDEX.json": { provincias: {} }, "/data/viewer-results.json": { results: [] } };

function fichero(u) {
  if (u === "/datos/INDEX.json") return { cuerpo: INDEX, tipo: TIPOS[".json"] };
  const g = /^\/datos\/(nac\d{2})\/distritos\.geojson$/.exec(u);
  if (g) return { cuerpo: geojsonDe(g[1]), tipo: TIPOS[".json"] };
  if (Object.hasOwn(MINIMOS, u)) return { cuerpo: JSON.stringify(MINIMOS[u]), tipo: TIPOS[".json"] };
  if (u === "/mapa/datos/INDEX.json") return { cuerpo: JSON.stringify({ schema: "ddd.v4-doble-vuelta/1.1", eleccion: "2023-07", territorios: [] }), tipo: TIPOS[".json"] }; // sin doble vuelta publicada en el árbol
  const base = u.startsWith("/v2/") ? V2 : V4, rel = u.startsWith("/v2/") ? u.slice(4) : u;
  let p = path.join(base, rel);
  if (p.endsWith(path.sep)) p += "index.html";
  if (!p.startsWith(base) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) return null;
  return { cuerpo: fs.readFileSync(p), tipo: TIPOS[path.extname(p)] || "application/octet-stream" };
}
const servidor = () => http.createServer((req, res) => {
  const u = decodeURIComponent(req.url.split("?")[0]);
  const r = fichero(u);
  if (!r) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "content-type": r.tipo }); res.end(r.cuerpo);
});

// Recolector por página.
function vigilar(pag) {
  const r = { errores: [], paginas: [], fallos: [] };
  pag.on("console", m => { if (m.type() === "error") r.errores.push(m.text().slice(0, 300)); });
  pag.on("pageerror", e => r.paginas.push(String(e).slice(0, 300)));
  pag.on("requestfailed", q => r.fallos.push("FALLO " + q.url().slice(0, 160)));
  pag.on("response", q => { if (q.status() >= 400) r.fallos.push(q.status() + " " + q.url().slice(0, 160)); });
  return r;
}
const CSP_INIT = () => { window.__csp = []; document.addEventListener("securitypolicyviolation", e => window.__csp.push(e.violatedDirective + " ← " + (e.blockedURI || "").slice(0, 80) + " " + (e.sample || "").slice(0, 60))); };
const cerrar = async (pag, r) => ({ errores: [...r.errores], paginas: [...r.paginas], fallos: [...r.fallos], csp: await pag.evaluate(() => window.__csp) });
const pausa = (pag, ms = 400) => pag.waitForTimeout(ms);
const listo = pag => pag.waitForFunction(() => document.body.dataset.ready === "1", null, { timeout: 40000 });

async function contexto(b, ancho, alto, movil) {
  const ctx = await b.newContext({ viewport: { width: ancho, height: alto }, ...(movil ? { isMobile: true, hasTouch: true, deviceScaleFactor: 2 } : {}) });
  // El visor lee mapa/datos.json tal cual (apunta a datos.diputadodedistrito.es): ese host responde con un formato desconocido (el visor cae al sitio, solo con un aviso en consola)
  // y con CORS abierto, de modo que lo único que podría impedir la petición es la CSP (connect-src). contador.* y media.* responden 204; el resto se aborta.
  await ctx.route(u => u.hostname !== "127.0.0.1", r => {
    const h = new URL(r.request().url()).hostname;
    if (h === "datos.diputadodedistrito.es") return r.fulfill({ status: 200, headers: { "access-control-allow-origin": "*", "content-type": "application/json" }, body: JSON.stringify({ version_formato: 99 }) });
    return /^(contador|media)\./.test(h) ? r.fulfill({ status: 204 }) : r.abort();
  });
  await ctx.addInitScript(CSP_INIT);
  return ctx;
}

async function estatica(b, base, ruta) {
  const ctx = await contexto(b, 1366, 800, false), pag = await ctx.newPage(), r = vigilar(pag);
  await pag.goto(base + ruta, { waitUntil: "load" }); await pausa(pag, 800);
  const meta = await pag.evaluate(() => document.querySelector('meta[http-equiv="Content-Security-Policy"]')?.content || "");
  const sal = { ...(await cerrar(pag, r)), meta: meta.length > 0, titulo: await pag.title() };
  await ctx.close(); return sal;
}

async function escritorio(b, base) {
  const ctx = await contexto(b, 1366, 800, false), pag = await ctx.newPage(), r = vigilar(pag);
  const pasos = {};
  await pag.goto(base + "/mapa/", { waitUntil: "load" }); await listo(pag); await pausa(pag, 1200);
  pasos.carga = { errores: r.errores.length, csp: (await pag.evaluate(() => window.__csp)).length };
  // selección: búsqueda de una provincia y clic en el mapa
  await pag.fill("#search", "Huesca"); await pag.press("#search", "Enter");
  await pag.waitForFunction(() => document.getElementById("selection-name").textContent.includes("Huesca"), null, { timeout: 30000 }); await pausa(pag, 600);
  pasos.nombre = await pag.textContent("#selection-name");
  const caja = await pag.locator("#map canvas").boundingBox();
  await pag.mouse.click(caja.x + caja.width * 0.5, caja.y + caja.height * 0.45); await pausa(pag, 800);
  // capas (todas las del selector), límites, ámbito, sistema, vista y nivel
  const capas = await pag.$$eval("#layer option", o => o.map(x => x.value));
  for (const c of capas) { await pag.selectOption("#layer", c); await pausa(pag, 350); }
  await pag.uncheck("#boundaries"); await pausa(pag, 250); await pag.check("#boundaries"); await pausa(pag, 250);
  for (const sel of ['#scope button[data-value="autonomico"]', '#scope button[data-value="nacional"]', '#system button[data-value="mayoritario"]', '#view button[data-value="territorial"]', '#view button[data-value="electoral"]']) {
    await pag.click(sel); await pausa(pag, 350);
  }
  await pag.selectOption("#level", "comunidad"); await pausa(pag, 400);
  await pag.selectOption("#level", "provincia"); await pausa(pag, 400);
  pasos.capas = capas;
  const sal = { ...(await cerrar(pag, r)), pasos, etiquetas: await pag.evaluate(() => !!document.getElementById("labels")) };
  // control negativo: un script en línea debe violar script-src
  await pag.evaluate(() => { const s = document.createElement("script"); s.textContent = "window.__inyectado=1"; document.head.appendChild(s); });
  await pausa(pag, 200);
  sal.control = { inyectado: await pag.evaluate(() => window.__inyectado === 1), violaciones: (await pag.evaluate(() => window.__csp)).filter(x => x.startsWith("script-src")).length };
  await ctx.close(); return sal;
}

async function permalink(b, base) {
  const ctx = await contexto(b, 1366, 800, false), pag = await ctx.newPage(), r = vigilar(pag);
  await pag.goto(base + "/mapa/?t=nac22&d=1&regla=tres", { waitUntil: "load" }); await listo(pag);
  await pag.waitForSelector(".maplibregl-popup .dv-popup", { timeout: 40000 }); await pausa(pag, 600);
  const sal = { ...(await cerrar(pag, r)), ruta: await pag.textContent("#selection-path"), nombre: await pag.textContent("#selection-name"),
    ventana: await pag.locator(".maplibregl-popup .dv-popup").count(), url: new URL(pag.url()).search };
  await ctx.close(); return sal;
}

async function movil(b, base) {
  const ctx = await contexto(b, 390, 844, true), pag = await ctx.newPage(), r = vigilar(pag);
  await pag.goto(base + "/mapa/", { waitUntil: "load" }); await listo(pag); await pag.waitForSelector("#tools-toggle:not([hidden])", { timeout: 40000 }); await pausa(pag, 1200);
  const m = await pag.evaluate(() => {
    const vis = e => { const c = getComputedStyle(e), q = e.getBoundingClientRect(); return c.visibility !== "hidden" && c.display !== "none" && q.width > 0 && q.height > 0 && !(q.width <= 1 && q.height <= 1); };
    const nombre = e => e.tagName.toLowerCase() + (e.id ? "#" + e.id : "") + (e.className && typeof e.className === "string" ? "." + e.className.trim().split(/\s+/).join(".") : "");
    const mapa = document.getElementById("map").getBoundingClientRect();
    const peq = [...document.querySelectorAll('button,a[href],select,input:not([type=hidden]),summary,[role=button]')].filter(vis).filter(e => {
      const q = e.getBoundingClientRect(); return q.width < 24 || q.height < 24; }).map(e => { const q = e.getBoundingClientRect(); return nombre(e) + " " + Math.round(q.width) + "x" + Math.round(q.height); });
    const textos = [];
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n; (n = w.nextNode());) {
      const e = n.parentElement; if (!n.nodeValue.trim() || !e || e.closest("script,style,noscript,.sr-only,[hidden]") || !vis(e)) continue;
      const fs = parseFloat(getComputedStyle(e).fontSize); if (fs < 12) textos.push(nombre(e) + " " + fs + "px «" + n.nodeValue.trim().slice(0, 30) + "»");
    }
    const plegable = document.getElementById("tools-toggle");
    return { anchoPagina: document.documentElement.scrollWidth, anchoVentana: innerWidth, mapaArriba: Math.round(mapa.top + scrollY), mapaAlto: Math.round(mapa.height),
      herramientasArriba: Math.round((document.getElementById("tools")?.getBoundingClientRect().top ?? -1) + scrollY),
      pequenos: peq, textosPequenos: textos, total: document.querySelectorAll('button,a[href],select,input:not([type=hidden]),summary').length,
      herramientas: plegable ? { visible: vis(plegable), expandido: plegable.getAttribute("aria-expanded"), cuerpoVisible: vis(document.getElementById("search")) } : null };
  });
  if (m.herramientas) { // el panel plegable se abre y se cierra con el botón
    await pag.click("#tools-toggle"); await pausa(pag, 200);
    m.herramientas.abierto = { expandido: await pag.getAttribute("#tools-toggle", "aria-expanded"), cuerpoVisible: await pag.isVisible("#search") };
    await pag.click("#tools-toggle"); await pausa(pag, 200);
    m.herramientas.cerrado = { expandido: await pag.getAttribute("#tools-toggle", "aria-expanded"), cuerpoVisible: await pag.isVisible("#search") };
  }
  if (process.env.CAPTURAS_DIR) await pag.screenshot({ path: path.join(process.env.CAPTURAS_DIR, "mapa-movil-390x844.png") }); // opcional, para mirar el resultado
  const sal = { ...(await cerrar(pag, r)), medidas: m };
  await ctx.close(); return sal;
}

(async () => {
  const srv = servidor(); await new Promise(ok => srv.listen(0, "127.0.0.1", ok));
  const base = "http://127.0.0.1:" + srv.address().port;
  const b = await chromium.launch({ args: ["--no-sandbox"] });
  const salida = {};
  try {
    salida.portada = await estatica(b, base, "/");
    salida.comprender = await estatica(b, base, "/comprender.html");
    salida.escritorio = await escritorio(b, base);
    salida.permalink = await permalink(b, base);
    salida.movil = await movil(b, base);
  } finally { await b.close(); srv.close(); }
  console.log(JSON.stringify(salida));
})().catch(e => { console.error(e); process.exit(1); });
