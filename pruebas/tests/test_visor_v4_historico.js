/* PROYECTO: Diputado de Distrito
 * CLASE: prueba de navegador del Explorar de la V4 con las seis generales (T-644, D-254; se llama test_visor_v4_* para que la lista RUTAS_WEB y el job `web` de P90 la recojan)
 * VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
 * Monta el sitio como lo hace P40 (web/visor/v4 en la raíz, web/visor/v2/ en /v2/, datos/ de datos/abiertos/INDEX.json, rotacion.json generado por
 * motor/herramientas/generar_rotacion_visor.py de datos/resultados/historico/rotacion) y abre /mapa/ en Chromium (Playwright). Los GeoJSON de distritos
 * (M06, 50 MB, no versionados) se sustituyen por K franjas del recuadro de cada provincia: lo que se prueba es la lectura y el color del histórico, no la geometría.
 * Para cada elección (2011, 2015, 2016, 2019-04, 2019-11, 2023) y en cuatro vistas (España entera, Álava, Madrid y Teruel): la capa de distritos existe, todos sus distritos llevan ganador
 * y color, y no sale «no está materializada». Salida: un JSON por elección. CAPTURAS_DIR (opcional): capturas de escritorio y de móvil (deviceScaleFactor 2). */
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

const leer = () => ({ e: document.body.dataset.eleccion, n: Number(document.body.dataset.distritos), c: Number(document.body.dataset.coloreados),
  colores: document.body.dataset.colores || "", aviso: document.getElementById("map-notice").textContent, pie: document.getElementById("map-caption").textContent, leyenda: document.getElementById("legend").textContent, ficha: document.querySelector(".insights").textContent,
  boton: [...document.querySelectorAll("#elections button")].filter(b => b.getAttribute("aria-pressed") === "true").map(b => b.textContent) });

async function esperar(pag, id, n) {
  await pag.waitForFunction(([id, n]) => document.body.dataset.eleccion === id && Number(document.body.dataset.distritos) === n && document.body.dataset.coloreados !== undefined, [id, n], { timeout: 60000 });
  await pag.waitForTimeout(300);
}

(async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "t644-"));
  const srv = servidor(tmp); await new Promise(ok => srv.listen(0, "127.0.0.1", ok));
  const url = "http://127.0.0.1:" + srv.address().port + "/mapa/index.html";
  const b = await chromium.launch({ args: ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
  const ctxs = [["escritorio", { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 }],
    ["movil", { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }]];
  const salida = [];
  for (const [nombre, opc] of ctxs) {
    const ctx = await b.newContext(opc);
    await ctx.route(u => !u.hostname.startsWith("127."), r => r.abort()); // sin red externa (contador, teselas)
    const pag = await ctx.newPage();
    const errores = []; pag.on("pageerror", e => errores.push(String(e)));
    await pag.goto(url, { waitUntil: "load" });
    await pag.waitForSelector("#elections button");
    if (nombre === "escritorio") {
      for (const [id, etq] of ELECCIONES) {
        await pag.locator("#elections button", { hasText: etq }).click();
        await esperar(pag, id, 407);
        salida.push({ vista: "espana", ancho: opc.viewport.width, eleccion: id, ...(await pag.evaluate(leer)) });
      }
      // tres provincias, con cada elección: Álava (3 distritos), Madrid (59; Cs en abr. 2019) y Teruel (1; Teruel Existe en nov. 2019)
      for (const [prov, n, vista] of [["Álava", 3, "cod01"], ["Madrid", 59, "cod28"], ["Teruel", 1, "cod44"]]) {
        await pag.fill("#search", prov); await pag.press("#search", "Enter");
        for (const [id, etq] of ELECCIONES) {
          await pag.locator("#elections button", { hasText: etq }).click();
          await esperar(pag, id, n);
          salida.push({ vista, ancho: opc.viewport.width, eleccion: id, ...(await pag.evaluate(leer)) });
        }
      }
    }
    if (process.env.CAPTURAS_DIR) { // nov. 2011 en España entera y abr. 2019 en Madrid (7 distritos de Cs)
      for (const [id, etq, prov, n] of [["201111", "nov. 2011", "", 407], ["201904", "abr. 2019", "Madrid", 59]]) {
        await pag.evaluate(() => { document.getElementById("reset-map").click(); });
        if (prov) { await pag.fill("#search", prov); await pag.press("#search", "Enter"); }
        await pag.locator("#elections button", { hasText: etq }).click();
        await esperar(pag, id, n);
        await pag.locator("#map").scrollIntoViewIfNeeded(); await pag.waitForTimeout(1200);
        await pag.screenshot({ path: path.join(process.env.CAPTURAS_DIR, `historico-${id}-${nombre}.png`) });
      }
    }
    salida.push({ vista: "errores", ancho: opc.viewport.width, errores });
    await ctx.close();
  }
  await b.close(); srv.close(); fs.rmSync(tmp, { recursive: true, force: true });
  console.log(JSON.stringify(salida));
})().catch(e => { console.error(e); process.exit(1); });
