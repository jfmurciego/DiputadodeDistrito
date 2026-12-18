/* PROYECTO: Diputado de Distrito
 * CLASE: prueba de navegador (Playwright) del aviso «Fuente no oficial: copia de archivo» en el Explorar de la V4 (T-646, D-257)
 * VERSIÓN: 1.5.0 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_visor_v4_fuente_no_oficial_v1.4.0_20261218.js
 * CAMBIOS 1.5.0 (M-A1-13, auditoría 18-12): la página filtra las peticiones a hosts que no sean 127.* (`route` las aborta); antes el navegador de la prueba intentaba
 * conectar con contador.diputadodedistrito.es. Lo que se comprueba (el aviso por fuente) no cambia.
 * CAMBIOS 1.4.0 (M-A6-09, auditoría 18-12): en móvil (390) las herramientas van plegadas tras #tools-toggle; la prueba las abre antes de elegir el ámbito. Motivo del ajuste: el control ya no está a la vista en ese ancho; lo que se comprueba no cambia.
 * CAMBIOS 1.3.0 (T-785): Murcia (`oficial` + `excepcion` sin_cuadre_oficial) y Valencia (`archivo` + `sin_cuadre_oficial`, caso de Castilla-La Mancha real) con el aviso «Sin cuadre oficial: …».
 * CAMBIOS 1.2.0 (T-736): Asturias (`oficial` + `excepcion` cera_sin_evidencia) con el aviso suave del voto del extranjero.
 * CAMBIOS 1.1.0 (T-649, D-259): tres niveles de `procedencia` en vez de `oficial`.
 * Sirve el sitio como lo deja P40 (/mapa/ = web/visor/v4/mapa, /v2 = web/visor/v2) con un INDEX de doble vuelta sintético: Castilla-La Mancha `archivo` (aviso fuerte),
 * Castilla y León `secundaria` (aviso suave), Andalucía `oficial` y Canarias sin el campo (sin aviso). Salida: un JSON por ancho.
 * CAPTURAS_DIR (opcional) guarda una captura de escritorio (1366) y una de móvil (390), deviceScaleFactor 2. */
"use strict";
const http = require("node:http"), fs = require("node:fs"), path = require("node:path"), crypto = require("node:crypto");
const { chromium } = require("playwright");
const ROOT = path.resolve(__dirname, "../..");
const TIPOS = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".webp": "image/webp", ".json": "application/json", ".png": "image/png", ".svg": "image/svg+xml" };
// ids del visor desde la tabla maestra (T-220): AUT01 Andalucía, AUT07 Castilla y León, AUT03 Asturias, AUT08 Castilla-La Mancha
const TABLA = fs.readFileSync(path.join(ROOT, "motor/configuracion/notacion_territorial.csv"), "utf8").split("\n");
const leg = c => TABLA.find(l => l.startsWith(c + ",")).trim().split(",").at(-1);
const MUR = leg("AUT14"), VAL = leg("AUT10"), AND = leg("AUT01"), AST = leg("AUT03"), CAN = leg("AUT05"), CYL = leg("AUT07"), CLM = leg("AUT08");
const hex = "a".repeat(64);
const ent = (id, clave, procedencia, excepcion) => ({ id, ambito: "AUT", nombre: clave, etiqueta: clave, clave_visor: clave, eleccion: "2023-05", distritos: 2, run_m08: "1",
  aproximado_en_distrito: false, nivel: "seccion", resultados: { ruta: id + "/r.csv", sha256: hex }, detalle: { ruta: id + "/d.csv", sha256: hex },
  ...(procedencia === undefined ? {} : { procedencia }), ...(excepcion ? { excepcion } : {}) });
const INDEX = JSON.stringify({ schema: "ddd.v4-doble-vuelta/1.1", eleccion: "2023-07",
  territorios: [ent("aut01", AND, "oficial"), ent("aut14", MUR, "oficial", { tipo: "sin_cuadre_oficial", referencia: "2,2 % de los votos sin desglosar" }), ent("aut10", VAL, "archivo", { tipo: "sin_cuadre_oficial", referencia: "sin total oficial independiente" }), ent("aut03", AST, "oficial", { tipo: "cera_sin_evidencia", referencia: "decisión del propietario 05-12" }), ent("aut05", CAN), ent("aut07", CYL, "secundaria"), ent("aut08", CLM, "archivo")], sin_doble_vuelta: [] });
const FUENTES = { "/datos/INDEX.json": path.join(ROOT, "datos/abiertos/INDEX.json") };
function ruta(u) {
  if (u === "/mapa/datos/INDEX.json") return { cuerpo: INDEX, tipo: "application/json" };
  if (u === "/mapa/datos.json") return { cuerpo: "{}", tipo: "application/json" }; // sin origen remoto: rutas relativas al sitio
  if (u === "/data/viewer-results.json") return { cuerpo: JSON.stringify({ results: [] }), tipo: "application/json" };
  let f = FUENTES[u];
  if (!f && u.startsWith("/mapa/")) f = path.join(ROOT, "web/visor/v4", u);
  if (!f && u.startsWith("/v2/")) f = path.join(ROOT, "web/visor", u); // mudanza:sitio (T-762: visor/v2 vive en web/visor/v2)
  if (!f && /^\/(assets|styles\.css|tokens-bloques\.css|app\.js|tokens)/.test(u)) f = path.join(ROOT, "web/visor/v4", u);
  if (!f || !fs.existsSync(f) || fs.statSync(f).isDirectory()) return null;
  return { cuerpo: fs.readFileSync(f), tipo: TIPOS[path.extname(f)] || "application/octet-stream" };
}
const servidor = () => http.createServer((req, res) => {
  let u = decodeURIComponent(req.url.split("?")[0]); if (u === "/mapa/") u = "/mapa/index.html";
  const r = ruta(u);
  if (!r) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "content-type": r.tipo }); res.end(r.cuerpo);
});

async function leer(pag, region) {
  await pag.selectOption("#election-region", region);
  await pag.waitForTimeout(400);
  return pag.evaluate(() => { const a = document.getElementById("fuente-aviso"), r = a.getBoundingClientRect(), cs = getComputedStyle(a);
    return { texto: a.textContent, visible: !a.hidden && cs.display !== "none" && r.width > 0 && r.height > 0, dentro: r.left >= 0 && r.right <= innerWidth }; });
}

(async () => {
  const srv = servidor(); await new Promise(ok => srv.listen(0, "127.0.0.1", ok));
  const url = "http://127.0.0.1:" + srv.address().port + "/mapa/";
  const b = await chromium.launch({ args: ["--no-sandbox"] });
  const salida = [];
  for (const [nombre, w, h] of [["escritorio", 1366, 800], ["movil", 390, 844]]) {
    const pag = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 2 });
    await pag.route(u => !u.hostname.startsWith("127."), r => r.abort()); // M-A1-13: sin red externa (la prueba solo habla con el servidor local)
    await pag.goto(url, { waitUntil: "load" });
    await pag.waitForFunction(() => document.querySelector("#map canvas, #map .maplibregl-canvas"), null, { timeout: 30000 });
    await pag.waitForTimeout(1500);
    if (await pag.isVisible("#tools-toggle")) await pag.click("#tools-toggle");
    await pag.click('#scope button[data-value="autonomico"]');
    const r = { nombre, ancho: w };
    r.archivo = await leer(pag, CLM);
    if (process.env.CAPTURAS_DIR) { await pag.locator(".map-shell").scrollIntoViewIfNeeded(); await pag.screenshot({ path: path.join(process.env.CAPTURAS_DIR, "aviso-fuerte-clm-" + nombre + ".png") }); }
    r.secundaria = await leer(pag, CYL);
    if (process.env.CAPTURAS_DIR) { await pag.locator(".map-shell").scrollIntoViewIfNeeded(); await pag.screenshot({ path: path.join(process.env.CAPTURAS_DIR, "aviso-suave-cyl-" + nombre + ".png") }); }
    r.asturias = await leer(pag, AST);
    if (process.env.CAPTURAS_DIR) { await pag.locator(".map-shell").scrollIntoViewIfNeeded(); await pag.screenshot({ path: path.join(process.env.CAPTURAS_DIR, "aviso-excepcion-asturias-" + nombre + ".png") }); }
    r.murcia = await leer(pag, MUR);
    r.valencia = await leer(pag, VAL);
    r.oficial = await leer(pag, AND);
    r.sin_campo = await leer(pag, CAN);
    salida.push(r); await pag.close();
  }
  await b.close(); srv.close();
  console.log(JSON.stringify(salida));
})().catch(e => { console.error(e); process.exit(1); });
