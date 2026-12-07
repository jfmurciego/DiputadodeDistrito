# T-585 · Diseño de la limpieza de los workflows

VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ESTADO: aprobado por el propietario (D-235, 30-11) · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS 1.0.0: fichero nuevo; incluye el requisito D-234 del propietario (un solo «P00 Campaña» visible, §E) y su
aprobación D-235: seis botones (sin botón propio para distritos ni resultados) y el mapa de 350 fuera de P00 (§D).
MOTIVO: T-585 (D-129, D-130, D-155, D-159, D-234, D-235): dejar los workflows en uno por familia, sin nombres repetidos ni
parámetros técnicos, en una secuencia de PR que no toque el camino de la regeneración.

Solo documento: no cambia workflows, código ni datos, y no lanza ni borra nada. Base: `main` f049fded (30-11).
Cifras de la API REST del 30-11 (`actions/workflows`, `…/runs?created=>2026-10-31`; la API corta los recuentos
filtrados en 2.500).

**Corrección de partida:** en `main` hay 17 ficheros con **12.573** líneas (no 12.173) y `legacy/workflows/` tiene
**526** ficheros (434 en la raíz y 92 en 13 subcarpetas).

## A. Una fila por workflow

| Workflow (nombre en Actions · fichero) | Qué hace | Quién lo usa hoy | Ejecuciones en 30 días | Veredicto y motivo |
|---|---|---|---|---|
| «P00 Campaña» · `ejecucion-completa-proyecto` (1.739 l.) | La 00 de un territorio: fuentes, distritos, resultados, archivo y, si se pide, publicación | Botón del Operador; encadenado por el Gestor y por su propia cadena | 794 (524 lanzadas, 270 de prueba en PR) | **SE FUNDE EN «P00 Campaña» (`p00-campana`)** tras la regeneración: es la vía antigua (§B1) |
| «P00 Campaña» · `p00-campana` (477) | Campaña de varios territorios en una sola ejecución, con comprobación previa, cierre e informe | Botón del Operador | 21 (2 lanzadas, 19 de prueba en PR) | **SE QUEDA**: es la campaña de un solo botón (D-130) |
| «_P00 Campaña — cadena de un territorio» · `p00-cadena` (428) | Lo que la campaña nueva hace en cada territorio | Encadenado (por `p00-campana`) | 0 propias (cuentan dentro de la campaña) | **SE QUEDA** sin botón y renombrado «_Paso interno · cadena de un territorio» (D-234, §E1) |
| «P00 Campaña — Gestor» · `gestor-campanas` (560) | Planifica y lanza la 00 por listas de territorios; históricos y mapa de 350 | Botón; prueba en cada PR | 213 (14 botón, 196 PR, 3 push) | **SE FUNDE EN «P00 Campaña»**: lista de territorios y elección ya son opciones de la nueva |
| «P00 Campaña — Legislatura» · `preparacion-legislatura-vigente` (440) | Prepara las fuentes electorales vigentes de un territorio | Encadenado (la 00 con cadena electoral) | 225 | **SE FUNDE EN «P10 Fuentes»** (electorales), que la cadena nueva ya llama |
| «_P00 Campaña — Elección» · `activacion-por-eleccion` (119) | Lanza preparación, fuentes o la 00 para todos los territorios de una elección | Botón (pese al «_») | 2 | **SE RETIRA**: lo cubre «P00 Campaña» con su opción de elección; casi sin uso |
| «P10 Fuentes» · `p10-fuentes` (1.482) | Prepara fuentes territoriales o electorales, espejo oficial e imágenes | Botón; encadenado por la 00 y la cadena | 9 | **SE QUEDA** |
| «P20 Distritos» · `p20-distritos` (2.351) | Genera los distritos de un territorio | Encadenado; botón para uno suelto | 0 propias | **SE QUEDA sin botón** (D-235): «_Paso interno · distritos de un territorio»; todo pasa por P00 |
| «P30 Resultados electorales» · `p30-resultados-electorales` (752) | Calcula los resultados por distrito | Encadenado; botón | 1 | **SE QUEDA sin botón** (D-235): «_Paso interno · resultados electorales»; todo pasa por P00 |
| «P40 Publicación» · `p40-publicacion` (990) | Publica el sitio o territorios en el visor | Botón; encadenado | 22 | **SE QUEDA** |
| «Interno · P40 Puerta de validación» · `_reutilizable-puerta-validacion` (197) | Comprueba el producto antes de pasar a la fase siguiente | Encadenado (00, cadena, archivo) | 0 propias | **SE QUEDA** sin botón, renombrado «_Paso interno · puerta de validación» (D-159: nada «Interno»; D-234) |
| «P50 Publicación académica» · `p50-publicacion-academica` (290) | Deposita una versión de los mapas en Zenodo | Botón | 4 | **SE QUEDA** |
| «P70 Archivo» · `p70-archivo` (1.108) | Archiva, recupera, poda y lista el archivo | Botón; automático (programado); encadenado | 25 (12 botón, 13 programado) | **SE QUEDA** |
| «P80 Verificación del motor» · `p80-verificacion-motor` (257) | Compite y acepta el motor | Botón | 0 | **SE QUEDA**: es la aceptación del motor (D-129) |
| «P90 Automático» · `p90-automatico` (1.132) | Pruebas, métricas e IA de cierre de campaña | Automático | 1.186 | **SE QUEDA** |
| «_P90 Automático — Revisor de PR» · `revisor-pr` (142) | Revisa cada PR | Automático | 1.902 | **SE QUEDA**: disparo y permisos propios |
| «_P90 Automático — Fusión automática» · `auto-merge` (109) | Fusiona cuando P90 acaba en verde | Automático | ≥2.500 (tope de la API) | **SE QUEDA**: se dispara al terminar P90, no puede ir dentro |
| «Pruebas de la Plataforma» · `pruebas-plataforma` (borrado) | Nada: fichero borrado; última ejecución el 16-11 | Nadie | 7.506 en total | **SE RETIRA** de la lista borrando sus ejecuciones (§B4) |

## B. Respuestas

### 1. Cuál de los dos «P00 Campaña» sobra y qué falta para retirarlo

Sobra **`ejecucion-completa-proyecto.yml`** (la 00 antigua). Para retirarla sin romper nada faltan cinco cosas:

1. **Que termine la regeneración y caduquen las fichas vigentes** que la nombran: `2026-11-29_regeneracion-exacto-un-hilo`
   (14 días desde la frase; nombra la 00 y el Gestor) y `2026-11-29_noche-generales` (caduca el 02-12). Tampoco antes
   de fusionar la PR de T-573 (#1105), que cambia la 00 antigua.
2. **Paridad en la nueva** (`p00-campana` + `p00-cadena`), que hoy solo ofrece la elección vigente: (a) elecciones
   históricas (las del Gestor); (b) el mapa de 350 queda fuera (D-235); (c) copia durable en el archivo al cerrar
   cada territorio (la 00 llama a «P70 Archivo», la cadena no; T-573); (d) encadenado territorial → electoral.
3. **Validación real:** la nueva tiene una sola campaña en verde (aut11, 19-11) y estado «candidato». Hace falta una
   campaña con ficha nueva que dé el mismo producto que la 00 en varios territorios (test de equivalencia, D-129).
4. **Reapuntar a quien la usa:** `herramientas/guion_lanzar.py`, `legislatura_vigente.py`, `clave_eleccion.py`, las
   skills `lanzar-00`, `lanzar-campana` y `operador`, `docs/autorizaciones/PLANTILLA.md` y los tests que fijan su nombre
   (`test_design_a_catalogo`).
5. **Sin cambio en P90:** su disparo de IA de cierre busca el nombre «P00 Campaña», que conserva la nueva.

### 2. Botones visibles finales

**Seis (D-235)**, todos distintos: **«P00 Campaña», «P10 Fuentes», «P40 Publicación», «P50 Publicación académica»,
«P70 Archivo», «P80 Verificación del motor».** No hay botón propio para generar distritos ni para calcular resultados:
todo pasa por «P00 Campaña». Sin botón y al final de la lista: «P90 Automático», los dos «_P90 Automático — …» y los
cuatro «_Paso interno · …» (cadena de un territorio, distritos de un territorio, resultados electorales y puerta de
validación). De la familia P00 solo se ve uno (§E).

### 3. Parámetros técnicos que desaparecen de los formularios

- **Se van con los retirados:** selector de territorio por lista larga, edición de datos (una sola opción), estrategia
  y algoritmo de optimización, motor (opción ya retirada), alcance «electoral / territorial_only», «uso interno de la
  Activación», cadena electoral, **run id de origen**, territorios a la vez, modo «gestor / matriz / continuar», campaña,
  «solo plan», ensemble, «plan / prepare_one», fase y reutilizar electoral.
- **En los que se quedan:** P00, la opción «2026-11 (ensayo)» (ya pasada); P10, la opción «ensayo 2026-11-29» y la
  palabra «R2» en «Imágenes… y subir a R2» («y guardarlas en el archivo»); P70, el código de módulo en «Recuperar
  composición…» y en la ayuda de «Elección», y «Doble vuelta desde R2» («Comprobar la recuperación desde el archivo»);
  P80, la opción que nombra el motor antiguo por código de módulo y versión («motor anterior»); P50, la casilla
  «concepto_nuevo» (serie de DOI): fuera del formulario; si Zenodo no admite la serie, falla y el Operador consulta.

### 4. Listados fantasma y ejecuciones antiguas

- **Fantasma visible:** «Pruebas de la Plataforma», 7.506 ejecuciones. Al borrar todas, desaparece de Actions.
- **Retirados que GitHub sigue guardando:** 102 workflows con 5.009 ejecuciones (recorridas las 25.097; p. ej. `verificar-cataluna-2024`, `preparacion-fuentes`, `bateria-motor`, `forense-00`).
- **Ola 1 (ahora, no toca nada vivo):** ≈12.515 ejecuciones. **Ola 2 (tras retirar la 00 antigua, el Gestor, la
  Legislatura y la Elección, y publicar la regeneración):** 2.504 + 919 + 375 + 2 = 3.800 más. Total ≈16.314.
- Borrado por la API REST, una a una (≈3 h la ola 1 por el límite de peticiones), **solo con una frase del propietario
  al Operador** (T-397 b). La cifra exacta la da el inventario de T-397c (en curso); esta es su contraste.
- Los tres de GitHub (Dependabot ×2 y la publicación de Pages) no se pueden renombrar (D-159); el de Pages solo se
  quita desactivando GitHub Pages, y solo si el visor ya no está en Pages (depende de T-534).

### 5. `legacy/workflows/`

Regla propuesta: se conserva (a) la copia a la que apunta `ANTERIOR` en cada workflow vigente; (b) toda copia que cite
un test, fixture, `.dockerignore`, herramienta, skill o regla; (c) la última versión de cada workflow retirado. Lo
demás se borra: cada versión sigue en la historia de git. Aplicada hoy deja **≈182 de 526** (15 MB → ≈7 MB; cifra
exacta en su PR).
**No choca** con la regla de `gobernanza.md`: esta exige dejar la copia anterior y que `ANTERIOR` apunte a ella, lo
que (a) conserva; el test `GovernanceHeaders` no recorre workflows. Para que no vuelva a crecer, la PR añade una línea
a `.claude/rules/workflows.md`: al subir versión, la copia de la versión previa a la anterior se borra salvo (b).

### 6. Orden de las PR, de menor a mayor riesgo

**Antes de la regeneración** (no tocan la 00 antigua, el Gestor, la Legislatura, P10, P20, P30, P40, P70 ni la puerta):

1. **PR 1 · test de gobernanza** (solo `tests/`): lista aprobada de hoy, con el par repetido como única excepción.
2. **Ola 1 de borrado** (acción del Operador con frase, no es PR).
3. **PR 2 · poda de `legacy/workflows/`** con la regla del §5.
4. **PR 3 · retirar `activacion-por-eleccion.yml`** (nadie la llama).
5. **PR 4 · formularios de P00 nueva, P50 y P80** (§3).

**Después de la regeneración publicada y de caducar las fichas vigentes:**

6. **PR 5 · formularios de P10 y P70, quitar el botón de P20 y P30 y renombre de los pasos internos** (están en el
   camino de la 00).
7. **PR 6 · paridad de la P00 nueva** (§B1.2) y campaña de validación con ficha nueva (cambio de campaña: se presenta
   al detalle al propietario, D-129 paso 9).
8. **PR 7 · retirar el Gestor (7a) y después la 00 antigua con la Legislatura (7b)** y reapuntar consumidores
   (§B1.4, §E4). `no-automerge`.
9. **Ola 2 de borrado** (frase).

Tareas dormidas: T-397 (b) son las olas 1 y 2; T-397 (c) es el punto de Pages; T-397c da la cifra exacta; T-313
(notación P) no debe coincidir con las PR 5 a 7; T-383 y T-549 (bloques repetidos, puerta como acción compuesta) van
tras la PR 7; T-543 (ejecutor único) toma la lista final como entrada.

## C. Criterios de aceptación

| Medida | Antes | Después |
|---|---|---|
| Ficheros de workflow | 17 | **13** |
| Líneas | 12.573 | **≤ 10.000** (−2.858 de los cuatro retirados; la paridad de P00 suma ≈150-300) |
| Botones (lanzamiento manual) | 12 | **6** (D-235) |
| Filas en Actions | 21 (17 + 1 fantasma + 3 de GitHub) | **16** (13 + 3 de GitHub) |
| Nombres repetidos | 1 par («P00 Campaña») | **0** |
| Nombres que empiezan por «P00 Campaña» o «_P00 Campaña» (API) | 6 (4 + 2) | **1** |
| `legacy/workflows/` | 526 ficheros | **≤ 200** |

**Test de gobernanza** (`tests/test_t585_lista_workflows.py`, PR 1), sobre una lista aprobada fichero → nombre → botón
sí/no. Falla si: (1) aparece o falta un fichero respecto a la lista; (2) dos workflows tienen el mismo nombre (con la
excepción del par hasta la PR 7, que la borra); (3) un workflow con botón no empieza por «P» o uno sin botón no empieza
por «_» (salvo «P90 Automático»); (4) un formulario tiene un parámetro técnico (nombres con `id`, `run`, `sha`, `ref`,
`ruta`, `max_` u opciones con «R2» o códigos de módulo). Con control negativo: un fichero de prueba fuera de la lista
lo pone en rojo. Cada PR posterior acorta la lista en el mismo commit.

## D. Decisiones del propietario

Aprobado por el propietario el 30-11 (D-235):

1. **APROBADO** el veredicto de cada fila de la tabla A.
2. **APROBADO: seis botones**, sin botón propio para P20 ni P30.
3. **APROBADO: el mapa de 350 no va dentro de P00.**
4. **PENDIENTE:** la frase al Operador para la ola 1 (≈12.515 ejecuciones) y, más adelante, la ola 2 (≈3.800).
5. **APROBADA** la regla de poda de `legacy/workflows/` (§B5).
6. **APROBADO** quitar del formulario de P50 la casilla de la serie de DOI.
7. **APROBADAS** las cinco opciones del único «P00 Campaña» (§E3) y el nombre «_Paso interno · …» (§E1).

Cada PR de implementación sigue necesitando la aprobación de sus criterios (D-216) y, la PR 6, el detalle de D-129
paso 9.

## E. Requisito D-234: un solo «P00 Campaña» visible

### 1. Resultado

Queda **un** workflow visible de la familia: «P00 Campaña» (`p00-campana.yml`), con las opciones dentro. Hace falta
**un** paso interno, `p00-cadena.yml`, sin botón y con un nombre que no se confunde: «_Paso interno · cadena de un
territorio». No se puede fundir con el botón: la campaña reparte los territorios en una matriz (15 a la vez) y cada
territorio debe hacer en orden fuentes → distritos → resultados con sus puertas; una casilla de matriz solo admite un
job, así que la serie de cada territorio tiene que ser un workflow reutilizable aparte (diseño T-378, §3). La puerta de
validación también pasa a «_Paso interno · puerta de validación»; su conversión en acción compuesta va en T-549. Los
otros cuatro de la familia (la 00 antigua, el Gestor, la Legislatura y la Elección) se retiran (§B1, §E4).

### 2. Lo que ve el propietario en Actions, contado por la API (30-11)

| Nombre en Actions | Fichero | Ejecuciones (total) | Después |
|---|---|---|---|
| «P00 Campaña» | `ejecucion-completa-proyecto.yml` | 2.504 | se retira |
| «P00 Campaña» | `p00-campana.yml` | 21 | **el único botón** |
| «P00 Campaña — Gestor» | `gestor-campanas.yml` | 919 | se retira |
| «P00 Campaña — Legislatura» | `preparacion-legislatura-vigente.yml` | 375 | se retira |
| «_P00 Campaña — Elección» | `activacion-por-eleccion.yml` | 2 | se retira |
| «_P00 Campaña — cadena de un territorio» | `p00-cadena.yml` | 0 | «_Paso interno · cadena de un territorio» |

Los seis están en `main`. Recorridas las 25.097 ejecuciones del repositorio: hay **102 workflows retirados** que GitHub
sigue guardando (5.009 ejecuciones; la API los marca «deleted» y conservan su último nombre) y **ninguno lleva el
nombre «P00 Campaña»** (los más cercanos: «_Interno — Forense de la 00», 386 ejecuciones, y «_Interno — Controlar
Ejecución», 5). La API cuenta 4 «P00 Campaña…» y 2 «_P00 Campaña…»; si el propietario ve 4 «_P00 Campaña», los dos
que faltan no salen en la API: una captura de su barra de Actions permitiría localizarlos. Cifra: **antes 6 → después 1**.

### 3. Parámetros del único botón (propuesta cerrada)

| Nombre visible | Opciones | Por defecto | Sustituye a |
|---|---|---|---|
| Territorios | «todos», «congreso», «autonómicas» o códigos separados por comas (aut01, nac28) | sin valor: obligatorio | `territory_id`, `territory`, `tipo`, `territorios` del Gestor, `solo` |
| Elección | «legislatura vigente», «generales 2019-11», «generales 2019-04», «generales 2016», «generales 2015», «generales 2011» | «legislatura vigente» | `eleccion` del Gestor y de la Elección; se quita «2026-11 (ensayo)» |
| Cómo empezar | «Regenerar desde la fuente acreditada», «Reutilizar lo ya hecho», «Desde el principio» | «Regenerar desde la fuente acreditada» (el de hoy) | `execution_mode`, `inicio` del Gestor (su «aprovechar fuentes» pasa a «Reutilizar lo ya hecho») |
| Qué hacer | «Solo comprobar», «Comprobar y lanzar» | «Solo comprobar» | `solo_plan`, `operation`, `fase` |
| Publicar en el visor al terminar | «no», «sí» | «no» | `publish_result`, `publicar` del Gestor |

**Desaparecen sin sustituto** (se resuelven en el código o ya no existen): edición de datos, estrategia o algoritmo de
optimización, motor, ensemble, alcance «electoral / territorial_only» (la cadena hace siempre territorio → elección),
«uso interno de la Activación», cadena electoral, run id de origen, territorios a la vez (fijo en 15), modo «gestor /
matriz / continuar», campaña, reutilizar electoral y el mapa del Gestor (407 o 350; D-235: el de 350 no entra).

### 4. Camino de migración sin dejar una campaña a medias

- **Hoy usan la vía antigua:** la regeneración (ficha `2026-11-29_regeneracion-exacto-un-hilo` 1.3.0: la 00 por
  territorio en «Generar desde fuente territorial acreditada»; el Gestor solo si alguna fase se lanza con él, con plan
  en seco) y la noche (ficha `2026-11-29_noche-generales` 1.1.0: la 00 por territorio con `publication_mode=electoral` y
  `cadena_electoral=false`, y el Gestor en tandas de 10; caduca el 02-12). Ninguna usa la Elección ni el botón nuevo.
- **Orden de retirada** (cada paso exige: ninguna ejecución viva de lo que se retira, comprobado por la API, y ninguna
  ficha vigente que lo nombre):
  1. La Elección (PR 3): no la usa ninguna ficha ni la llama nadie.
  2. Paridad y validación del botón nuevo (PR 6) con una ficha nueva que lo nombre; mientras tanto, la vía antigua
     sigue entera para la regeneración.
  3. El Gestor (PR 7a): solo cuando hayan caducado o se hayan cerrado las dos fichas; nadie lo llama.
  4. La 00 antigua y la Legislatura juntas (PR 7b): la Legislatura solo la lanza la 00 con cadena electoral; retirarla
     antes rompería la 00.
  5. Renombres de los pasos internos (con la PR 5) y ola 2 de borrado (frase).
