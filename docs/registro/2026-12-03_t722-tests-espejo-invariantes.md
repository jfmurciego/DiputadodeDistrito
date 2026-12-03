## 2026-12-03 — T-722 — Tests del espejo del INE: solo invariantes del catálogo vivo

**Causa.** Tras el cierre del lote 3b (dafcd190, run 47201369492, suite (3)) `nac28_2025` y `nac29_2025` pasaron a la edición de seccionado 2025. `Ediciones.test_resumen_por_edicion` comparaba el recuento vivo con la cifra fija `{2023: 14, 2024: 3, 2025: 54}` (ahora `{2023: 12, 2024: 3, 2025: 56}`) y `test_la_tabla_publicada_es_la_generada` comparaba byte a byte `TABLA_TERRITORIO_EDICION.md` con el estado vivo. Cada cierre que cambie la edición de una provincia los volvía a romper (mismo patrón que T-672/T-693/T-696).

**Cambio.**
- `tests/test_t683_espejo_ogc.py` 1.1.3: `test_resumen_por_edicion` solo exige 71 territorios, suma de cuentas 71 y toda edición usada declarada en el índice; el recuento por edición se prueba sobre un catálogo sintético (todo en 2024). La comparación de la tabla se sustituye por `test_la_tabla_es_una_foto_y_su_generador_es_determinista` (la tabla declara ser foto; el generador, sobre catálogo sintético, da el resultado literal esperado). `test_ningun_territorio_tiene_hueco` (71, sin hueco) y el resto no cambian.
- `herramientas/espejo_ine_ogc.py` 1.3.1: `tabla_markdown(filas, fecha)` escribe «Foto del estado a <fecha>: ningún test la compara con el catálogo vivo»; `cobertura --escribir` pone la fecha de hoy. Tabla regenerada (`2023: 12, 2024: 3, 2025: 56`).
- Copias en `legacy/` de ambos ficheros; peso y catálogo vivo de tests al día.

**Reproducción (revisión del Coordinador).** `test_reproduce_dafcd190_…` parte de un catálogo sintético con el reparto anterior (14/3/54), pasa nac28 y nac29 a 2025 (12/3/56): la cifra fija antigua falla y los invariantes pasan, sin leer el estado vivo. `test_control_negativo_…`: un territorio que cambia de edición hace fallar la cuenta esperada. Peso de `test_t683_espejo_ogc` sin cambio apreciable (la duración la dominan los guiones del Mac).

**Barrido de tests/ (mismo patrón).**

| Fichero | Hallazgo | Acción |
|---|---|---|
| `test_t683_espejo_ogc.py::test_resumen_por_edicion` | cuentas fijas por edición contra `cobertura()` vivo | arreglado (invariantes + caso sintético) |
| `test_t683_espejo_ogc.py::test_la_tabla_publicada_es_la_generada` | tabla .md comparada con el estado vivo | arreglado (foto con fecha; generador probado en sintético) |
| `test_t683_espejo_ogc.py::test_ediciones_por_territorio_con_valores_independientes` | aut03-06 → 2023, aut09 → 2024, aut01 → 2025 en el catálogo vivo | sin tocar: son literales de ficha de procedencia, no cuentas; se rompería solo si el propietario cambia la edición de esos territorios (cambio deliberado) |
| `test_t683_espejo_ogc.py::test_los_guiones_admiten_exactamente_las_ediciones…` | `usadas == [2023, 2024, 2025]` vivo | sin tocar: falla si una edición deja de usarse o aparece otra, que exige tocar los guiones (invariante) |
| `test_bateria_motor.py`, `test_f10_*` | leen contratos vivos de aut10, andalucia, aragon, castilla_y_leon, comunidad_valenciana con años fijos | sin tocar: no son cuentas por edición; riesgo si un cierre cambia su `section_year`; aviso al Coordinador |
| resto (`section_year` en `test_dashboard_*`, `test_ejecucion_completa`, `test_binding_*`…) | datos sintéticos o fixtures | sin hallazgo |

**Pruebas.** Con origin/main (dafcd190) `Ediciones` falla (2 fallos, cifra `{2025: 56, 2023: 12, 2024: 3}`); con el cambio pasa (10 tests). Suites t683, t696, t706, t707 y t585 en local y guardián: ver PR. Sin skips nuevos.

**Riesgos.** Ninguno de motor ni de huellas. Toca `herramientas/espejo_ine_ogc.py` (solo el texto de la tabla y la fecha).
