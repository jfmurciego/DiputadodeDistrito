## 2026-12-02 — T-646 — Aviso «Fuente no oficial: copia de archivo» en el visor (D-257)

**Causa.** La capa electoral autonómica de Castilla-La Mancha (aut08, 2023) sale de una copia Wayback declarada NO oficial por el propietario (24-11). El MANIFEST lo recoge (`fuentes.fuente.oficial=false`), pero P40 no lo publicaba y la web no lo decía.

**Cambio.**
- `herramientas/publicar_doble_vuelta.py` 1.4.0 → 1.5.0: cada entrada AUT del `INDEX.json` de `v4/mapa/datos/` lleva `oficial` (bool) copiado de `fuentes.fuente.oficial` del MANIFEST de la comunidad (`datos/resultados/doble_vuelta_autonomicas/<aut>/<AAAAMM>/`). Sin MANIFEST único o sin bool, la clave se omite. Hoy solo aut08 trae el campo.
- Visor `v4/mapa`: `explorar.js` 1.13.0, `explorar.css` 1.5.0, `index.html` 1.7.0. En ámbito Autonómico, `#fuente-aviso` muestra «Fuente no oficial: copia de archivo» solo si la entrada de la comunidad trae `oficial` explícitamente false. Sin el campo (o true) no hay aviso, para no marcar por error las comunidades oficiales. Sin texto por comunidad; escritorio y móvil.
- Copias en `legacy/` de los cuatro ficheros versionados.

**Pruebas.** `tests/test_t646_oficial_aut.py` (herramienta: false, true, sin MANIFEST, sin campo, no bool; MANIFEST real de aut08 = false) y `tests/test_visor_v4_fuente_no_oficial.py` + `.js` (Playwright, entra solo en el job `web` por el patrón `test_visor_v4*.py`): Castilla-La Mancha con aviso, Andalucía (true) y Castilla y León (sin campo) sin aviso, en 1366 y 390 px.

**Riesgos y efectos.** No toca el YAML de P40 ni motor, política ni huellas: no exige 00. El aviso aparece en el sitio cuando P40 publique con esta versión de la herramienta (publicar exige permiso del propietario). Hasta entonces el INDEX publicado no trae `oficial` y no hay aviso.
