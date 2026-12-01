/* PROYECTO: Diputado de Distrito
 * CLASE: «Busca tu distrito» del visor V4 (T-579, diseño T-482 / #1074)
 * VERSIÓN: 1.0.1 · FECHA: 2026-12-01 · ESTADO: candidato · ANTERIOR: legacy/visor/v4/mapa/buscar_v1.0.0_20261201.js
 * CAMBIOS: 1.0.1 (T-605): la cita del INE va en su propio bloque, separada del botón «Ver el distrito» (en la captura se pegaban).
 * QUÉ HACE: municipio → calle → número → distrito, con el índice del INE de los municipios repartidos entre varios distritos
 *   (`../datos/calles/`, que construye herramientas/construir_indice_calles.py). La dirección no sale del navegador: solo se piden
 *   ficheros estáticos por código de municipio. Se carga al enfocar el cuadro (explorar.js, detrás de BUSCA_TU_DISTRITO) y no cuenta
 *   en la carga inicial del mapa (T-537). Los casos sin respuesta única se dicen, no se adivinan.
 * FORMATO de <cod5>.json: {m, v:[[tipo, nombre, d | [[paridad(0 sin número,1 impar,2 par), desde, hasta, d]…], localidad?]…]}; d = distrito público 1..K. */
(function (root) {
  "use strict";
  var ATRIBUCION = "Elaboración propia con datos extraídos del sitio web del INE: www.ine.es (Callejero del Censo Electoral, 30-06-2023).";

  function normalizar(s) {
    return String(s == null ? "" : s).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim();
  }

  /* Vías del municipio `m` que contienen todas las palabras de `texto` (sin acentos ni mayúsculas); las que empiezan por ellas, primero. */
  function buscarVias(m, texto, max) {
    var toks = normalizar(texto).split(" ").filter(Boolean), r = [];
    if (!toks.length) return r;
    (m.v || []).forEach(function (v) {
      var h = normalizar(v[0] + " " + v[1]), n = normalizar(v[1]);
      if (toks.every(function (t) { return h.indexOf(t) >= 0; })) r.push({ via: v, pri: n.indexOf(toks[0]) === 0 ? 0 : 1 });
    });
    r.sort(function (a, b) { return a.pri - b.pri; });
    return r.slice(0, max || 12).map(function (x) { return x.via; });
  }

  function unicos(a) { return a.filter(function (d, i) { return a.indexOf(d) === i; }).sort(function (x, y) { return x - y; }); }

  /* Respuesta para una vía y un número (o null): {estado, distritos}. estado: unico | pide_numero | ambiguo | fuera. */
  function distritosDe(via, numero) {
    var d = via[2];
    if (typeof d === "number") return { estado: "unico", distritos: [d] };
    if (numero == null || numero === "") return { estado: "pide_numero", distritos: unicos(d.map(function (r) { return r[3]; })) };
    var n = parseInt(numero, 10), par = n % 2 ? 1 : 2;
    var hit = d.filter(function (r) { return r[0] === par && r[1] <= n && n <= r[2]; }).map(function (r) { return r[3]; });
    hit = unicos(hit);
    if (!hit.length) return { estado: "fuera", distritos: [] };
    return { estado: hit.length === 1 ? "unico" : "ambiguo", distritos: hit };
  }

  /* Rótulo de una vía; si la misma calle existe en varias localidades del municipio, lleva la suya. */
  function etiqueta(v) { return (v[0] ? v[0] + " " : "") + v[1] + (v[3] ? " (" + v[3] + ")" : ""); }

  function texto(r, lugar) {
    if (r.estado === "unico") return "Tu distrito es el " + r.distritos[0] + " de " + lugar + ".";
    if (r.estado === "pide_numero") return "Esta calle cruza varios distritos (" + r.distritos.join(", ") + "): indica el número.";
    if (r.estado === "ambiguo") return "El callejero no decide entre los distritos " + r.distritos.join(" y ") + " para ese número; no lo adivinamos.";
    return "Ese número no consta en los tramos de la calle del callejero del INE de 30-06-2023.";
  }

  /* Interfaz. cfg: {contenedor, doc, base, pedir(url)→Promise<json>, nombre(t)→texto, abrir(t, d)}. Devuelve el estado para pruebas. */
  function montar(cfg) {
    var doc = cfg.doc || document, S = { municipios: null, muni: null, via: null };
    function el(tag, props, hijos) {
      var e = doc.createElement(tag);
      Object.keys(props || {}).forEach(function (k) { e[k] = props[k]; });
      (hijos || []).forEach(function (h) { e.appendChild(h); });
      return e;
    }
    var sel = el("select", { id: "busca-municipio", ariaLabel: "Municipio" });
    var calle = el("input", { id: "busca-calle", type: "search", placeholder: "Calle", autocomplete: "off", disabled: true });
    var num = el("input", { id: "busca-numero", type: "number", min: "0", placeholder: "Número", disabled: true });
    var lista = el("ul", { id: "busca-vias" }), msg = el("p", { id: "busca-resultado", role: "status" });
    var ver = el("button", { id: "busca-ver", type: "button", textContent: "Ver el distrito", hidden: true });
    var ayuda = el("small", { style: "display:block;margin-top:.75rem", textContent: "La dirección no sale de tu navegador: solo se descarga el fichero de calles de tu municipio. " + ATRIBUCION + " Es el distrito del mapa publicado, no el de una circunscripción real." });
    [sel, calle, num, lista, msg, ver, ayuda].forEach(function (x) { cfg.contenedor.appendChild(x); });

    function resolver() {
      ver.hidden = true;
      if (!S.muni || !S.via) { msg.textContent = ""; return null; }
      var r = distritosDe(S.via, num.value), lugar = cfg.nombre(S.muni[2]);
      msg.textContent = texto(r, lugar);
      if (r.estado === "unico") { ver.hidden = false; ver.onclick = function () { cfg.abrir(S.muni[2], r.distritos[0]); }; }
      return r;
    }
    function pintarVias() {
      lista.replaceChildren();
      if (!S.datos) return;
      buscarVias(S.datos, calle.value).forEach(function (v) {
        var b = el("button", { type: "button", textContent: etiqueta(v) });
        b.onclick = function () { S.via = v; calle.value = etiqueta(v); lista.replaceChildren(); resolver(); };
        lista.appendChild(el("li", {}, [b]));
      });
    }
    sel.onchange = function () {
      S.muni = (S.municipios || []).filter(function (m) { return m[0] === sel.value; })[0] || null; S.via = null; S.datos = null;
      calle.disabled = num.disabled = !S.muni; calle.value = num.value = ""; lista.replaceChildren(); msg.textContent = "";
      if (!S.muni) return;
      cfg.pedir(cfg.base + S.muni[0] + ".json").then(function (d) { S.datos = d; }).catch(function () { msg.textContent = "No se pudo cargar el callejero de ese municipio."; });
    };
    calle.oninput = function () { S.via = null; pintarVias(); resolver(); };
    num.oninput = resolver;
    return cfg.pedir(cfg.base + "municipios.json").then(function (m) {
      S.municipios = m;
      sel.appendChild(el("option", { value: "", textContent: "Elige municipio" }));
      m.forEach(function (x) { sel.appendChild(el("option", { value: x[0], textContent: x[1] })); });
      return S;
    }).catch(function () { msg.textContent = "No se pudo cargar la lista de municipios."; return S; });
  }

  var API = { normalizar: normalizar, buscarVias: buscarVias, distritosDe: distritosDe, texto: texto, etiqueta: etiqueta, montar: montar, ATRIBUCION: ATRIBUCION };
  if (typeof module !== "undefined" && module.exports) module.exports = API; else root.DDDBusca = API;
})(typeof window !== "undefined" ? window : this);
