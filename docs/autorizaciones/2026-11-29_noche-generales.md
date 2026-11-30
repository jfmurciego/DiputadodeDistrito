# Autorización de campaña 2026-11-29_noche-generales

VERSIÓN: 1.1.0
FECHA: 2026-11-30
ESTADO: BORRADOR (sin frase del propietario; no autoriza nada)
CAMBIOS: 1.1.0: la ruta pasa a ser la del diseño T-566 (la 00 por territorio en «Reutilizar progreso existente»), porque P10 por botón no encadena M07/M08 ni la puerta 04; piloto nac42 (Soria) en lugar de nac22; condiciones previas D2 (las 104 filas) y E (M06 localizable); nac22 fuera mientras siga bloqueada; topes y FUERA ajustados; se añade el plan en seco. 1.0.0: ficha nueva (T-564).
MOTIVO: órdenes del Planificador del 30-11 (piloto, ruta, nac22 y T-570, M06 localizable, Gestor y T-572) tras el plan en seco del Operador sobre `main` a38778fb.
ANTERIOR: legacy/docs/autorizaciones/2026-11-29_noche-generales_v1.0.0_20261130.md

- Decisión: D-52 (autorización por campaña). Chat del Operador: el vigente cuando se dé la frase (hoy session_01KQDtFtZAFmbMHyrYt5nvU2).
- Frase literal del propietario: PENDIENTE. Debe ser: «Autorizo 2026-11-29_noche-generales tal como figura en la ficha (gasto semanal N %).»
- Fecha y hora de la frase (Europe/Madrid): PENDIENTE.
- Caducidad: 2026-12-02 23:59 (Europe/Madrid).
- Gasto semanal al autorizar: el Operador lo mide antes de pedir la frase y pone N % (D-46: 15.000 min/semana; aviso al 70 %). Los runners cuestan 0 USD (repositorio público); cuenta el reloj de los jobs.

## Condición previa (todas, antes de pedir la frase)
1. **A:** el release `fuente-infoelectoral-02202611` existe con el ZIP de Interior por mesa, sin modificar, y la URL oficial anotada. El 29-11 a las 23:45Z no existía.
2. **B:** los 52 contratos 2026 válidos, fusionados en `configuracion/contratos_infoelectoral.yaml` y con `main` en verde.
3. **C:** las siglas resueltas (código 0 del generador, o la homologación decidida por el propietario y fusionada).
4. **D:** la #1067 en `main` (hecho el 29-11, 320de6bb) y `main` en verde. Por sí sola no cambia la elección vigente.
5. **D2:** la segunda entrega de T-568 en `main` y `main` en verde: las 104 filas de nac01…nac52 (`registro_electoral.yaml` y `preparacion_legislatura_vigente.yaml`) y `legislatura_vigente.yaml` regenerado con `python herramientas/vigente_congreso_2026.py --escribir`, que exige B. Sin ella la 00 sigue leyendo 2023.
6. **E:** M06 localizable para cada territorio que se lance: su `ddd-state-<run>-M06` y su `ddd-audit-<run>` vivos en Actions, o en una release `almacen-m06-*` (la lee la puerta 02; P30 baja hoy el M06 de Actions, así que un territorio que dependa de la release no se lanza hasta que P30 también la lea). Los artefactos de la campaña nacional del 15/16-11 caducan a los 14 días: el 30-11 a las 04:52Z habían caducado los de las 52 (`caducidad_original` de `orchestracion/archivo_r2.json`) y no se creó ninguna copia durable, así que hoy ninguna provincia cumple E. Las provincias sin M06 localizable quedan FUERA de esta ficha y reciben sus resultados de 2026 en la campaña de regeneración (`2026-11-29_regeneracion-exacto-un-hilo`).

## Límites
- **Qué se lanza (diseño T-566, fila «Lanzamientos»):** la 00 (`ejecucion-completa-proyecto.yml`, «P00 Campaña»), **una por territorio**, con `data_edition=2025`, `execution_mode=Reutilizar progreso existente`, `optimization_algorithm=Canónico`, `motor=motor2`, `publication_mode=electoral`, `publish_result=false`, `lanzado_por_eleccion=false` y `cadena_electoral=false`. Dentro: 03 (prepara el electoral 2026) → puerta 03 → 04 (M07/M08) → puerta 04. Si la 00 acaba en `SKIPPED_NO_ACCREDITED_PAIR`, el propio flujo encadena como bot la Activación de Legislatura y otra 00 «Reutilizar»: cuentan como la misma ejecución.
  1. **Piloto:** nac42 (`territory_id=Congreso Soria`; 2 escaños en 2023 y en 2026).
  2. **Tras el piloto:** se comprueban los criterios 1 a 4 del diseño (`docs/ESTUDIOS/T566_eleccion_2026_en_la_03.md`) antes de seguir.
  3. **Las demás:** las provincias que cumplan E, con los mismos inputs, en tandas de 10 como máximo. El Gestor (`gestor-campanas.yml`: `eleccion=legislatura vigente`, `tipo=nacional`, `territorios=` la lista, `inicio=reutilizar progreso`, `publicar=no`, `ensemble=ninguno`, `mapa=407`, `max_paralelo=3`, `modo=gestor`) solo sustituye a las tandas si su plan en seco (`solo_plan=true`), citado aquí antes de lanzarlo, da «reutilizar» para todos los territorios de la lista (con T-572 en `main`, 0112f360, el plan en seco local lo da para las 52).
- **Elección y territorios:** Congreso 2026-11-29, nac01…nac52. nac22 (Huesca) queda FUERA mientras siga bloqueada (`DURABLE_LINEAGE_INCOMPATIBLE`, T-570) y se lanza dentro de esta ficha cuando T-570 esté en `main`. Si el barrido de T-570 encuentra más territorios bloqueados, quedan FUERA igual.
- **Mapa/ensemble:** los mapas vigentes publicados, sin regenerar (`run_generate=false`), con la tabla de equivalencia 2026→2023 (D-65/D-99: la sección partida va entera al distrito de más población). Sin ensemble.
- **Publica:** NO (`publish_result=false`). La P40 lleva una frase propia del propietario (D-99).
- **Tope de coste:** 52 ejecuciones en total, una por territorio (el piloto cuenta), y 60 min de reloj por ejecución. Si se pasa, se para.
- **Tope de reintentos:** 1 por territorio y solo ante un fallo transitorio de GitHub (red, artefacto no visible, cola sin jobs > 15 min); 5 reintentos en toda la campaña.
- **FUERA:** P40 y cualquier publicación; P10 y P30 por botón (P30 da exit 44 sin producto territorial reutilizable); la regeneración territorial («Generar desde fuente territorial acreditada», «Ejecutar desde el principio», ficha `2026-11-29_regeneracion-exacto-un-hilo`, D-226); nac22 mientras siga bloqueada; autonómicas (aut*); P50 y P75; borrados en R2; fusiones; retocar el ZIP de Interior (si el formato no encaja, apartado F de la hoja).
- **Condición de parada:** el primer fallo no transitorio (D-52); `FORMATO_NO_ENCAJA`; un criterio del diseño T-566 incumplido en el piloto; un tope alcanzado; la caducidad; o una orden contraria del propietario (prevalece la más reciente).

## Plan en seco (30-11, `main` a38778fb, registro 2026 simulado con la receta de `tests/test_t568_vigente_2026.py`)
- nac42, «Reutilizar progreso existente»: `run_prepare_electoral=true`, `run_generate=false`, `run_incorporate=true`, `run_prepare_territorial=false`, `electoral_source_gap=null`. Producto territorial del run 43788408190 (PASS). La evidencia de 2023 se descarta: `ELECCION_DISTINTA: congreso_soria_2023-07-23 != congreso_soria_2026-11-29`.
- nac42, «Generar desde fuente territorial acreditada»: `run_generate=true` (regenera el mapa). «Ejecutar desde el principio»: `TEMPORAL_CONTRACT_BLOCK` (población y seccionado deben referir al año electoral).
- nac22: «Reutilizar» bloqueado por `DURABLE_LINEAGE_INCOMPATIBLE`, también con el registro 2023. Con el registro 2026, «Generar desde fuente» y «Ejecutar desde el principio» dan `TEMPORAL_CONTRACT_BLOCK`; con 2023, «Generar desde fuente» sí planifica. nac22 solo se puede regenerar con la 00 antes de aplicar las 104 filas (dato para T-570).
- Gestor «legislatura vigente» nacional con `inicio=reutilizar progreso`: en a38778fb daba `nada` para las 52, porque las daba por publicadas con el M08 de 2023; con T-572 (`main` 0112f360) da «reutilizar» para las 52. Con `inicio=aprovechar fuentes`: regeneración para las 52.
- Puerta 04: no figura en el plan. El workflow la ejecuta tras la 04 con `publication_mode=electoral` y par acreditado (jobs `incorporar` y `puerta_04`).
- M06: la puerta 02 solo acepta el artefacto vivo o la copia durable de `localizar_artefacto_durable` (hoy, seis autonómicas), y P30 baja el M06 y la auditoría con `actions/download-artifact` del run de origen. De ahí la condición E. Usar el M06 publicado (T-571) se cerró como no viable: el blob solo trae el GeoJSON de distritos.

## Ejecutado
| Hora | Territorio | Workflow y modo | Run | Resultado | Ejecuciones/min acumulados | Reintento (n/R) |
|---|---|---|---|---|---|---|

## Cierre
Estado: `BORRADOR`. Último uso: —.
Una línea al Coordinador por run y al cierre; el fichero se actualiza en una PR de documentación del Operador (sin código).
