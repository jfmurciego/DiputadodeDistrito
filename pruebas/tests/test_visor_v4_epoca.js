/* PROYECTO: Diputado de Distrito
 * CLASE: prueba de navegador de la capa «Distritos de su época» del Explorar de la V4 (T-599 PR 5b, D-125, D-154; se llama test_visor_v4_* para que la lista RUTAS_WEB y el job `web` de P90 la recojan)
 * VERSIÓN: 1.0.0 · FECHA: 2026-12-05 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
 * Monta el sitio como test_visor_v4_historico.js (web/visor/v4 en la raíz, web/visor/v2 en /v2/, datos/abiertos/INDEX.json) y añade a /data/viewer-results.json los `historico_m08` de dos provincias por elección
 * (Álava en verde, Madrid en ámbar con su aviso) con un M08 sintético en /data/results/epoca/<AAAA-MM>/<nacNN>/<run>/m08.geojson (K franjas del recuadro de la provincia; K = escaños del contrato de la elección,
 * leídos de motor/configuracion/historico_epoca/contrato_AAAA_MM.json). Lo que se prueba es la lectura, el color, la etiqueta y el aviso, no la geometría. Para cada una de las cinco elecciones: el botón
 * #epoca-toggle existe, activarlo pinta solo los distritos de esas dos provincias (K de Álava + K de Madrid) con ganador y color, la etiqueta es «Distritos de <fecha>, con datos de esa época», sale el aviso ámbar,
 * una provincia sin mapa de su época (Teruel) lo dice y desactivarlo vuelve a los 407 distritos de hoy. En 2023 no hay botón. Salida: un JSON por elección. */
"use strict";
const http = require("node:http"), fs = require("node:fs"), path = require("node:path");
const { chromium } = require("playwright");
const RAIZ = path.resolve(__dirname, "../..");
const ELECCIONES = [["201111", "nov. 2011", "2011-11", "Distritos de 20 de noviembre de 2011, con datos de esa época"],
  ["201512", "dic. 2015", "2015-12", "Distritos de 20 de diciembre de 2015, con datos de esa época"],
  ["201606", "jun. 2016", "2016-06", "Distritos de 26 de junio de 2016, con datos de esa época"],
  ["201904", "abr. 2019", "2019-04", "Distritos de 28 de abril de 2019, con datos de esa época"],
  ["201911", "nov. 2019", "2019-11", "Distritos de 10 de noviembre de 2019, con datos de esa época"]];
const AVISO = "Población estimada en parte de las secciones";
const TIPOS = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".webp": "image/webp", ".json": "application/json", ".geojson": "application/geo+json",
  ".png": "image/png", ".jpg": "image/jpeg", ".ico": "image/x-icon", ".svg": "image/svg+xml", ".csv": "text/csv", ".md": "text/plain" };
const GANADORES = ["PP", "PSOE", "EAJ-PNV", "EH BILDU", "VOX", "SUMAR"];

function franjas(geom, k, props) {
  let x0 = 180, y0 = 90, x1 = -180, y1 = -90;
  (function w(c) { if (typeof c[0] === "number") { x0 = Math.min(x0, c[0]); x1 = Math.max(x1, c[0]); y0 = Math.min(y0, c[1]); y1 = Math.max(y1, c[1]); } else c.forEach(w); })(geom.coordinates);
  const a = (x1 - x0) / k;
  return { type: "FeatureCollection", features: Array.from({ length: k }, (_, i) => {
    const l = x0 + i * a, r = l + a;
    return { type: "Feature", properties: props(i), geometry: { type: "Polygon", coordinates: [[[l, y0], [r, y0], [r, y1], [l, y1], [l, y0]]] } };
  }) };
}
const escanos = (anioMes, cod) => JSON.parse(fs.readFileSync(path.join(RAIZ, `motor/configuracion/historico_epoca/contrato_${anioMes.replace("-", "_")}.json`), "utf8")).provincias[cod].K;

function servidor() {
  const idx = JSON.parse(fs.readFileSync(path.join(RAIZ, "datos/abiertos/INDEX.json"), "utf8"));
  const prov = JSON.parse(fs.readFileSync(path.join(RAIZ, "web/visor/v2/datos/provincias.json"), "utf8"));
  const tmp = fs.mkdtempSync(path.join(require("node:os").tmpdir(), "t599-")), rotF = path.join(tmp, "rotacion.json");
  require("node:child_process").execFileSync("python3", [path.join(RAIZ, "motor/herramientas/generar_rotacion_visor.py"), "--salida", rotF], { stdio: "pipe" });
  const rot = JSON.parse(fs.readFileSync(rotF, "utf8"));
  const results = [];
  for (const [, , fecha] of ELECCIONES) for (const [cod, semaforo] of [["01", "verde"], ["28", "ambar"]]) {
    results.push({ id: `hm08-nac${cod}-${fecha}`, kind: "historico_m08", territory_id: `nac${cod}`, run_id: "1001", election_date: fecha + "-10", publication_status: "PUBLICABLE",
      viewer_path: `data/results/epoca/${fecha}/nac${cod}/1001/m08.geojson`, semaforo, aviso_epoca: semaforo === "ambar" ? AVISO : null, expected_districts: escanos(fecha, cod) });
  }
  const envia = (res, cuerpo, tipo) => { res.writeHead(200, { "content-type": tipo }); res.end(cuerpo); };
  return http.createServer((req, res) => {
    const u = decodeURIComponent(req.url.split("?")[0]);
    if (u === "/mapa/datos.json") return envia(res, '{"actual":""}', TIPOS[".json"]);
    if (u === "/datos/INDEX.json") return envia(res, JSON.stringify(idx), TIPOS[".json"]);
    if (u === "/v2/datos/rotacion.json") return envia(res, JSON.stringify(rot), TIPOS[".json"]);
    if (u === "/data/viewer-results.json") return envia(res, JSON.stringify({ results }), TIPOS[".json"]);
    let m = /^\/data\/results\/epoca\/(\d{4}-\d{2})\/nac(\d\d)\/1001\/m08\.geojson$/.exec(u);
    if (m) {
      const f = prov.features.find(x => x.properties.cod === m[2]), k = escanos(m[1], m[2]);
      return envia(res, JSON.stringify(franjas(f.geometry, k, i => ({ district_id: i + 1, district_pop: 100000, winner_party: GANADORES[i % GANADORES.length], winner_votes: 1000, total_votes: 3000, winner_share: 0.33 }))), TIPOS[".geojson"]);
    }
    m = /^\/datos\/(nac\d\d)\/distritos\.geojson$/.exec(u);
    if (m) {
      const f = prov.features.find(x => x.properties.cod === m[1].slice(3));
      return envia(res, JSON.stringify(franjas(f.geometry, idx.territorios[m[1]].n_distritos, i => ({ distrito: i + 1, district_pop: 100000, section_count: 10, municipality_count: 3 }))), TIPOS[".geojson"]);
    }
    const base = u.startsWith("/v2/") ? path.join(RAIZ, "web/visor") : path.join(RAIZ, "web/visor/v4"); // mudanza:sitio (T-762: visor/v2 vive en web/visor/v2)
    let p = path.join(base, u);
    if (p.endsWith(path.sep)) p += "index.html";
    if (!p.startsWith(base) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
    envia(res, fs.readFileSync(p), TIPOS[path.extname(p)] || "application/octet-stream");
  });
}

const leer = () => ({ e: document.body.dataset.eleccion, epoca: document.body.dataset.epoca, n: Number(document.body.dataset.distritos), c: Number(document.body.dataset.coloreados),
  colores: document.body.dataset.colores || "", aviso: document.getElementById("map-notice").textContent, pie: document.getElementById("map-caption").textContent,
  toggle: !!document.getElementById("epoca-toggle"), pulsado: document.getElementById("epoca-toggle")?.getAttribute("aria-pressed") || "" });

async function esperar(pag, n, epoca) {
  await pag.waitForFunction(([n, epoca]) => document.body.dataset.epoca === epoca && Number(document.body.dataset.distritos) === n, [n, epoca], { timeout: 60000 });
  await pag.waitForTimeout(300);
}

(async () => {
  const srv = servidor(); await new Promise(ok => srv.listen(0, "127.0.0.1", ok));
  const url = "http://127.0.0.1:" + srv.address().port + "/mapa/index.html";
  const b = await chromium.launch({ args: ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  await ctx.route(u => !u.hostname.startsWith("127."), r => r.abort());
  const pag = await ctx.newPage();
  const errores = []; pag.on("pageerror", e => errores.push(String(e)));
  await pag.goto(url, { waitUntil: "load" });
  await pag.waitForSelector("#elections button");
  const salida = [];
  for (const [id, etq, fecha, pie] of ELECCIONES) {
    await pag.locator("#elections button", { hasText: etq }).click();
    const k0 = escanos(fecha, "01") + escanos(fecha, "28");
    await esperar(pag, k0, "1"); // D-302: al elegir la elección ya se pinta la época
    salida.push({ paso: "cobertura", eleccion: id, nota: await pag.textContent("#election-note"), ...(await pag.evaluate(leer)) });
    await pag.click("#epoca-toggle");
    await esperar(pag, 407, "0");
    salida.push({ paso: "hoy", eleccion: id, esperado: 407, ...(await pag.evaluate(leer)) });
    await pag.click("#epoca-toggle");
    const k = escanos(fecha, "01") + escanos(fecha, "28");
    await esperar(pag, k, "1");
    salida.push({ paso: "epoca", eleccion: id, esperado: k, pie_esperado: pie, ...(await pag.evaluate(leer)) });
    await pag.fill("#search", "Teruel"); await pag.press("#search", "Enter");
    await esperar(pag, 0, "1");
    salida.push({ paso: "sin_mapa", eleccion: id, esperado: 0, ...(await pag.evaluate(leer)) });
    await pag.click("#reset-map");
    await pag.click("#epoca-toggle");
    await esperar(pag, 407, "0");
    salida.push({ paso: "vuelta", eleccion: id, esperado: 407, ...(await pag.evaluate(leer)) });
  }
  await pag.locator("#elections button", { hasText: "jul. 2023" }).click();
  await pag.waitForTimeout(800);
  salida.push({ paso: "2023", eleccion: "202307", ...(await pag.evaluate(leer)) });
  salida.push({ paso: "errores", errores });
  await b.close(); srv.close();
  console.log(JSON.stringify(salida));
})().catch(e => { console.error(e); process.exit(1); });
