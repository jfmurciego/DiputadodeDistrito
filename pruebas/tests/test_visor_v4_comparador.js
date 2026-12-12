/* PROYECTO: Diputado de Distrito
 * CLASE: prueba de navegador del Explorar de la V4 con las seis generales (comparador entre legislaturas; se llama test_visor_v4_* para que la lista RUTAS_WEB y el job `web` de P90 la recojan)
 * VERSIÓN: 1.0.0 · FECHA: 2026-12-12 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
 * Monta el sitio como lo hace P40 (web/visor/v4 en la raíz, web/visor/v2/ en /v2/, datos/ de datos/abiertos/INDEX.json, rotacion.json generado por
 * motor/herramientas/generar_rotacion_visor.py de datos/resultados/historico/rotacion) y abre /mapa/ en Chromium (Playwright). Los GeoJSON de distritos
 * (M06, 50 MB, no versionados) se sustituyen por K franjas del recuadro de cada provincia: lo que se prueba es la lectura y el color del histórico, no la geometría.
 * Abre el panel «Evolución», elige dos generales y comprueba el resumen (cuántos distritos cambian de ganador), la capa de cambios del mapa y el estado «sin cambios» con dos elecciones iguales. Salida: un JSON. */
"use strict";
const http = require("node:http"), fs = require("node:fs"), os = require("node:os"), path = require("node:path");
const { execFileSync } = require("node:child_process");
const { chromium } = require("playwright");
const RAIZ = path.resolve(__dirname, "../..");
const ELECCIONES = [["201111", "nov. 2011"], ["201512", "dic. 2015"], ["201606", "jun. 2016"], ["201904", "abr. 2019"], ["201911", "nov. 2019"], ["202307", "jul. 2023"]];
const TIPOS = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".webp": "image/webp", ".json": "application/json", ".geojson": "application/geo+json",
  ".png": "image/png", ".jpg": "image/jpeg", ".ico": "image/x-icon", ".svg": "image/svg+xml", ".csv": "text/csv", ".md": "text/plain" };

function franjas(geom, k, d0) { // K franjas verticales del recuadro de la provincia (distrito público 1..K)
  let x0 = 180, y0 = 90, x1 = -180, y1 = -90;
  (function w(c) { if (typeof c[0] === "number") { x0 = Math.min(x0, c[0]); x1 = Math.max(x1, c[0]); y0 = Math.min(y0, c[1]); y1 = Math.max(y1, c[1]); } else c.forEach(w); })(geom.coordinates);
  const a = (x1 - x0) / k;
  return { type: "FeatureCollection", features: Array.from({ length: k }, (_, i) => {
    const l = x0 + i * a, r = l + a;
    return { type: "Feature", properties: { distrito: i + 1, district_pop: 100000, section_count: 10, municipality_count: 3 },
      geometry: { type: "Polygon", coordinates: [[[l, y0], [r, y0], [r, y1], [l, y1], [l, y0]]] } };
  }) };
}

function servidor(tmp) {
  const idx = JSON.parse(fs.readFileSync(path.join(RAIZ, "datos/abiertos/INDEX.json"), "utf8"));
  const prov = JSON.parse(fs.readFileSync(path.join(RAIZ, "web/visor/v2/datos/provincias.json"), "utf8"));
  const rot = path.join(tmp, "rotacion.json");
  execFileSync("python3", [path.join(RAIZ, "motor/herramientas/generar_rotacion_visor.py"), "--salida", rot], { stdio: "pipe" });
  const envia = (res, cuerpo, tipo) => { res.writeHead(200, { "content-type": tipo }); res.end(cuerpo); };
  return http.createServer((req, res) => {
    const u = decodeURIComponent(req.url.split("?")[0]);
    if (u === "/mapa/datos.json") return envia(res, '{"actual":""}', TIPOS[".json"]);
    if (u === "/datos/INDEX.json") return envia(res, JSON.stringify(idx), TIPOS[".json"]);
    if (u === "/v2/datos/rotacion.json") return envia(res, fs.readFileSync(rot), TIPOS[".json"]);
    const m = /^\/datos\/(nac\d\d)\/distritos\.geojson$/.exec(u);
    if (m) {
      const f = prov.features.find(x => x.properties.cod === m[1].slice(3));
      return envia(res, JSON.stringify(franjas(f.geometry, idx.territorios[m[1]].n_distritos)), TIPOS[".geojson"]);
    }
    const base = u.startsWith("/v2/") ? path.join(RAIZ, "web/visor") : path.join(RAIZ, "web/visor/v4"); // mudanza:sitio (T-762: visor/v2 vive en web/visor/v2)
    let p = path.join(base, u.startsWith("/v2/") ? u : u);
    if (p.endsWith(path.sep)) p += "index.html";
    if (!p.startsWith(base) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
    envia(res, fs.readFileSync(p), TIPOS[path.extname(p)] || "application/octet-stream");
  });
}


const leer = () => ({ cambios: document.body.dataset.cambios, n: Number(document.body.dataset.distritos), c: Number(document.body.dataset.coloreados),
  panel: document.getElementById("detail-content").textContent, titulo: document.getElementById("detail-heading").textContent,
  fuerte: (document.querySelector("#detail-content p strong") || {}).textContent || "", leyenda: document.getElementById("legend").textContent,
  pulsado: (document.getElementById("cmp-mapa") || { getAttribute: () => "" }).getAttribute("aria-pressed") });

(async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "cmp-"));
  const srv = servidor(tmp); await new Promise(ok => srv.listen(0, "127.0.0.1", ok));
  const url = "http://127.0.0.1:" + srv.address().port + "/mapa/index.html";
  const b = await chromium.launch({ args: ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.route(u => !u.hostname.startsWith("127."), r => r.abort());
  const pag = await ctx.newPage();
  const errores = []; pag.on("pageerror", e => errores.push(String(e)));
  await pag.goto(url, { waitUntil: "load" });
  await pag.waitForTimeout(4000); await pag.waitForSelector("#elections button");
  await pag.click('[data-panel="evolucion"]');
  const salida = {};
  const fijar = async (a, bb) => { await pag.selectOption("#cmp-a", a); await pag.selectOption("#cmp-b", bb); await pag.waitForTimeout(300); };
  await fijar("201111", "202307");
  salida.resumen_espana = await pag.evaluate(leer);               // sin pintar aún
  await pag.click("#cmp-mapa");
  await pag.waitForFunction(() => document.body.dataset.cambios && Number(document.body.dataset.distritos) === 407, null, { timeout: 60000 });
  await pag.waitForTimeout(300);
  salida.mapa_espana = await pag.evaluate(leer);
  await fijar("201512", "201606");                                  // misma foto en Álava: cambios 0
  await pag.fill("#search", "Álava"); await pag.press("#search", "Enter");
  await pag.waitForFunction(() => Number(document.body.dataset.distritos) === 3 && document.body.dataset.cambios !== undefined, null, { timeout: 60000 });
  await pag.waitForTimeout(300);
  salida.alava_1512_1606 = await pag.evaluate(leer);
  await fijar("201111", "201512");
  await pag.waitForTimeout(500);
  salida.alava_1111_1512 = await pag.evaluate(leer);
  await fijar("201111", "201111");
  salida.iguales = await pag.evaluate(leer);
  salida.errores = errores;
  await b.close(); srv.close(); fs.rmSync(tmp, { recursive: true, force: true });
  console.log(JSON.stringify(salida));
})().catch(e => { console.error(e); process.exit(1); });
