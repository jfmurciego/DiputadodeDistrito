/* PROYECTO: Diputado de Distrito
 * CLASE: prueba de la portada (T-621): el texto del héroe no pisa el mapa de España a ningún ancho
 * VERSIÓN: 1.1.0 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_t621_portada_solape_v1.0.0_20261218.js
 * CAMBIOS 1.1.0 (M-A1-13, auditoría 18-12): la página filtra las peticiones a hosts que no sean 127.* (`route` las aborta); antes el navegador de la prueba intentaba
 * conectar con contador.diputadodedistrito.es. Lo que se mide (solapes por ancho) no cambia.
 * Mide getBoundingClientRect de .hero-content, de cada hijo y de cada línea de texto contra .hero-map (solo cuentan si comparten franja vertical).
 * Salida: un JSON con los solapes por ancho. CAPTURAS_DIR (opcional) guarda una captura por ancho (deviceScaleFactor 2). */
"use strict";
const http = require("node:http"), fs = require("node:fs"), path = require("node:path");
const { chromium } = require("playwright");
const RAIZ = path.resolve(__dirname, "../../web/visor/v4");
const ANCHOS = process.env.ANCHOS ? process.env.ANCHOS.split(",").map(Number) : [1024, 1100, 1280, 1325, 1366, 1440, 1600, 1920, 390];
const MARGEN = 8; // px mínimos entre el texto y el mapa cuando comparten franja vertical
const TIPOS = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".webp": "image/webp", ".json": "application/json", ".png": "image/png" };

function servidor() {
  return http.createServer((req, res) => {
    let p = path.join(RAIZ, decodeURIComponent(req.url.split("?")[0]));
    if (p.endsWith(path.sep)) p += "index.html";
    if (!p.startsWith(RAIZ) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { "content-type": TIPOS[path.extname(p)] || "application/octet-stream" });
    fs.createReadStream(p).pipe(res);
  });
}

function medir() {
  const r = e => { const b = e.getBoundingClientRect(); return { x0: b.left, x1: b.right, y0: b.top, y1: b.bottom }; };
  const mapa = r(document.querySelector(".hero-map img"));
  const cont = document.querySelector(".hero-content");
  const cs = getComputedStyle(cont), c0 = r(cont);
  // el relleno inferior de móvil es hueco reservado para el mapa: se mide la caja de contenido
  const cajas = [["hero-content", { ...c0, y0: c0.y0 + parseFloat(cs.paddingTop), y1: c0.y1 - parseFloat(cs.paddingBottom) }]];
  for (const h of cont.children) {
    const n = h.className || h.tagName.toLowerCase();
    cajas.push([n, r(h)]);
    const it = document.createTreeWalker(h, NodeFilter.SHOW_TEXT); // líneas reales de texto: un hijo puede desbordar su caja
    for (let t; (t = it.nextNode());) {
      if (!t.textContent.trim()) continue;
      const rng = document.createRange(); rng.selectNodeContents(t);
      for (const l of rng.getClientRects()) if (l.width) cajas.push([n + ":texto", { x0: l.left, x1: l.right, y0: l.top, y1: l.bottom }]);
    }
  }
  return { mapa, cajas };
}

(async () => {
  const srv = servidor(); await new Promise(ok => srv.listen(0, "127.0.0.1", ok));
  const url = "http://127.0.0.1:" + srv.address().port + "/index.html";
  const b = await chromium.launch({ args: ["--no-sandbox"] });
  const salida = [];
  for (const w of ANCHOS) {
    const pag = await b.newPage({ viewport: { width: w, height: 900 }, deviceScaleFactor: 2 });
    await pag.route(u => !u.hostname.startsWith("127."), r => r.abort()); // M-A1-13: sin red externa (la prueba solo habla con el servidor local)
    await pag.goto(url, { waitUntil: "load" });
    await pag.evaluate(() => document.fonts.ready);
    const { mapa, cajas } = await pag.evaluate(medir);
    const cruces = cajas.filter(([, c]) => c.x1 > mapa.x0 - MARGEN && c.x0 < mapa.x1 && c.y1 > mapa.y0 && c.y0 < mapa.y1)
      .map(([n, c]) => ({ caja: n, derecha: Math.round(c.x1), mapa_izquierda: Math.round(mapa.x0), arriba: Math.round(c.y0), abajo: Math.round(c.y1) }));
    salida.push({ ancho: w, cruces });
    if (process.env.CAPTURAS_DIR) {
      await pag.evaluate(() => window.scrollTo(0, 0));
      await pag.screenshot({ path: path.join(process.env.CAPTURAS_DIR, "portada-" + w + ".png"), clip: { x: 0, y: 0, width: w, height: 700 } });
    }
    await pag.close();
  }
  await b.close(); srv.close();
  console.log(JSON.stringify(salida));
})().catch(e => { console.error(e); process.exit(1); });
