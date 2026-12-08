/* PROYECTO: Diputado de Distrito
 * CLASE: prueba de navegador (Playwright) del Explorar de la V4 con el servidor de datos caído (T-671; se llama test_visor_v4_* para que RUTAS_WEB y el job `web` de P90 la recojan)
 * VERSIÓN: 1.1.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_visor_v4_datos_caidos_v1.0.0_20261202.js
 * CAMBIOS 1.1.0 (T-674): con DDD_SITIO_R2=<directorio> sirve ESE árbol tal cual (el que recibiría el bucket ddd-web-sitio: lo que escribe publicar_sitio_r2.py), en la raíz y sin
 *   ayudas del repo; así la prueba demuestra que el plan B vive solo de lo que sube esa herramienta. Sin la variable, igual que en 1.0.0.
 * Sirve el sitio como lo deja P40 (/mapa/ = web/visor/v4/mapa, /v2/ = web/visor/v2, datos/ de datos/abiertos/INDEX.json) con mapa/datos.json apuntando a
 * https://datos.diputadodedistrito.es/web/actual/actual.json, como en producción desde #1140. Tres casos: «red» (la petición a datos.* se corta, como
 * un CORS sin configurar), «formato» (el índice llega con un formato desconocido) y «huella» (el índice llega, pero provincias.json no casa con su sha256).
 * Salida: un JSON por caso con las provincias pintadas, el origen de los datos y el aviso. */
"use strict";
const http = require("node:http"), fs = require("node:fs"), path = require("node:path");
const { chromium } = require("playwright");
const RAIZ = path.resolve(__dirname, "../..");
const ACTUAL = "https://datos.diputadodedistrito.es/web/actual/actual.json";
const TIPOS = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".webp": "image/webp", ".json": "application/json", ".png": "image/png", ".svg": "image/svg+xml", ".md": "text/plain" };

function servidor() {
  const sitioR2 = process.env.DDD_SITIO_R2 ? path.resolve(process.env.DDD_SITIO_R2) : "";
  if (sitioR2) return http.createServer((req, res) => {
    const u = decodeURIComponent(req.url.split("?")[0]);
    let p = path.join(sitioR2, u);
    if (p.endsWith(path.sep)) p += "index.html";
    if (!p.startsWith(sitioR2) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { "content-type": TIPOS[path.extname(p)] || "application/octet-stream" }); res.end(fs.readFileSync(p));
  });
  const envia = (res, cuerpo, tipo) => { res.writeHead(200, { "content-type": tipo }); res.end(cuerpo); };
  return http.createServer((req, res) => {
    const u = decodeURIComponent(req.url.split("?")[0]);
    if (u === "/mapa/datos.json") return envia(res, JSON.stringify({ actual: ACTUAL }), TIPOS[".json"]);
    if (u === "/datos/INDEX.json") return envia(res, fs.readFileSync(path.join(RAIZ, "datos/abiertos/INDEX.json")), TIPOS[".json"]);
    const base = u.startsWith("/v2/") ? path.join(RAIZ, "web/visor") : path.join(RAIZ, "web/visor/v4"); // mudanza:sitio (T-762: visor/v2 vive en web/visor/v2)
    let p = path.join(base, u);
    if (p.endsWith(path.sep)) p += "index.html";
    if (!p.startsWith(base) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
    envia(res, fs.readFileSync(p), TIPOS[path.extname(p)] || "application/octet-stream");
  });
}

const CORS = { "access-control-allow-origin": "*", "content-type": "application/json" };
const CASOS = {
  red: r => r.abort("failed"),
  formato: r => r.fulfill({ status: 200, headers: CORS, body: JSON.stringify({ version_formato: 99 }) }),
  huella: r => {
    const u = new URL(r.request().url());
    if (u.pathname.endsWith("/actual.json"))
      return r.fulfill({ status: 200, headers: CORS, body: JSON.stringify({ version_formato: 1, comunes: { ficheros: { "v2/datos/provincias.json": "0".repeat(64) } }, mapas: {} }) });
    return r.fulfill({ status: 200, headers: CORS, body: '{"type":"FeatureCollection","features":[]}' });
  },
};

(async () => {
  const srv = servidor(); await new Promise(ok => srv.listen(0, "127.0.0.1", ok));
  const url = "http://127.0.0.1:" + srv.address().port + "/mapa/";
  const b = await chromium.launch({ args: ["--no-sandbox"] });
  const salida = [];
  for (const [caso, manejar] of Object.entries(CASOS)) {
    const ctx = await b.newContext({ viewport: { width: 1366, height: 800 } });
    await ctx.route(u => u.hostname === "datos.diputadodedistrito.es", manejar);
    await ctx.route(u => !u.hostname.startsWith("127.") && u.hostname !== "datos.diputadodedistrito.es", r => r.abort()); // sin red externa (contador, teselas)
    const pag = await ctx.newPage();
    await pag.goto(url, { waitUntil: "load" });
    let listo = true;
    try { await pag.waitForFunction(() => document.body.dataset.ready === "1", null, { timeout: 30000 }); } catch (e) { listo = false; }
    await pag.waitForTimeout(500);
    salida.push({ caso, listo, ...(await pag.evaluate(() => ({ provincias: Number(document.body.dataset.provincias || 0), origen: document.body.dataset.origenDatos || "",
      aviso: document.getElementById("map-notice").textContent }))) });
    await ctx.close();
  }
  await b.close(); srv.close();
  console.log(JSON.stringify(salida));
})().catch(e => { console.error(e); process.exit(1); });
