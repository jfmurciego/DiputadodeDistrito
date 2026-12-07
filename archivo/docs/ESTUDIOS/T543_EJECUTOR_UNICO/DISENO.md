# T-543 · Diseño del ejecutor único (solo diseño)

VERSIÓN: 1.0.0 · FECHA: 2026-12-05 · ESTADO: propuesta para aprobar (D-216); no cambia código, workflows ni datos, y no lanza nada · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS 1.0.0: fichero nuevo.
MOTIVO: D1, orden del Planificador (05-12, «T-543 solo diseño del ejecutor único»); criterio de T-543 (informe de la investigación del 28-11, B-2): documento con etapas, migración en sombra y fecha de retirada de la ruta vieja, sin tocar `.github/`.
Base: `origin/main` @ 3ff200cb. Cifras de líneas medidas ese día con `wc -l` sobre `.github/workflows/`.

## 1. Qué pasa hoy, por qué importa, qué se recibe y qué pasa si no se hace

- **Hoy.** Qué etapa va tras cuál está repartido en 11 workflows y 12.048 líneas (p20-distritos 2.821, p10-fuentes 1.638, p90-automatico 1.549, p40-publicacion 1.253, p70-archivo 1.221, p00-campana 915, p30 879, p00-cadena 801…). Puertas, selección de punto de control, registro y encadenado solo existen dentro de Actions. Fuera de Actions solo corren M01–M08 (`procedimiento.sh` 2.9.4, con `DDD_FROM_STAGE`/`DDD_TO_STAGE`) y la cadena local medida en T-577.
- **Por qué importa.** Cada cambio de flujo se prueba lanzando runs reales (coste y espera de runners) y un tercero no puede repetir una ejecución completa.
- **Qué se recibe.** Un fichero que declara las etapas y un ejecutor que lo recorre igual en un portátil y en la CI; Actions queda como lanzador fino (una matriz y un job por territorio).
- **Si no se hace.** Los workflows siguen creciendo (T-549 pide < 8.000 líneas y el informe < 3.000) y los arreglos de flujo se repiten en varios ficheros.
- **Criterio de aceptación del diseño (T-543).** Este documento tiene los tres apartados siguientes (etapas, migración en sombra, fecha de retirada); el revisor independiente lo da por conforme; `git diff --stat` de la PR no toca `.github/`.
- **Criterio de aceptación del ejecutor (después, no ahora).** En un contenedor limpio, un comando produce el M06 de un territorio con la misma composición que la CI; los workflows suman ≤ 3.000 líneas; un test recorre el grafo sin red en menos de 60 s. «Misma composición» es igualdad de la composición por sección/distrito, no del sha256 del ZIP (el ZIP lleva fecha).

## 2. Etapas

Una etapa es un nodo del grafo con entradas, salidas, código que la define y puerta de entrada. Se declaran en un fichero único (`orchestracion/etapas.yaml`, nombre propuesto) y el ejecutor las recorre en orden topológico; ninguna etapa nueva nace en YAML de Actions.

| Etapa (hoy) | Entradas | Salida | Código que la define | Puerta previa (hoy) |
|---|---|---|---|---|
| P11 fuentes territoriales (`p10-fuentes`: resolver, preparar, registrar) | catálogo de fuentes, espejos en R2 | paquete territorial con `package_sha256` | `herramientas/` de P10 | entradas de P10 |
| P12 fuentes electorales | catálogo y release de Interior | paquete electoral | idem | — |
| Puerta 01→02 | paquete P11 | OK / falla cerrada | `orchestracion/` | `puerta_01` de `p00-cadena` |
| P21 M01 base territorial | paquete P11 | base y población | `modulos/01_*` | `official_sources` (P21) |
| P22 M02 adyacencias · P23 M03 grafo | salida previa | adyacencias · grafo | `modulos/02_*`, `modulos/03_*` | — |
| P24 unidades internas, evidencia previa, M04 formación | grafo, contrato | semilla de distritos | `modulos/04_*` + `ddd_core/m04_*` | `pre_m04_evidence` |
| P25 M05 optimización | semilla | plan | `modulos/05_*`, Deslinde, motor 2 | — |
| P26 M06 consolidación, auditoría P27, registro | plan | producto territorial en R2 con identidad | `modulos/06_*`, `herramientas/producto_r2.py` | `puerta_02` |
| P30 competición y resultados electorales (M07, M08) | M06, paquete electoral | mapa y votos por distrito | `ddd_motor2.produccion`, `modulos/07_*`, `modulos/08_*` | `puerta_03`, `puerta_04` |
| P40 publicación | producto verificado | web y datos en R2 | `p40-publicacion` | `resolver` |

Qué NO entra en el primer ejecutor: P40 (publicación e irreversibles, D-52: se queda en su workflow con su entorno protegido), la fusión automática, el archivo (P70) y los workflows de revisión y de CI. El primer alcance es de P11 a P30 de un territorio.

**Cómo se declaran.** Por etapa: `id`, `entradas` (ids de etapa o fuentes), `produce`, `codigo` (ficheros cuya huella la identifica; reutiliza las reglas de `herramientas/reanudacion.py`: huella encadenada por etapa, contrato y parámetros), `puerta` (comando que sale con código ≠ 0 si no se cumple) y `modo_fallo` (siempre «cerrado», nunca respaldo silencioso). La reanudación por clave y huella de T-541a pasa a ser el modo normal del ejecutor: relanzar sin cambios ejecuta 0 etapas.

**Qué se reutiliza** (no se reescribe): `procedimiento.sh` (orden M01–M08 y `--from/--to`), `herramientas/reanudacion.py` (claves y huellas), `herramientas/producto_r2.py` (identidad de producto), `bateria_motor entradas` (M01–M03 en local, probado en T-577) y las puertas de `orchestracion/`.

**Qué hace Actions** tras la migración: elige territorios (matriz), da entorno, claves y cuota de ejecución a cada job y llama a un solo comando por territorio, `python -m orchestracion.ejecutor --territorio T --hasta P30` (nombre propuesto). No contiene lógica de etapas.

## 3. Migración en sombra

La ruta vieja (workflows actuales) sigue produciendo todo lo publicado hasta que la nueva demuestre lo mismo. Nada se retira mientras tanto.

1. **Lectura sin ejecución.** El fichero de etapas se escribe a partir de los workflows y un test comprueba que cada job de P20 y de la cadena de P00 tiene su etapa (y al revés) y que el grafo se recorre sin red en < 60 s. No cambia ningún workflow.
2. **Ejecutor local en sombra.** El ejecutor corre en local y en un job opcional que no escribe en `main`, R2 ni Pages (solo informe), sobre un territorio por familia: una provincia sin exacto (p. ej. nac42, K = 1), una con exacto y pulido (nac43), una autonómica con circunscripciones.
3. **Comparación.** Por territorio, el informe compara con la ruta vieja: composición por sección y distrito (igual), clave y desvíos (igual o mejor), identidad del producto en R2 (distinta permitida si lleva fecha; se compara el contenido), tiempo y minutos de CI. Cualquier diferencia de composición detiene la migración y se trata como defecto del ejecutor, no del motor.
4. **Conmutación por familia.** Con tres campañas seguidas sin diferencias, cada familia (primero P10, después P20, P30 al final) pasa a llamar al ejecutor; la lógica vieja del workflow queda detrás de un interruptor de vuelta atrás durante la fase 5.
5. **Vuelta atrás.** Mientras dure la fase de retirada, el interruptor devuelve la familia a la ruta vieja con una sola variable, sin fusionar nada.

Reglas: ninguna PR de la migración cambia a la vez el ejecutor y el motor; las huellas M05 no cambian por la migración (se comprueba antes y después con `herramientas/huella_checkpoint_m05.py`); cada paso es una PR con el criterio de arriba y sin lanzar ejecuciones productivas sin la frase del propietario (D-52).

## 4. Fecha de retirada de la ruta vieja

Propuesta, para aprobar por el propietario (no se fija sola):
- **No antes de** que la nueva versión de Deslinde esté en `main` y se hayan cerrado las 52 provincias (D-272), y **no antes del 31-01-2027**.
- **Condición de retirada:** tres campañas completas con la familia conmutada, sin diferencias de composición y sin uso del interruptor de vuelta atrás. La fecha concreta se anota en `docs/PLAN.md` por el planificador al abrir la fase 4.
- **Qué se retira:** los bloques de lógica de etapas en los workflows (unas 5.300 líneas dentro de `run:` según el informe del 28-11; hay que recontarlas al empezar), con su copia en `legacy/workflows/` y una fila en `legacy/INDICE_RETIRADOS.tsv`; los workflows quedan en ≤ 3.000 líneas.
- **Si no se cumple la condición**, la ruta vieja se conserva y el ejecutor queda como herramienta local de diagnóstico (que ya sería un resultado útil: un tercero repite un mapa).

## 5. Riesgos y qué no se decide aquí

- **Reabre D-143** (cadena de P00) y toca D-129, D-130 y D-145 (un workflow por familia). La orden del Planificador la da por reabierta para el diseño; implementar necesita su aprobación expresa y la del propietario sobre este documento.
- **Coste:** diseño 1 sesión; implementación unas 8 a 12 (el informe daba «L muy largo»), por etapas.
- **Choques con otras tareas:** T-549 (workflows < 8.000 líneas) depende de este diseño; T-540 (un job para M01–M06) es la primera etapa de este grafo y conviene hacerla como su primer paso; T-541b (enganche de la reanudación) se absorbe aquí. `legacy/workflows` está en el tope de 225 ficheros: cada versión nueva de un workflow exige retirar una copia con su fila en `legacy/INDICE_RETIRADOS.tsv`.
- **Entorno:** el ejecutor corre en la imagen `ddd-production` (T-697, T-704B); fuera de ella no se acepta como equivalente.
- **Preguntas al propietario (D-216):** (1) ¿aprobáis el alcance P11–P30 sin P40? (2) ¿la fecha propuesta de retirada (no antes del 31-01-2027 y tras tres campañas)? (3) ¿el interruptor de vuelta atrás durante la retirada?
