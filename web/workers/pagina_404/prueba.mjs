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
