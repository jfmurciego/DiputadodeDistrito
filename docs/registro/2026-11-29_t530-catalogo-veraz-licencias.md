## 2026-11-29 — T-530 — Catálogo de procedencia veraz y licencia de cada fuente (E-7, E-8)

- Causa: `catalogo_procedencia.py` buscaba `ddd-state-<run>` en el índice de R2, nombre que ya no se sube: 284 avisos
  «sin copia en R2» falsos, con lo que un aviso verdadero no se habría visto. Las 651 fuentes de `orchestracion/fuentes_r2.json`
  no llevaban licencia.
- Cambio: `catalogo_procedencia.py` 1.5.1 busca la copia por (territorio, run, etapa) en la ruta vieja y en la nueva `interno/…`;
  el M06 cuenta la del M08 del mismo run (el estado M08 es acumulativo). Avisos del catálogo: 300 → 16 (0 `SIN_COPIA_R2`; los
  16 restantes son otros códigos, sin tocar). `herramientas/licencias_fuentes.py` 1.0.0 añade `licencia` a las 651 entradas con
  su fuente en el repositorio y la frase que la prueba: 22 acreditadas (Interior 1, seccionado INE 17, Xunta 4) y 629 «sin
  acreditar» (625 piezas del Observatorio y 4 tablas del INE: no consta licencia en el repositorio; no se rellena). `--comprobar`
  falla si el índice no está al día o una frase ya no consta. Fixture del catálogo regenerado (MANIFEST con el sha256 nuevo).
- Pruebas: `tests/test_t530_catalogo_licencias.py` (0 avisos falsos; quitar la copia de aut01 del índice hace avisar; 651 con
  licencia y totales literales); `test_catalogo_procedencia` 1.4.1; tests de índices R2 y de gobernanza en verde.
- Riesgos: `licencia` es un campo nuevo en `fuentes_r2.json`: un script que reescriba las entradas enteras (PS1 del espejo) debe
  conservarlo. No cambia huellas M05 ni exige 00. Fuera: `estado` («pendiente de subir») de las 625 piezas, que necesita el
  inventario fresco de R2 (lanzamiento); la licencia de las 629 la ha de pedir el propietario al proveedor.
