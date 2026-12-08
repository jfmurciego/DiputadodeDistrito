/* PROYECTO: Diputado de Distrito
 * CLASE: herramienta de test_visor_v4_busca.py (T-579): pasa TODOS los tramos por la lógica de mapa/buscar.js
 * VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
 * Uso: node herramienta_busca_tramos.js DIR_INDICE FICHERO_TRAMOS (líneas: municipio \t código de vía \t par \t desde \t hasta \t distrito). */
"use strict";
const fs = require("node:fs"), path = require("node:path");
const B = require(path.resolve(__dirname, "../../web/visor/v4/mapa/buscar.js"));
const [dir, tramos] = process.argv.slice(2);
const cache = {};
const vias = m => cache[m] ??= new Map(JSON.parse(fs.readFileSync(path.join(dir, m + ".json"), "utf8")).v.map(v => [v[4], v]));
const r = { tramos: 0, comprobados: 0, vias_ausentes: 0, distrito_distinto: 0, tramos_con_dos_distritos: 0, ejemplos: [], solapes_ejemplos: [] };
for (const l of fs.readFileSync(tramos, "utf8").split("\n")) {
  if (!l) continue;
  const [m, cod, par, d, h, dist] = l.split("\t"); r.tramos++;
  const via = vias(m).get(cod);
  if (!via) { r.vias_ausentes++; continue; }
  const p = +par, esp = +dist, nums = [];
  if (p === 0) nums.push(null);
  else for (const n of [+d, +h]) { const x = (n % 2 ? 1 : 2) === p ? n : n + 1; if (x <= +h && x >= +d) nums.push(x); }
  let amb = false;
  for (const n of nums) {
    const q = B.distritosDe(via, n); r.comprobados++;
    if (!q.distritos.includes(esp)) { r.distrito_distinto++; if (r.ejemplos.length < 5) r.ejemplos.push(l); }
    else if (q.estado === "ambiguo") amb = true;
  }
  if (amb) { r.tramos_con_dos_distritos++; r.solapes_ejemplos.length < 3 && r.solapes_ejemplos.push(l); } // otro tramo de la misma vía y unidad reclama un número suyo
}
console.log(JSON.stringify(r));
