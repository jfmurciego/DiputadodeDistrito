# Núcleo único de reglas (T-137, motor 2 · fase 0)

Estado (18-12-2026): F0 (este diseño) y F1 (el núcleo, T-160) hechas; el núcleo vive en el paquete Deslinde, en
`motor/paquetes/deslinde/src/deslinde/reglas/` (salió de `ddd_motor2` en T-257, D-88), y su definición vigente está en `DESLINDE_1_0.md` §2. **F2 (sombra) hecha, con los límites de su informe**
(M-A4CERT-11): `motor/herramientas/informe_sombra_reglas.py` y `INFORME_SOMBRA_REGLAS_2026-12-18.md`; compara por clase de regla (no por distrito), sin contigüidad ni R-NUCLEO y con M06 sin ejecutar, y es una foto que envejece (`--comprobar-foto`). Las cuatro decisiones de criterio y el umbral
cadena/enumeración los aprobó el propietario en D-44 (10-11; «provisionales hasta que la batería mida cuántos territorios cambian de veredicto con cada
opción»; esa medida está en el informe de F2). El relevo de la validación de producción (F4) no consta hecho: `validar_ejecucion.py` y M05 siguen con sus
propias comprobaciones; lo que queda sin decidir está en «Propuestas para decidir». El resto del documento es el diseño original con las rutas corregidas.
Inventario de partida: `archivo/docs/ESTUDIOS/T137_NUCLEO_REGLAS/INVENTARIO_DIVERGENCIAS.md`.

## Objetivo

Una sola definición ejecutable de «plan válido» que usen la batería (T-132), los generadores del motor 2 y, tras el
relevo, la validación de producción. El motor 2 vive al lado (`motor/ddd_motor2/`); M04/M05/`ddd_core` y sus huellas no se
tocan hasta que el propietario decida el relevo.

## Diseño

Paquete `motor/paquetes/deslinde/src/deslinde/reglas/`, Python puro (sin pandas, geopandas ni shapely; solo stdlib), dos capas:

1. **Datos declarativos** (`modelo.py`, dataclasses congeladas):
   - `Unidad(id, poblacion:int, municipio, particion, provincia, nucleo_cerrado:str|None)`: unidad atómica; la sección
     es una unidad trivial. Población entera (sin márgenes `1e-9`).
   - `Problema(unidades, aristas, puentes)`: grafo operativo; los `topology_bridges` son aristas declaradas aparte para
     poder informar de ellos.
   - `Reglas`: se construye **solo** con `Reglas.desde_contrato(cfg)`, que aplica una única precedencia y normalización
     (claves de partición/provincia normalizadas una vez) y **falla** si falta una razón (como `hard_limits`; sin
     0,80/1,75 por defecto). Campos: K, cuotas por provincia, suelo, techo, tolerancia, exenciones municipales y por
     partición, provincia única, disciplina municipal (campo, `max_mixed`), núcleos cerrados, contigüidad.
     Expone `huella()` (sha256 de su forma canónica) para que batería y evidencias digan con qué reglas se midió.
2. **Evaluador** (`evaluar.py`):
   - `evaluar(problema, reglas, asignacion) -> Informe`: completo; lista de `Violacion(regla, ambito, detalle)` con
     códigos estables (`R-POB-SUELO`, `R-POB-TECHO`, `R-K`, `R-PROV`, `R-CUOTA`, `R-CONTIG`, `R-ATOM`, `R-MUN-MIN`,
     `R-MUN-MAX`, `R-MUN-MIXTOS`, `R-NUCLEO`) y métricas no duras (desviación, fuera de tolerancia).
   - `Estado` incremental (poblaciones, municipios por distrito, mixtos) con `movimiento_valido(u, d0, d1)` y
     `aplicar(...)`: el camino caliente de los generadores (Flip/ReCom/recocido) consulta lo mismo que `evaluar`.
     Contigüidad incremental: BFS local del distrito origen.
   - Invariante comprobado por test: tras cualquier secuencia de `aplicar`, `Estado.violaciones() == evaluar(...)`.
3. **Adaptadores** (`adaptadores.py`, fuera del núcleo; aquí sí pandas/geopandas): de M03/M04/M05 al `Problema`, y
   `validar_ejecucion` → `evaluar` para compararlos en la batería.

Decisiones de criterio, **aprobadas por el propietario en D-44** (10-11; verificadas en `archivo/docs/PLAN_HISTORICO_2026-12-16.md` D-44 y D-66 y en
`documentacion/registro/2026-11-10_t160-nucleo-reglas.md`). Son los valores por defecto de `Criterio()` (`reglas/modelo.py`); la opción discutida va entre paréntesis:
- Tolerancia: **(a) métrica**, como VAL/GCP: la tolerancia de población es un objetivo y los límites duros son solo suelo y techo (la dura, como GCE, no se aprobó).
- `max_mixed`: **(a) el del contrato**, con 1 por defecto (D-66: máximo 1 sin admitir las infracciones del mapa vigente; una excepción explícita, con motivo, hasta 2).
- Defaults de provincia única: **(a) obligatoria y explícita en el contrato** (fallar si falta; ni True ni False por defecto).
- Exención por partición en distritos con varias particiones: **(b) todas** (solo vale si todas las particiones del distrito están exentas).
- Medida de F2 (informe `INFORME_SOMBRA_REGLAS_2026-12-18.md`, composiciones versionadas): cambiar solo una de estas decisiones cambia el veredicto de Deslinde en
  0 territorios para `max_mixed`, provincia por defecto y exención por partición, y en 15 de 69 para la tolerancia dura. Es una medida, no una decisión nueva.

## Enumerador exacto (criterio del propietario: cadena solo donde el espacio es grande)

Donde el espacio de planes cabe (K≤3 o pocas unidades; p. ej. Álava, con cadena degenerada según
`motor/ddd_ensemble/statistical_quality.py`: `unique_state_ratio<0,10` y `self_loop_rate>0,90`), se enumeran todos los
planes en vez de muestrear. No se rebajan umbrales de calidad ni se tocan tolerancias por territorio.

Qué usa del núcleo (la misma definición de plan válido, sin copia):
- `Problema` y `Reglas` tal cual; `evaluar` como veredicto final de cada plan enumerado.
- Poda durante la enumeración con predicados parciales del núcleo, que deben ser **monótonos** (si fallan en un
  plan parcial, fallan en todo plan que lo extienda): techo, contigüidad del bloque cerrado, provincia única,
  cuotas por provincia, R012 máx y mixtos, núcleos cerrados. Suelo y R012 mín solo se comprueban en distritos
  cerrados. El núcleo expone estos predicados (`podar(parcial)`) y un test comprueba que enumerador + poda dan el
  mismo conjunto que `evaluar` sobre fuerza bruta en problemas pequeños.
- Salida: número exacto de planes válidos y su lista (o huella) para la batería; la elección del oficial entre ellos
  es decisión de criterio aparte.

Umbral entre cadena y enumeración (D-44: «se enumeran todos los planes con un límite de esfuerzo y, si no termina, se muestrea», es decir (b) por presupuesto de nodos, `Criterio.metodo="presupuesto"`; opciones originales):
- (a) **Por tamaño a priori**: K≤3 o nº de unidades ≤ N. Simple; no garantiza que la enumeración termine.
- (b) **Por cota del espacio**: contar particiones conexas (p. ej. cota superior por enumeración con presupuesto
  de nodos); enumerar si se completa dentro del presupuesto, si no, cadena.
- (c) **Por diagnóstico de la cadena**: correr la cadena y, si sale degenerada con los umbrales actuales de
  `statistical_quality`, pasar a enumeración. Usa evidencia ya existente, pero gasta la cadena primero.
- Evidencia que se pidió antes de fijarlo (histórico): recuento exacto de T-136 en Álava y tiempo de enumeración frente a
  tamaño en los territorios pequeños de la batería.

## Migración sin invalidar huellas

1. **F0 (esta tarea)**: documento + inventario.
2. **F1** (hecha, T-160): el paquete `reglas/` + tests unitarios con planes sintéticos de cada divergencia del inventario; sin
   importarlo desde producción. Huellas intactas.
3. **F2 · sombra** (hecha con los límites que declara el informe en su §1, M-A4CERT-11, 18-12-2026; foto: se rehace antes de decidir F4): la herramienta `motor/herramientas/informe_sombra_reglas.py` ejecuta `validar_ejecucion` real y `evaluar`
   (con `Criterio()` y `compatibilidad_produccion()`) sobre cada territorio con composición versionada y escribe una fila por discrepancia con su causa o «sin explicar»;
   su informe está en `INFORME_SOMBRA_REGLAS_2026-12-18.md`. Toda discrepancia se explica por una decisión de criterio o se corrige en el núcleo.
4. **F3**: los generadores del motor 2 usan solo el núcleo. GCP/GCE/CAN siguen como están.
5. **F4 · relevo** (decide el propietario): `validar_ejecucion` llama al núcleo con versión nueva y legacy; las
   huellas M05 no cambian porque no se toca M05; la 00 de comprobación será «Generar desde fuente».

## Propuestas para decidir (sin decisión registrada del propietario)

- **F4, relevo**: que `validar_ejecucion` llame al núcleo (versión nueva y legacy). Sigue siendo del propietario (ver la migración, paso 5).
- **Exención por partición en producción**: `validar_ejecucion.floor_exempt_districts` y M06 usan «la primera» partición ordenada; D-44 aprobó «todas». El informe de F2
  mide 0 territorios afectados (todos los contratos exigen provincia única por distrito, así que un distrito no mezcla particiones), pero la divergencia está viva: se
  activaría con un contrato sin provincia única. Alinearla cambia código que entra en huella (M06, validar_ejecucion): no se hace aquí.
- **Perfil `Criterio.compatibilidad_produccion()`**: describe validar_ejecucion 1.3.5. Con la 1.4.0 (`max_mixed` del contrato y claves `require_*` obligatorias) dos de sus cuatro
  campos (`max_mixtos`, `provincia_defecto`) ya no describen producción; el informe lo muestra en sus casos de control. Actualizarlo o retirarlo toca `Criterio`: no se hace aquí.
- **D-44 definitivo**: el propietario lo dejó provisional hasta medir; la medida está en el informe de F2. Darlo por definitivo (o reabrir la tolerancia, la única con efecto
  medido) es decisión suya.

## Riesgos

- **Cambio silencioso del veredicto**: fijar una opción (p. ej. tolerancia dura) cambia PASS/FAIL históricos. Mitiga
  F2: ningún relevo con discrepancias sin explicar.
- **Rendimiento**: el evaluador puro debe igualar a GerryChain en el camino caliente; medir en Madrid/Barcelona
  (mayor K) antes de F3.
- **Puentes topológicos**: hoy el ensemble no los admite; el núcleo los modela, pero el generador debe respetarlos.
- **Copias que reaparecen**: regla de revisión: ningún módulo nuevo define suelo/techo/R012; un test busca
  `population_floor_ratio` fuera de `motor/paquetes/deslinde/src/deslinde/reglas/` y de los módulos de producción congelados.
- **Datos de entrada**: el formato de `ddd_unit_id` no se interpreta; el municipio va como campo de la unidad
  (corrige la divergencia 4).
