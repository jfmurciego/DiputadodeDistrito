/* PROYECTO: Diputado de Distrito
 * CLASE: prueba de «Busca tu distrito» (T-579): lógica de mapa/buscar.js y bandera apagada en explorar.js
 * VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
 * Esperados: literales (no recalculados con el código del visor). */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path");
const ROOT = path.resolve(__dirname, "../..");
const B = require(path.join(ROOT, "web/visor/v4/mapa/buscar.js"));

assert.equal(B.normalizar("  Álvarez  de CASTRO, nº 3 "), "alvarez de castro n 3");
const m = { m: "00000", v: [
  ["CL", "MAYOR", 7],
  ["AV", "DE LA CONSTITUCIÓN", [[1, 1, 19, 3], [1, 21, 99, 4], [2, 2, 40, 3], [2, 30, 60, 5]]],
  ["CL", "ÁLAMOS", [[0, 0, 0, 2]]],
] };
// búsqueda sin acentos ni mayúsculas, con el tipo opcional
assert.deepEqual(B.buscarVias(m, "constitucion").map(v => v[1]), ["DE LA CONSTITUCIÓN"]);
assert.deepEqual(B.buscarVias(m, "av constitucion").map(v => v[1]), ["DE LA CONSTITUCIÓN"]);
assert.deepEqual(B.buscarVias(m, "alamos").map(v => v[1]), ["ÁLAMOS"]);
assert.deepEqual(B.buscarVias(m, ""), []);
// vía de un solo distrito: sin pedir número
assert.deepEqual(B.distritosDe(m.v[0], null), { estado: "unico", distritos: [7] });
// vía que cruza distritos: pide número y lo resuelve por paridad y rango
const c = m.v[1];
assert.deepEqual(B.distritosDe(c, ""), { estado: "pide_numero", distritos: [3, 4, 5] });
assert.deepEqual(B.distritosDe(c, "19"), { estado: "unico", distritos: [3] });
assert.deepEqual(B.distritosDe(c, "21"), { estado: "unico", distritos: [4] });
assert.deepEqual(B.distritosDe(c, "2"), { estado: "unico", distritos: [3] });
// solape de pares 30-40 entre los distritos 3 y 5: se dice, no se adivina
assert.deepEqual(B.distritosDe(c, "34"), { estado: "ambiguo", distritos: [3, 5] });
assert.deepEqual(B.distritosDe(c, "50"), { estado: "unico", distritos: [5] });
// fuera de tramos
assert.deepEqual(B.distritosDe(c, "101"), { estado: "fuera", distritos: [] });
assert.deepEqual(B.distritosDe(c, "20"), { estado: "unico", distritos: [3] });
assert.equal(B.texto({ estado: "unico", distritos: [7] }, "Madrid"), "Tu distrito es el 7 de Madrid.");
assert.match(B.texto({ estado: "fuera", distritos: [] }, "Madrid"), /no consta/);
assert.match(B.ATRIBUCION, /Elaboración propia con datos extraídos del sitio web del INE: www\.ine\.es/);

// bandera: encendida (T-605); el HTML del mapa no enlaza buscar.js (no cuenta en la carga inicial)
const ex = fs.readFileSync(path.join(ROOT, "web/visor/v4/mapa/explorar.js"), "utf8");
assert.match(ex, /const BUSCA_TU_DISTRITO=true;/);
assert.doesNotMatch(fs.readFileSync(path.join(ROOT, "web/visor/v4/mapa/index.html"), "utf8"), /buscar\.js/);
// privacidad: el módulo solo pide ficheros por código de municipio
const js = fs.readFileSync(path.join(ROOT, "web/visor/v4/mapa/buscar.js"), "utf8");
assert.deepEqual([...js.matchAll(/cfg\.pedir\(([^)]*)\)/g)].map(x => x[1]).sort(), ['cfg.base + "municipios.json"', 'cfg.base + S.muni[0] + ".json"']);
assert.doesNotMatch(js, /history\.|location\.|sendBeacon|XMLHttpRequest|\bfetch\(/);
console.log("busca: ok");
