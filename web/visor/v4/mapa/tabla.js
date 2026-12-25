/* PROYECTO: Diputado de Distrito
 * CLASE: tabla alternativa al mapa del visor V4 (M-A6-16, auditoría 18-12-2026)
 * VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
 * CAMBIOS: 1.0.0: la tabla de provincias (antes en explorar.js) y la nueva de distritos de la provincia abierta o de la comunidad elegida (ganador, población, desviación). Se pide al abrir «Ver tabla
 *   alternativa al mapa» (como buscar.js): no entra en la carga inicial ni en el techo de peso. Cada fila es un <button> nativo (Tab y Enter) que abre el distrito como un clic en el mapa; la tabla no se
 *   recrea al seleccionar (conserva el foco) y, si se rehace, el foco vuelve a su botón. Textos nuevos (cabeceras y aviso del ámbito autonómico): a revisar por el propietario.
 * QUÉ HACE: `DDDTabla.pintar(caja, A)`; A (lo da explorar.js): S (estado), esc, fmt, pct, color, provincias(), distritos(), nombre(), ganador(propiedades), ok (resultados 2023 por provincia),
 *   openProvince(cod, mover), abrir(n). Las funciones puras `fmtDesv` y `filas` se prueban con node (pruebas/tests/test_visor_v4_tabla_distritos.js). Sin red ni datos propios. */
"use strict";
(function () {
  const COLS = ["Distrito", "Ganador", "Población", "Desviación"];
  let ultimo = "";
  function fmtDesv(x) {  // fracción → «+6,3 %» / «−6,3 %»; sin dato, «—»
    if (x === null || x === undefined || x === "" || !Number.isFinite(Number(x))) return "—";
    const r = Math.round(Number(x) * 1000) / 10;
    return (r > 0 ? "+" : r < 0 ? "\u2212" : "") + Math.abs(r).toLocaleString("es-ES", { maximumFractionDigits: 1 }) + " %";
  }
  // Filas por número de distrito, con el ganador que da `ganadorDe(propiedades)`.
  function filas(feats, ganadorDe, fmt) {
    return feats.map(f => f.properties).sort((a, b) => Number(a.distrito) - Number(b.distrito)).map(p => ({ distrito: p.distrito, ganador: ganadorDe(p),
      poblacion: p.population === null || p.population === undefined ? "—" : fmt(p.population), desviacion: fmtDesv(p.deviation ?? p.relative_deviation) }));
  }
  function distritos(titulo, fs, esc) {
    return "<table><caption>" + esc(titulo) + "</caption><thead><tr>" + COLS.map(c => "<th scope='col'>" + c + "</th>").join("") + "</tr></thead><tbody>" +
      fs.map(f => "<tr><th scope='row'><button type='button' data-distrito='" + esc(f.distrito) + "'>Distrito " + esc(f.distrito) + "</button></th><td>" + esc(f.ganador) +
        "</td><td>" + esc(f.poblacion) + "</td><td>" + esc(f.desviacion) + "</td></tr>").join("") + "</tbody></table>";
  }
  function provincias(A) {
    const { esc, fmt, pct, color, ok } = A;
    const head = ok ? "<tr><th scope='col'>Provincia</th><th scope='col'>Partido más votado</th><th scope='col'>% del ganador</th><th scope='col'>Escaños</th></tr>" :
      "<tr><th scope='col'>Provincia</th><th scope='col'>Escaños</th><th scope='col'>Distritos DDD</th></tr>";
    const body = A.provincias().map(f => { const p = f.properties;
      const btn = "<button type='button' data-prov='" + esc(p.cod) + "'>" + esc(p.nombre) + "</button>";
      return ok ? "<tr><th scope='row'>" + btn + "</th><td><i style='background:" + color(p.ganador) + "'></i>" + esc(p.ganador || "—") + "</td><td>" + esc(pct(p.pct)) + "</td><td>" + esc(fmt(p.escanos)) + "</td></tr>" :
        "<tr><th scope='row'>" + btn + "</th><td>" + esc(fmt(p.escanos)) + "</td><td>" + esc(fmt(p.k407)) + "</td></tr>"; }).join("");
    return "<table><caption>" + (ok ? "Resultados generales 2023 por provincia" : "Provincias (sin capa electoral certificada para esta vista)") + "</caption><thead>" + head + "</thead><tbody>" + body + "</tbody></table>";
  }
  function marcar(box, S) {  // el distrito abierto se marca sin recrear la tabla (conserva el foco)
    const sel = S.unit && S.unit.kind === "distrito" ? String(S.unit.properties.distrito) : "";
    if (box.querySelectorAll) box.querySelectorAll("button[data-distrito]").forEach(b => { if (sel && b.dataset.distrito === sel) b.setAttribute("aria-current", "true"); else if (b.removeAttribute) b.removeAttribute("aria-current"); });
  }
  function pintar(box, A) {
    const S = A.S, ds = A.distritos();
    let html = "";
    if (ds.length) html += distritos("Distritos de " + A.nombre() + " (" + ds.length + ")", filas(ds, A.ganador, A.fmt), A.esc);
    if (S.scope === "nacional" && A.provincias().length) html += provincias(A);
    else if (!ds.length) html = "<p class='small-note'>La tabla de provincias está disponible en el ámbito nacional; en el autonómico, elige una comunidad para ver sus distritos.</p>";
    if (html === ultimo && box.innerHTML) { marcar(box, S); return; }  // no recrear la tabla al seleccionar: conserva el foco
    ultimo = html;
    const act = typeof document !== "undefined" ? document.activeElement : null,
      foco = act && act.dataset && box.contains && box.contains(act) ? (act.dataset.prov ? "[data-prov='" + act.dataset.prov + "']" : act.dataset.distrito ? "[data-distrito='" + act.dataset.distrito + "']" : "") : "";
    box.innerHTML = html;
    if (box.querySelectorAll) {
      box.querySelectorAll("button[data-prov]").forEach(b => { b.onclick = () => A.openProvince(b.dataset.prov, true); });
      box.querySelectorAll("button[data-distrito]").forEach(b => { b.onclick = () => A.abrir(b.dataset.distrito); });
    }
    marcar(box, S);
    if (foco && box.querySelector) { const n = box.querySelector(foco); if (n) n.focus(); }  // la tabla se rehízo (p. ej. al cargar los distritos de la provincia pulsada): el foco vuelve a su botón
  }
  window.DDDTabla = { pintar, fmtDesv, filas };
})();
