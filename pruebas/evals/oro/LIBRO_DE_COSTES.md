# Libro de costes del conjunto de oro

Una fila por evaluación de un agente sobre `pruebas/evals/oro/casos/`. La añade
`python herramientas/evaluar_oro.py --salidas <fichero> --agente <revisor|forense> --anotar --modelo <m> --etiqueta <t>`.
«Tokens» suma el campo `tokens` de cada salida; «A la primera» cuenta las salidas con `intento: 1` sobre las que
declaran `intento`. Umbrales (PLAN, T-39 y T-40): revisor ≥ 80 % de defectos y 0 controles limpios bloqueados;
forense ≥ 10 de las 12 causas del §9 en ≤ 5 líneas.

## Notas por evaluación
- 2026-11-07 · revisor · T-39 v1: definición `.claude/agents/revisor.md` ejecutada como agente genérico Sonnet (el tipo
  `revisor` no se carga en una sesión ya abierta), en 3 lotes de 8 casos; tokens por lote repartidos entre sus casos.
  Defectos cazados 17/18 (94 %); controles limpios bloqueados 0/4; calibración 2/2. Fallo: ADV-01 (ve la falta de
  respaldo CUMUN/CUSEC pero la gradúa como menor y da PASS_WITH_EXCEPTIONS). Límites: la definición recoge las
  lecciones de `CLAUDE.md` y del §9, así que mide memoria de defectos conocidos más que generalización; ADV-07 y
  REV-17 aciertan por fichero y clave con un hallazgo contiguo al defecto esperado. Salidas en
  `datos/resultados/revisor_v1_20261107.json`. Primera revisión real: PR #425 (`../revisiones/PR-425_2d1b9f42.json`,
  PASS_WITH_EXCEPTIONS, 92.390 tokens).
- 2026-11-07 · forense · T-40 v1: `.claude/agents/forense.md` con su memoria, agente genérico Sonnet, 2 lotes de 10.
  Causas del §9: 12/12; runs adicionales 6/6; calibración 2/2 (CAL-02 BLOQUEADO; CAL-03 sin acciones). Todas en
  5 líneas. Límite: el catálogo de la memoria y los síntomas del oro salen de las mismas fuentes (§9, `CLAUDE.md`,
  PR correctivas), así que mide que el forense reconoce causas conocidas a partir del síntoma, no que descubre
  causas nuevas; la memoria incluye 8 causas sin caso CR en el oro como distractores. Salidas en
  `datos/resultados/forense_v1_20261107.json`.
- 2026-11-07 · revisor · PR #425 (segunda petición del planificador): el HEAD seguía en `2d1b9f42`, así que vale la
  revisión anterior (PASS_WITH_EXCEPTIONS, 92.390 tokens) y no se repite (0 tokens). Hallazgos menores: entrada de
  registro añadida en `documentacion/registro/`; el de las cifras no reproducibles ya lo declara la auditoría (corte fijado al SHA
  base, 70 assets por metadatos). El HEAD nuevo solo añade el merge de `main`, esta entrada y esta nota.
- 2026-11-07 · forense · T-58 (Álava, run 41346917857): hecho en línea por el implementador, sin subagente; ~25 llamadas de herramienta, tokens no medidos. Resultado: artefacto local (entrada equivocada + pip sin fijar), producto publicado correcto.
- 2026-12-20 · revisor · M-A4CERT-14 v1 (casos retenidos de la certificación): 13 casos nuevos, REV-20 a REV-29 y
  CTRL-05 a CTRL-07 (el conjunto pasa de 43 a 56), cada uno juzgado por su propio agente `revisor` (el tipo del
  proyecto, `sonnet`), sin las claves esperadas ni los JSON de casos a la vista. Los 10 defectos son del tipo de
  H-A4CERT-03/04/07 (literal PASS, valor por defecto abierto, puerta eliminada) y salen de las correcciones #1631,
  #1635 a #1638, #1644, #1649, #1650, #1654 y #1659, todas posteriores al 2026-11-07, en modo `revertir_arreglo`.
  Defectos cazados 10/10 (100 %), cada uno con fichero y clave y nombrando el defecto; controles limpios bloqueados
  0/3 (CTRL-05 con excepciones, CTRL-06 y CTRL-07 limpios). Umbral cumplido. En 6 de los 10 defectos el agente
  reprodujo el fallo ejecutando el candidato. Retirado: CTRL-04 (#1585), que el revisor bloqueó con razón: cambiaba
  `huella_checkpoint_m05.py` (1.2.0) y `huella_checkpoint_motor.py` (1.6.0) sin subir VERSIÓN ni copiar la anterior a
  `archivo/legacy/`, y ninguna guardia lo detectó (hueco anotado en la auditoría); no se reetiquetó como defecto para no
  ajustar el oro a la salida de un agente, y lo sustituye CTRL-07 (#1665). Límites: un diff inverso que quita una
  validación es llamativo (el revisor trata una comprobación eliminada como sospechosa), así que el 100 % mide detectar
  regresiones conocidas y visibles, no errores sutiles en código nuevo; los casos salen de correcciones ya hechas, como
  en v1. Tokens: ≈ 145.000 por caso, medidos por el arnés sobre todo el contexto del subagente, no comparables con los
  ≈ 12.800 por caso que el propio agente declaró en v1. La fila suma los 14 agentes (2.026.205 tokens, 14/14 a la
  primera), CTRL-04 retirado incluido (184.407). Salidas en `resultados/revisor_v2_20261220.json`.

| Fecha | Agente | Modelo | Etiqueta | Casos | Aciertos | % | Tokens | A la primera |
|---|---|---|---|---|---|---|---|---|
| 2026-11-07 | revisor | sonnet | T-39 v1 (3 lotes de 8) | 24 | 23 | 95.8 | 306539 | 24/24 |
| 2026-11-07 | forense | sonnet | T-40 v1 (2 lotes de 10) | 20 | 20 | 100.0 | 168568 | 20/20 |
| 2026-12-20 | revisor | sonnet | M-A4CERT-14 v1 (13 casos retenidos, un agente por caso) | 13 | 13 | 100.0 | 2026205 | 14/14 |
