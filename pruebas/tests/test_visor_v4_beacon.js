/* PROYECTO: Diputado de Distrito
 * CLASE: prueba del beacon de visitas del mapa V4 (T-665): qué envía el mapa al contador
 * VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
 * Carga /mapa/ de web/visor/v4 en Chromium, intercepta la petición al contador (no sale a la red) y escribe un JSON con método, URL, cuerpo y cabeceras. */
"use strict";
const http = require("node:http"), fs = require("node:fs"), path = require("node:path");
const { chromium } = require("playwright");
const RAIZ = path.resolve(__dirname, "../../web/visor/v4");
const TIPOS = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".webp": "image/webp", ".json": "application/json", ".png": "image/png" };

const srv = http.createServer((req, res) => {
  let p = path.join(RAIZ, decodeURIComponent(req.url.split("?")[0]));
  if (p.endsWith(path.sep)) p += "index.html";
  if (!p.startsWith(RAIZ) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "content-type": TIPOS[path.extname(p)] || "application/octet-stream" });
  fs.createReadStream(p).pipe(res);
});

(async () => {
  await new Promise(ok => srv.listen(0, "127.0.0.1", ok));
  const b = await chromium.launch({ args: ["--no-sandbox"] });
  const pag = await b.newPage();
  const peticiones = [];
  await pag.route("https://contador.diputadodedistrito.es/**", ruta => {
    const r = ruta.request();
    peticiones.push({ metodo: r.method(), url: r.url(), cuerpo: r.postData(), cabeceras: r.headers() });
    return ruta.fulfill({ status: 204 });
  });
  await pag.goto("http://127.0.0.1:" + srv.address().port + "/mapa/", { waitUntil: "load" });
  for (let i = 0; i < 50 && !peticiones.length; i++) await pag.waitForTimeout(100);
  await pag.waitForTimeout(500); // por si el mapa enviara un segundo beacon
  await b.close(); srv.close();
  console.log(JSON.stringify(peticiones));
})().catch(e => { console.error(e); process.exit(1); });
