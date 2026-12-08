/* PROYECTO: Diputado de Distrito · CLASE: prueba del DOI de la versión en la web V4 (T-678, D-270)
 * VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
 * CAMBIOS: con el servicio caído, sin fichero, vacío, roto o solo con DOI de prueba, el valor de la versión no aparece y la página no falla. */
"use strict";
const assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path"), vm = require("node:vm");
const src = fs.readFileSync(path.join(__dirname, "../../web/visor/v4/doi.js"), "utf8");
function nodo(tag) { return { tag, children: [], attrs: {}, textContent: "", appendChild(c) { this.children.push(c); return c; }, setAttribute(k, v) { this.attrs[k] = v; },
  replaceChildren(...c) { this.children = c; }, addEventListener() {}, querySelector() { return null; }, querySelectorAll() { return []; },
  classList: { add() {}, toggle() {}, remove() {}, contains() { return false; } } }; }
async function correr(fetchFn) {
  const valor = Object.assign(nodo("p"), { hidden: true }), caja = Object.assign(nodo("div"), { querySelector: q => (q === "[data-doi-version-valor]" ? valor : null) });
  const document = { readyState: "complete", documentElement: nodo("html"), createElement: nodo, addEventListener() {},
    querySelector: q => (q === "[data-doi-version]" ? caja : null), querySelectorAll: () => [] };
  const ctx = { document, window: {}, AbortController, console, fetch: fetchFn };
  ctx.window = ctx; ctx.document.defaultView = ctx;
  vm.runInNewContext(src, ctx);
  for (let i = 0; i < 10; i++) await new Promise(r => setImmediate(r));
  return valor;
}
const json = d => async () => ({ ok: true, json: async () => d });
(async () => {
  // Plan B: el servicio externo está caído en todas sus formas; el valor de la versión no aparece y nada lanza.
  assert.equal((await correr(async () => { throw new Error("red caída"); })).hidden, true, "fetch rechazado");
  assert.equal((await correr(() => { throw new Error("fetch roto"); })).hidden, true, "fetch lanza síncrono");
  assert.equal((await correr(async () => ({ ok: false, status: 404 }))).hidden, true, "sin fichero (404)");
  assert.equal((await correr(async () => ({ ok: true, json: async () => { throw new Error("JSON roto"); } }))).hidden, true, "JSON roto");
  assert.equal((await correr(json({ versiones: [] }))).hidden, true, "DOI ausente: lista vacía");
  assert.equal((await correr(json(null))).hidden, true, "contenido nulo");
  assert.equal((await correr(json({ versiones: [{ version: "1.0.0", entorno: "prueba", doi: "10.5072/zenodo.111" }] }))).hidden, true, "los DOI de prueba no se muestran");
  assert.equal((await correr(json({ versiones: [{ version: "1.0.0", entorno: "Zenodo", doi: "javascript:alert(1)" }] }))).hidden, true, "DOI inválido");
  // Con datos reales: se muestra el de la versión más alta.
  const v = await correr(json({ versiones: [{ version: "1.2.0", entorno: "Zenodo", doi: "10.5281/zenodo.222" }, { version: "1.10.0", entorno: "Zenodo", doi: "10.5281/zenodo.333" },
    { version: "9.9.9", entorno: "prueba", doi: "10.5072/zenodo.999" }] }));
  assert.equal(v.hidden, false);
  assert.equal(v.children[0], "Esta versión (1.10.0): ");
  assert.equal(v.children[1].textContent, "10.5281/zenodo.333");
  assert.equal(v.children[1].href, "https://doi.org/10.5281/zenodo.333");
  console.log("OK DOI de la versión en la web V4, con y sin servicio");
})().catch(e => { console.error(e); process.exitCode = 1; });
