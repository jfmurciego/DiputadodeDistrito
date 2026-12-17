## 2026-12-12 — T-785 — Murcia y Castilla-La Mancha: publicadas «sin cuadre oficial» (decisión del propietario, opción A)

**Causa.** Con las reglas de hoy (D-17/D-274) el MANIFEST de comunidad de aut14 (2,2 % de los votos sin desglosar en la fuente del CREM) y de aut08 (sin total oficial independiente) no pasa. El propietario eligió publicarlas marcadas con su hueco, sin relajar D-17 ni tocar las reglas del motor.

**Cambio.**
- `adaptadores_arbol_autonomicas` 1.0.0: el MANIFEST de elección de aut14 y aut08 lleva `cuadre.sin_cuadre_oficial` {motivo}, con las cifras del propio MANIFEST (aut14: 14.715 de 673.996). Regenerados `datos/resultados/doble_vuelta_autonomicas/aut08|aut14/202305/MANIFEST.json`; los CSV no cambian.
- `publicar_doble_vuelta.py` 1.9.2 → 1.10.0: la entrada del INDEX lleva `excepcion` {tipo `sin_cuadre_oficial`, referencia = motivo}; sin motivo, `EXCEPCION_INVALIDA`.
- `explorar.js` 1.18.0 → 1.19.0: aviso «Sin cuadre oficial: <motivo>», solo o sumado al aviso de fuente (Castilla-La Mancha: «Fuente no oficial: copia de archivo · Sin cuadre oficial: …»).
- Tests: `test_t646_oficial_aut` 1.6.0, `test_visor_v4_fuente_no_oficial` (.py y .js) 1.3.0, con Chromium real en escritorio y móvil.

**Riesgos.** No publica nada: P40 sigue pidiendo el permiso del propietario. El aviso sale cuando se publique un INDEX nuevo. `publicar_doble_vuelta.py` y `explorar.js` se tocan fuera de su territorio habitual; el resto de comunidades no cambia.
