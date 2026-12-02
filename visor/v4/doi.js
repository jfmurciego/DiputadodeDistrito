/* DOI de la versión (T-678, D-243, D-270). Solo lo carga comprender.html (el mapa no: techo de peso, D-192).
   El DOI de la serie va escrito en la página (plan B): sin red, sin el JSON, vacío o roto, la persona sigue viendo cómo citar.
   doi_versiones.json solo añade el DOI de la última versión con depósito en Zenodo real; los de prueba (sandbox) no se muestran. */
(function () {
  'use strict';
  function iniciar() {
    const caja = document.querySelector('[data-doi-version]');
    const out = caja && caja.querySelector('[data-doi-version-valor]');
    if (!out || typeof fetch !== 'function') return;
    const ok = doi => typeof doi === 'string' && /^10\.5281\/zenodo\.\d+$/.test(doi);
    const orden = (a, b) => {
      const x = String(a.version).split('.').map(Number), y = String(b.version).split('.').map(Number);
      for (let i = 0; i < 3; i++) if (x[i] !== y[i]) return x[i] - y[i];
      return 0;
    };
    let p;
    try { p = Promise.resolve(fetch('doi_versiones.json', {cache: 'no-cache'})); } catch (e) { return; }
    p.then(r => (r && r.ok ? r.json() : null)).then(d => {
      const filas = d && Array.isArray(d.versiones)
        ? d.versiones.filter(x => x && x.entorno === 'Zenodo' && ok(x.doi) && /^\d+\.\d+\.\d+$/.test(String(x.version))) : [];
      if (!filas.length) return;
      const v = filas.sort(orden)[filas.length - 1];
      const a = document.createElement('a');
      a.textContent = v.doi;
      a.href = 'https://doi.org/' + v.doi;
      a.rel = 'noopener noreferrer';
      out.replaceChildren('Esta versión (' + v.version + '): ', a);
      out.hidden = false;
    }).catch(() => {});
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar, {once: true});
  else iniciar();
})();
