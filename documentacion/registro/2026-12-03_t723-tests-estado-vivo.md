## 2026-12-03 — T-723 — Barrido de tests/: el estado vivo del repositorio solo para invariantes

**Causa.** Cada cierre de lote cambia el catálogo, los contratos y los índices vivos; los tests que los comparan con literales ponen `main` en rojo (T-672, T-693, T-696, T-722). T-722 avisó de `test_bateria_motor` y `test_f10_*`.

**Cambio (solo tests y documentación; sin tocar herramientas/, modulos/, ddd_core/, workflows ni contratos).**
- `tests/test_bateria_motor.py::test_declaracion_temporal_completa_anos_desde_contrato`: fijaba `aut10 → (2023, 2023)` leyendo el contrato vivo. Ahora raíz, declaración y contrato son sintéticos (años 2019, 2023 y 2025; declaración incompleta y completa); el control negativo es real: otro año de contrato da otros años y otra ruta. Sin cabecera VERSIÓN: no lleva copia en `legacy/`.
- `tests/catalogo_vivo_modulos.json` al día (`modulos_catalogo_vivo.py --nuevos`). Peso en `tiempos_ci.json` sin cambio apreciable.
- Sin skips nuevos.

**Tabla de tests afectados.**

| Test | Qué fijaba | Qué comprueba ahora | Cómo se reprodujo |
|---|---|---|---|
| `test_bateria_motor::test_declaracion_temporal_completa_anos_desde_contrato` | años 2023 de aut10 del contrato vivo | la declaración toma los años del contrato dado (sintético 2023 y 2025) | simulación de estrés (abajo): fallaba al pasar aut10 a 2025; pasa con la simulación y sin ella |
| `test_t683_espejo_ogc::Ediciones` (4 casos), `test_t683_espejo_windows` | ediciones usadas `[2023, 2024, 2025]`, valores por territorio | sin tocar: son literales de ficha y de guion (T-722); fallan solo si el propietario cambia una edición de las autonómicas, cambio deliberado que exige tocar los guiones del Mac | simulación de estrés |
| `test_t600_*::test_las_autonomicas_no_cambian`, `test_f10_derived_doors`, `test_murcia_m02_native_crs`, `test_physical_components_source_identity`, `test_generar_provincias_congreso_350` | autonómicas y gemelos 350 en 2023 (decisión del propietario, D-19/D-236) con recibos que lo acreditan | sin tocar: la simulación cambió años sin regenerar los recibos; no es un efecto de ningún cierre de provincia nacional | simulación de estrés |
| `test_t696_estado_final_catalogo::test_todo_modulo_esta_clasificado` | sha256 del trazado de cada test | catálogo vivo regenerado tras editar `test_bateria_motor` | `modulos_catalogo_vivo.py --nuevos` |

**Simulación (criterio de hecho).** Hallazgo previo: en `origin/main` (35f67174) las 52 provincias `nac*` ya están en 2025 (edición de seccionado, `source_*_year` de sus contratos `_2025` y `_2026`, `preparation_evidence` y `catalogo_procedencia`). Los cierres nac43/47/45/35/25 ya no cambian años, solo run, shas, totales del `source_baseline` y checkpoint; ningún test fija literales de esos (búsqueda de sus run_id y sha256 en `tests/*.py`: solo comentarios). Para cubrir el riesgo de años, se hizo una simulación de estrés en una copia local sin subir: todos los territorios aún en 2023/2024 (15 autonómicas, 3 gemelos 350) pasaron a 2025 en contrato, catálogo de preparación y de procedencia, y se ejecutaron en paralelo los módulos de tests que leen estado vivo (catálogo, territorios/, MANIFEST, ESTUDIOS, años, espejo; unos 320 de 682) comparando cada fallo con `origin/main` limpio (los fallos de entorno, p. ej. 15 de `test_bateria_motor` por herramientas ausentes, son idénticos en ambos). Únicos fallos nuevos: los de la tabla; el único que dependía de un contrato vivo de forma arreglable sin código era `test_bateria_motor`. No se ejecutó el resto de módulos (no citan ficheros vivos).

**Objeción (sin hacer).** `test_t683_espejo_ogc::Ediciones` y `test_t683_espejo_windows` siguen leyendo `cobertura()` vivo para sus invariantes de edición; blindarlos del todo exige tocar `herramientas/espejo_ine_ogc.py` (sha fijado, T-711).

**Riesgos.** Ninguno de motor ni de huellas.
