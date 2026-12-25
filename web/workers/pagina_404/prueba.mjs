import test from "node:test";
import assert from "node:assert/strict";
import { manejar, claveDe, PAGINA_404 } from "./worker.js";

const OBJ = { "index.html": "portada", "mapa/index.html": "mapa", "docs/citar.html": "citar" };
const env = { SITIO: { get: async (k) => (k in OBJ ? { body: OBJ[k], httpMetadata: { contentType: "text/html" }, httpEtag: '"x"' } : null) } };
const pedir = (ruta, metodo = "GET") => manejar(new Request("https://diputadodedistrito.es" + ruta, { method: metodo }), env);

test("carpeta sirve su index.html", async () => {
  assert.equal(await (await pedir("/mapa/")).text(), "mapa");
  assert.equal(await (await pedir("/")).text(), "portada");
});
test("sin barra final redirige 301 a la carpeta", async () => {
  const r = await pedir("/mapa");
  assert.equal(r.status, 301);
  assert.equal(r.headers.get("Location"), "/mapa/");
});
test("fichero con extensión se sirve tal cual", async () => {
  assert.equal((await pedir("/docs/citar.html")).status, 200);
});
test("inexistente: 404 en español con noindex, sin caché", async () => {
  const r = await pedir("/docs/nada.html");
  assert.equal(r.status, 404);
  assert.match(await r.text(), /No encontramos esta página/);
  assert.equal(r.headers.get("Cache-Control"), "no-store");
  assert.match(PAGINA_404, /noindex/);
});
test("ruta con .. o POST no llega al bucket", async () => {
  assert.equal((await pedir("/a/%2e%2e/x.html")).status, 404);
  assert.equal((await pedir("/", "POST")).status, 405);
});
test("claveDe", () => { assert.equal(claveDe("/a/"), "a/index.html"); assert.equal(claveDe("/a.js"), "a.js"); });
test("sin cookies ni datos personales en la respuesta", async () => {
  const r = await pedir("/nada.html");
  assert.equal(r.headers.get("Set-Cookie"), null);
});

// ---- M-A6-06 (auditoría 18-12): cabeceras de seguridad y reenvío de Cache-Control / ETag / Range. Esperados: literales escritos a mano. ----
import { CABECERAS } from "./worker.js";
const CSP_ESPERADA = "frame-ancestors 'self'; base-uri 'self'; object-src 'none'";
const PERMISOS_ESPERADOS = "camera=(), geolocation=(), microphone=(), payment=(), usb=()";
const CONTENIDO = "0123456789";
// R2 simulado: entiende If-None-Match y Range (bytes=a-b y bytes=-n) como el real y devuelve lo que devolvería R2.
const r2 = {
  async get(clave, opciones = {}) {
    if (clave !== "datos/mapa.json") return null;
    const base = { size: CONTENIDO.length, httpEtag: '"abc123"', httpMetadata: { contentType: "application/json", cacheControl: "public, max-age=60", contentEncoding: "gzip" } };
    if (opciones.onlyIf?.get("If-None-Match") === '"abc123"') return base; // condición no cumplida: objeto sin cuerpo
    const rango = opciones.range?.get("Range");
    let m;
    if (rango && (m = /^bytes=(\d+)-(\d+)$/.exec(rango))) return { ...base, range: { offset: +m[1], length: +m[2] - +m[1] + 1 }, body: CONTENIDO.slice(+m[1], +m[2] + 1) };
    if (rango && (m = /^bytes=-(\d+)$/.exec(rango))) return { ...base, range: { suffix: +m[1] }, body: CONTENIDO.slice(-m[1]) };
    return { ...base, body: CONTENIDO };
  },
};
const pedirR2 = (ruta, cabeceras = {}, metodo = "GET") => manejar(new Request("https://diputadodedistrito.es" + ruta, { method: metodo, headers: cabeceras }), { SITIO: r2 });

test("toda respuesta lleva las cabeceras de seguridad (200, 301, 404 y 405)", async () => {
  const respuestas = [await pedirR2("/datos/mapa.json"), await pedirR2("/mapa"), await pedirR2("/no/existe.html"), await pedirR2("/", {}, "POST")];
  assert.deepEqual(respuestas.map(r => r.status), [200, 301, 404, 405]);
  for (const r of respuestas) {
    assert.equal(r.headers.get("X-Content-Type-Options"), "nosniff");
    assert.equal(r.headers.get("Referrer-Policy"), "no-referrer");
    assert.equal(r.headers.get("X-Frame-Options"), "SAMEORIGIN");
    assert.equal(r.headers.get("Content-Security-Policy"), CSP_ESPERADA);
    assert.equal(r.headers.get("Permissions-Policy"), PERMISOS_ESPERADOS);
  }
});
test("la CSP de la cabecera no restringe scripts ni estilos (V1-V3 y documentos llevan scripts en línea): eso va en el <meta> de la V4", () => {
  assert.doesNotMatch(CABECERAS["Content-Security-Policy"], /script-src|style-src|default-src|unsafe-/);
  assert.match(CABECERAS["Content-Security-Policy"], /frame-ancestors 'self'/); // /v2/ incrusta /nacional/
});
test("reenvía Cache-Control, Content-Encoding y ETag de R2 y anuncia Accept-Ranges", async () => {
  const r = await pedirR2("/datos/mapa.json");
  assert.equal(r.status, 200);
  assert.equal(r.headers.get("Cache-Control"), "public, max-age=60");
  assert.equal(r.headers.get("Content-Encoding"), "gzip");
  assert.equal(r.headers.get("ETag"), '"abc123"');
  assert.equal(r.headers.get("Accept-Ranges"), "bytes");
  assert.equal(r.headers.get("Content-Type"), "application/json");
  assert.equal(await r.text(), CONTENIDO);
});
test("If-None-Match con el ETag vigente: 304 sin cuerpo y con ETag y Cache-Control", async () => {
  const r = await pedirR2("/datos/mapa.json", { "If-None-Match": '"abc123"' });
  assert.equal(r.status, 304);
  assert.equal(r.headers.get("ETag"), '"abc123"');
  assert.equal(r.headers.get("Cache-Control"), "public, max-age=60");
  assert.equal(await r.text(), "");
  assert.equal((await pedirR2("/datos/mapa.json", { "If-None-Match": '"otro"' })).status, 200);
});
test("Range: 206 con Content-Range y solo los bytes pedidos", async () => {
  let r = await pedirR2("/datos/mapa.json", { Range: "bytes=2-5" });
  assert.equal(r.status, 206);
  assert.equal(r.headers.get("Content-Range"), "bytes 2-5/10");
  assert.equal(await r.text(), "2345");
  r = await pedirR2("/datos/mapa.json", { Range: "bytes=-3" });
  assert.equal(r.status, 206);
  assert.equal(r.headers.get("Content-Range"), "bytes 7-9/10");
  assert.equal(await r.text(), "789");
  assert.equal(r.headers.get("Cache-Control"), "public, max-age=60");
});
test("el Worker pasa al bucket las cabeceras de la petición como range y onlyIf, y HEAD no devuelve cuerpo", async () => {
  let recibido;
  const espia = { get: async (k, o) => { recibido = o; return r2.get(k, o); } };
  const peticion = new Request("https://diputadodedistrito.es/datos/mapa.json", { headers: { Range: "bytes=0-1", "If-None-Match": '"x"' } });
  await manejar(peticion, { SITIO: espia });
  assert.equal(recibido.range, peticion.headers);
  assert.equal(recibido.onlyIf, peticion.headers);
  const h = await pedirR2("/datos/mapa.json", {}, "HEAD");
  assert.equal(h.status, 200);
  assert.equal(await h.text(), "");
  assert.equal(h.headers.get("ETag"), '"abc123"');
});
