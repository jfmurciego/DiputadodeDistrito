# Ejecutor único · diseño (T-543)

VERSIÓN: 1.0.0 · FECHA: 2026-12-11 · ESTADO: diseño autorizado por el propietario (D-307, solo el documento); no cambia código, workflows ni datos y no lanza nada · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS 1.0.0: fichero nuevo. Recoge el diseño del 05-12 (`archivo/docs/ESTUDIOS/T543_EJECUTOR_UNICO/DISENO.md`, propuesta 1.0.0) con la notación P (D-165), las respuestas de D-288, T-540 absorbida, las restricciones de `archivo/docs/tareas/T-543.md` y las cifras de `main` del 11-12.
MOTIVO: T-543 (D-217, bloque 5), autorizada por D-307 solo como documento. Prerrequisito de T-549 (recorte de workflows).
Cifras: `wc -l .github/workflows/*.yml` el 11-12 sobre `main` @ 277217fa.

## 1. Situación y alcance

- **Hoy.** El orden de las etapas vive en 11 workflows y 12.701 líneas (p20 2.837, p10 1.722, p90 1.627, p70 1.347, p40 1.260, p00-campana 1.149, p30 889, p00-cadena 806, p50 412, p80 390, puerta de validación 262). Puertas, punto de control, registro y encadenado solo existen dentro de Actions. Fuera solo corre `operacion/procedimiento.sh` (P21-P27, `DDD_FROM_STAGE`/`DDD_TO_STAGE`).
- **Qué se hace.** Un fichero declara las etapas y un ejecutor las recorre igual en un portátil y en la CI. Actions queda como lanzador fino: matriz por territorio, entorno, claves y un comando por job.
- **Alcance (D-288).** Rehace P11-P30 de un territorio, en sombra. Quedan fuera P40 y P50 (irreversibles, D-52, D-290), P70, P80, P90 y la CI.
- **T-540 queda absorbida** (un job para P21-P26 y líneas base de T-379): es la primera etapa del grafo, no una tarea aparte. La unión previa de jobs de P20 se descarta como trabajo doble.
- **Criterios de aceptación.** Del diseño (este documento): tres apartados (etapas, sombra, retirada), revisor independiente conforme, `git diff --stat` sin `.github/`. Del ejecutor (después): en un contenedor limpio un comando produce el producto de un territorio con la misma composición por sección y distrito que la CI (no el sha256 del ZIP, que lleva fecha); los workflows suman ≤ 3.000 líneas (T-549 pide < 8.000 como paso intermedio); un test recorre el grafo sin red en < 60 s.

## 2. Etapas

Una etapa es un nodo con entradas, salida, código que la define y puerta. Se declaran en un fichero único (`motor/orchestracion/etapas.yaml`, nombre propuesto) y se recorren en orden topológico. Ninguna etapa nueva nace en YAML de Actions.

| Etapa | Entradas | Salida | Código | Puerta y entorno hoy |
|---|---|---|---|---|
| P11 fuentes territoriales | catálogo, espejos R2 | paquete con `package_sha256` | `motor/herramientas/` de P10 | `p10-fuentes` (resolver, preparar, registrar) |
| P12 fuentes electorales | catálogo, release de Interior | paquete electoral | ídem | — |
| Puerta P11→P21 | paquete P11 | OK / falla cerrada | `motor/orchestracion/` | `puerta_01` de `p00-cadena` |
| P21 base territorial | paquete P11 | base y población | `motor/modulos/01_*` | `official_sources` |
| P22 adyacencias · P23 grafo | etapa previa | adyacencias · grafo | `motor/modulos/02_*`, `03_*` | — |
| P24 unidades internas | grafo, contrato | unidades | job `internal_units` | entorno propio |
| Evidencia previa P25 | unidades | evidencia | job `pre_m04_evidence` | entorno `registro`, empuja a `main` |
| P25 formación y optimización | evidencia, contrato | plan | `motor/modulos/04_*`, `05_*`, `ddd_core`, Deslinde, motor 2 | — |
| P26 consolidación · P27 auditoría · registro | plan | producto en R2 con identidad | `motor/modulos/06_*`, `motor/herramientas/producto_r2.py` | `puerta_02` |
| P30 competición y resultados | producto, paquete electoral | mapa y votos por distrito | `ddd_motor2.produccion`, `motor/modulos/07_*`, `08_*` | `puerta_03`, `puerta_04` |

**Cada etapa declara:** `id`, `entradas`, `produce`, `codigo` (ficheros cuya huella la identifica, con las reglas de `motor/herramientas/reanudacion.py`), `puerta` (comando con código ≠ 0 si no se cumple), `entorno` y `modo_fallo` (siempre cerrado, sin respaldo silencioso). La reanudación por clave y huella pasa a ser el modo normal: relanzar sin cambios ejecuta 0 etapas. T-541 (reanudar por clave y huella única) se absorbe aquí.

**Restricciones heredadas de T-540 (hallazgo sobre `p20-distritos.yml`):**
1. «Un job para P21-P26» literal no es posible: entre P23 y P25 están P24 y la evidencia previa (entorno `registro`, empuja a `main`) y un job solo admite un `environment`. Tramos contiguos: P21-P23 y P25-P26. P24 y la evidencia son etapas con su puerta y su entorno.
2. Un job de Actions tiene tope de 360 minutos; formación, optimización y consolidación llevan 240 cada una. Cada etapa de motor conserva su tiempo y su checkpoint propio en R2, y el ejecutor decide por territorio cuántas caben en un job.
3. Hoy P21-P26 comparten 28 pasos por ancla YAML (`&module_steps`) y cada job reconstruye la imagen (56-57 % del run, T-539). Consumidores a conservar o migrar: 25 `needs.mNN` en p20, 48 tests que citan esos jobs, `reanudacion.py`, `metricas_proceso.py` y el forense.
4. Los tiempos objetivo de T-540 (tramo ≤ 12 min, ≤ 30 min por territorio, 0 runs lanzados por el bot) solo se miden con una P00 real, que lanza el Operador.

**Se reutiliza, no se reescribe:** `operacion/procedimiento.sh`, `reanudacion.py`, `producto_r2.py`, `bateria_motor.py` (P21-P23 en local) y las puertas de `motor/orchestracion/`.

**Qué hace Actions después:** elige territorios (matriz), da entorno, claves y cuota y llama a `python -m orchestracion.ejecutor --territorio T --hasta P30` (nombre propuesto). Sin lógica de etapas. Los dos workflows internos reutilizables (paso de P00 y puerta de validación) se reestructuran en T-549 una vez conmutadas las familias.

## 3. Migración en sombra

La ruta vieja produce todo lo publicado hasta que la nueva demuestre lo mismo. Nada se retira antes.

1. **Lectura sin ejecución.** El fichero de etapas se escribe desde los workflows. Un test comprueba que cada job de P20 y de la cadena P00 tiene su etapa y al revés, y que el grafo se recorre sin red en < 60 s. No cambia ningún workflow.
2. **Ejecutor local en sombra.** Corre en local y en un job opcional que no escribe en `main`, R2 ni Pages (solo informe), sobre un territorio por familia: provincia sin exacto (K = 1), provincia con exacto y pulido, autonómica con circunscripciones.
3. **Comparación por territorio.** Composición por sección y distrito (igual), clave y desvíos (igual o mejor), contenido del producto en R2 (la identidad con fecha puede diferir), tiempo y minutos de CI. Una diferencia de composición detiene la migración y es defecto del ejecutor, no del motor.
4. **Conmutación por familia.** Con tres campañas seguidas sin diferencias, cada familia (P10, luego P20, P30 al final) pasa a llamar al ejecutor. La lógica vieja queda tras un interruptor de vuelta atrás.
5. **Vuelta atrás.** Mientras dure la retirada, una sola variable devuelve la familia a la ruta vieja, sin fusionar nada.

Reglas: ninguna PR cambia a la vez ejecutor y motor; la huella P25 (`huella_checkpoint_m05.py`) no cambia por la migración, se mide antes y después; los tiempos y las campañas de comparación son ejecuciones: las lanza el Operador con ficha D-52.

## 4. Fecha de retirada de la ruta vieja

Propuesta para aprobar por el propietario; no se fija sola:
- **No antes de** la nueva versión de Deslinde en `main`, cerradas las 52 provincias (D-272) y el 31-01-2027.
- **Condición:** tres campañas completas con la familia conmutada, sin diferencias de composición y sin usar el interruptor. El Planificador anota la fecha concreta en `PLAN.md` al abrir la retirada.
- **Qué se retira:** los bloques de lógica de etapas dentro de `run:` (unas 5.300 líneas según el informe del 28-11; recontar al empezar), con copia en `archivo/legacy/workflows/` y fila en `archivo/legacy/INDICE_RETIRADOS.tsv`. Hoy `archivo/legacy/workflows/` tiene 195 ficheros (tope 225): cada versión nueva retira una copia con su fila.
- **Si no se cumple**, la ruta vieja se conserva y el ejecutor queda como herramienta local de diagnóstico: un tercero repite un mapa.

## 5. Orden de trabajo y riesgos

1. Fichero de etapas y test de correspondencia (paso 1). 2. Ejecutor y sombra local (paso 2). 3. Comparación en una P00 real (paso 3). 4. Conmutación por familia y T-549 sobre cada familia ya conmutada. Estimación: 8 a 12 sesiones, por etapas.
- **Reabre D-143** (cadena de P00) y toca D-129, D-130 y D-145 (un workflow por familia). Este documento no autoriza implementar: cada paso necesita su tarea y, si toca `.github/`, la autorización del propietario.
- **Entorno:** el ejecutor corre en la imagen `ddd-production` (Python 3.11.13, D-284); fuera de ella no se acepta como equivalente.
- **Compartidos:** `motor/herramientas/`, `motor/modulos/`, `motor/ddd_core/` y los workflows se tocan avisando a la otra sesión.
- **Objeción del implementador (D-216):** ninguna.
