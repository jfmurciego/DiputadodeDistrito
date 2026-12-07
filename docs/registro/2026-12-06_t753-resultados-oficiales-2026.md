## 2026-12-06 — T-753 — Cargador de los resultados oficiales del 29-11-2026 (a la espera del BOE)

**Causa.** D-294: cargar los resultados oficiales definitivos del 29-11-2026 como los de 2023. A 06-12 el BOE con el resumen de resultados
no está publicado (sumarios 30-11 a 05-12 sin Resolución ni Acuerdo de la Junta Electoral Central), así que no hay votos que cargar ni
referencia BOE-A-2026-… ni sha256 del XML.

**Cambio.** `herramientas/resultados_oficiales_boe.py` 1.1.0 (copia en `legacy/herramientas/resultados_oficiales_boe_v1.0.0_20261114.py`):
convocatoria `2026-11` (salida `resultados_oficiales_congreso_2026.csv`) y cuadre de los escaños por circunscripción con la asignación del
RD 806/2026 (`escanos_oficiales_congreso_2026.csv`). Sin datos de votos ni conexión al visor; los mapas por sección no se calculan sin el ZIP por mesa
de Interior (D-183).

**Pruebas.** `tests/test_t753_resultados_2026.py`: 52 circunscripciones y 350 escaños de la asignación, detección de diferencias y, cuando
exista el CSV oficial, cuadre con la asignación y fuente con sha256 (se omite mientras no exista).

**Pendiente.** Añadir `2026-11` a `identificadores_boe_resultados_congreso.json` y cargar el CSV con `--escribir` cuando salga el BOE.
