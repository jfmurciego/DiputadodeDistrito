/* PROYECTO: Diputado de Distrito
 * CLASE: visor V4 · lista pública de los distritos exentos del suelo de población (M-A6-02, auditoría 20-12-2026)
 * VERSIÓN: 1.0.0 · FECHA: 2026-12-20 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
 * CAMBIOS: 1.0.0: fichero nuevo. Se pide una sola vez al abrir el mapa (como tabla.js y buscar.js): no entra en la carga inicial ni en el techo de peso. Textos nuevos (la frase, el
 *   encabezado y la fila «Suelo de población»): a revisar por el propietario; salen de una plantilla, sin ninguna cifra ni nombre escritos a mano.
 * MOTIVO: H-A6-05 de la auditoría del 17-12-2026: 9 distritos de 7 provincias quedan por debajo del suelo de población por decisión registrada en el contrato de su territorio (Murcia, distrito 7:
 *   −69,3 % respecto a la media) y ni el visor ni los textos públicos lo decían. INDEX.json ya lleva el bloque `excepciones` (M-A4CERT-13); aquí se lee.
 * QUÉ HACE: `DDDExcepciones.lista(indice, territorio, distrito)` → los distritos exentos (todos, los de un territorio o uno solo); `frase(ent)` → la frase completa; `corta(indice, territorio,
 *   distrito)` → el texto de la fila del distrito; `html(indice, territorio, distrito, esc)` → el bloque del panel «De dónde sale este mapa»; `resumen(indice)` → [exentos, distritos, mapas].
 *   Funciones puras y sin red: se prueban con node (pruebas/tests/test_visor_v4_excepciones.js). La plantilla de `frase` y el cálculo de `desviacion` son los de
 *   motor/herramientas/excepciones_publicas.py (`frase_distrito`, `_desviacion`); test_excepciones_texto_publico compara las dos implementaciones con los datos reales. */
"use strict";
(function (raiz) {
  const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
  const MENOS = "\u2212";
  const miles = n => String(Math.trunc(Number(n))).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  function fecha(iso) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso));
    return m ? Number(m[3]) + " de " + MESES[Number(m[2]) - 1] + " de " + m[1] : String(iso);
  }
  // `ratio_media` de INDEX.json (4 decimales) → «−69,3 %»: un decimal, redondeo por exceso en el 5, aritmética entera (igual que en Python); sin ratio, cadena vacía.
  function desviacion(ratio) {
    if (ratio === null || ratio === undefined || !Number.isFinite(Number(ratio))) return "";
    const dif = Math.round(Number(ratio) * 10000) - 10000, decimas = Math.floor((Math.abs(dif) + 5) / 10);
    return (dif < 0 && decimas ? MENOS : dif > 0 && decimas ? "+" : "") + Math.floor(decimas / 10) + "," + (decimas % 10) + " %";
  }
  const quien = por => por === "propietario" ? "el propietario del proyecto" : String(por);
  const menor = (a, b) => a < b ? -1 : a > b ? 1 : 0;

  // Un elemento por (territorio, distrito), ordenado así; con dos exenciones sobre el mismo distrito van las dos, por fecha de decisión.
  function todos(indice) {
    const mapa = new Map();
    for (const [t, e] of Object.entries((indice && indice.territorios) || {})) {
      const blq = e.excepciones || {};
      for (const ex of blq.exenciones || []) for (const d of ex.distritos || []) {
        const clave = t + "\u0000" + Number(d.distrito);
        if (!mapa.has(clave)) mapa.set(clave, { territorio: t, circunscripcion: blq.circunscripcion || t, distrito: Number(d.distrito),
          poblacion: d.poblacion, ratio_media: d.ratio_media === undefined ? null : d.ratio_media, exenciones: [] });
        mapa.get(clave).exenciones.push(ex);
      }
    }
    const salida = [...mapa.values()].sort((a, b) => menor(a.territorio, b.territorio) || a.distrito - b.distrito);
    for (const ent of salida) ent.exenciones.sort((a, b) => menor(a.decidida_el, b.decidida_el) || menor(a.tipo, b.tipo) || menor(a.codigo, b.codigo));
    return salida;
  }
  function lista(indice, territorio, distrito) {
    return todos(indice).filter(e => (!territorio || e.territorio === territorio) && (distrito === null || distrito === undefined || e.distrito === Number(distrito)));
  }
  function resumen(indice) {
    const ts = Object.values((indice && indice.territorios) || {});
    return [todos(indice).length, ts.reduce((s, e) => s + (Number(e.n_distritos) || (e.distritos || []).length), 0), ts.length];
  }
  function frase(ent) {
    const exs = ent.exenciones, lugar = exs[0].tipo === "municipio" && exs[0].nombre ? " (" + exs[0].nombre + ")" : "";
    const cifras = [miles(ent.poblacion) + " habitantes"], desv = desviacion(ent.ratio_media);
    if (desv) cifras.push(desv + " respecto a la media de sus distritos");
    const decisiones = exs.map(ex => quien(ex.decidida_por) + " el " + fecha(ex.decidida_el)).join(" y por ");
    return ent.circunscripcion + ", distrito " + ent.distrito + lugar + ": " + cifras.join(", ") + ". " +
      (exs.length === 1 ? "Excepción decidida" : "Excepciones decididas") + " por " + decisiones + ".";
  }
  // Fila «Suelo de población» de un distrito (ventana del mapa y panel de cifras): «Exento: −69,3 % respecto a la media. Excepción decidida por el propietario del proyecto el 2 de noviembre de 2026.»
  function corta(indice, territorio, distrito) {
    const e = territorio ? lista(indice, territorio, distrito)[0] : null;
    if (!e) return "";
    const desv = desviacion(e.ratio_media);
    return "Exento" + (desv ? ": " + desv + " respecto a la media" : "") + ". " + (e.exenciones.length === 1 ? "Excepción decidida" : "Excepciones decididas") + " por " +
      e.exenciones.map(ex => quien(ex.decidida_por) + " el " + fecha(ex.decidida_el)).join(" y por ") + ".";
  }
  // Bloque del panel «De dónde sale este mapa». `territorio` vacío = España entera; `distrito` = un solo distrito. Sin el bloque `excepciones` en ningún territorio (un INDEX
  // anterior a M-A4CERT-13) no dice nada: no puede afirmar que no haya excepciones.
  function html(indice, territorio, distrito, esc) {
    const ts = Object.values((indice && indice.territorios) || {});
    if (!ts.some(e => e.excepciones)) return "";
    const ents = lista(indice, territorio, distrito);
    if (!ents.length) return distrito === null || distrito === undefined ? "<p class='small-note exc-nota' data-excepcion='suelo'>Ningún distrito de esta selección está exento del suelo de población.</p>" : "";
    const [n, total, mapas] = resumen(indice);
    const titulo = territorio ? "Excepción al suelo de población" : "Distritos exentos del suelo de población: " + n + " de " + total + " en " + mapas + " mapas";
    return "<div class='exc-lista' data-excepcion='suelo' role='note'><h3>" + esc(titulo) + "</h3><p class='small-note'>El suelo de población es el mínimo de habitantes por distrito. " +
      "Estos distritos están exentos por una decisión registrada en el contrato de su territorio:</p><ul>" + ents.map(e => "<li>" + esc(frase(e)) + "</li>").join("") + "</ul></div>";
  }
  const api = { MESES, miles, fecha, desviacion, lista, resumen, frase, corta, html };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else raiz.DDDExcepciones = api;
})(typeof window !== "undefined" ? window : globalThis);
