# Traspaso del Operador — 2026-11-30 (tarde)

VERSIÓN: 1.0.0
FECHA: 2026-11-30
ESTADO: activo
CAMBIOS: traspaso nuevo, porque el Operador session_01KQDtFtZAFmbMHyrYt5nvU2 llega al 66 % del umbral de contexto con dos encargos de documentación por delante.
MOTIVO: D-160. Linaje en profundidad 0 de 8: el Operador saliente crea a su sucesor.
ANTERIOR: ninguna (fichero nuevo; el traspaso previo es archivo/docs/TRASPASO_OPERADOR_2026-11-30.md)

> **Aviso (D-52, D-160).** No hay ninguna autorización vigente que traspasar. La única frase recibida («Lanza la P40 solo el sitio», 30-11, 12:58Z) era para un lanzamiento y ya se usó. Toda frase nueva se pide en el chat del Operador nuevo.

## Sesiones vivas
- Planificador: session_01KQDtFtbjHrVwhhgHnNE6nU.
- Coordinador: session_01KQDtFsRapKvmmZaWddgWeF.
- Operador saliente: session_01KQDtFtZAFmbMHyrYt5nvU2. Lo archiva el Operador nuevo cuando haya leído este traspaso.

## En vuelo
- Publicación «Solo el sitio» (`p40-publicacion.yml`, `que_publicar=Solo el sitio`, `simular=false`): run 46423835988, creado a las 12:59Z sobre `main` 8a36c133. Pages desplegado bien. El job «Subir datos y sitio a R2» (141877279378) empezó a las 13:19Z y a las 14:07Z seguía en el paso de los datos de la web (primer llenado del bucket `ddd-web-datos`). El log de un job no se puede leer hasta que termina. Al terminar: leer ese job, una línea al Coordinador y resultado al propietario. Su objetivo era probar las claves R2 de la web.

## Encargos pendientes (del Planificador, vía Coordinador, 30-11 14:04Z)
1. **Fichas por D-236.** La de la regeneración (`documentacion/autorizaciones/2026-11-29_regeneracion-exacto-un-hilo.md`, 1.3.0 en `main`) pasa a lanzarse desde la fuente con población y seccionado de 2025; se conserva su condición previa 5 (las dos PR de la copia duradera en `main`; la #1103 está fusionada y la #1105 sigue abierta con `no-automerge`). La de la noche (`2026-11-29_noche-generales.md`, 1.1.0) queda sin objeto, porque los resultados de 2026 irán con la regeneración. PR normal, con versión nueva y copia en `legacy/`.
2. **Ficha del borrado de ejecuciones antiguas, primera tanda (D-235, unas 12.500),** con el número exacto del inventario de T-397c. `documentacion/autorizaciones/README.md` pone «borrado de runs» en «FUERA siempre»: el permiso tiene que ser una frase del propietario específica para ese borrado, no una campaña con reintentos.
- **Fuentes pedidas al Coordinador a las 14:10Z y sin respuesta al escribir esto:** el texto literal de D-235 y D-236 (no están en `documentacion/PLAN.md` de `main` 0da895b2), el modo exacto que fija D-236 (el diseño de T-581 está en la #1106, sin fusionar) y la ruta del inventario de T-397c. Sin ellas no se escribe ninguna de las dos fichas.
- El propietario ha pedido «la frase que pide el Planificador». Se le ha dicho que no hay frase válida hasta que las fichas estén escritas y cumplan sus condiciones, y que la dará en el chat del Operador nuevo.

## Pendiente del propietario
- El ZIP de Interior por mesa del 29-11-2026 en el release `fuente-infoelectoral-02202611` y su URL oficial (404 a las 14:05Z). No se le recuerda: avisa él cuando haya dato oficial.
- Orden de fusión de la #1105 (copia duradera al cierre de cada ejecución completa; `pruebas` en verde a las 13:04Z).
- Las listas finales de secretos y variables (solo nombres) tras sus últimos cambios; las pidió también el Coordinador.

## Estado de los secretos y variables de R2 (solo nombres)
- La sesión cloud no puede listarlos: el proxy da 403 en secretos, variables y entornos.
- A nivel de repositorio, según lo pegado por el propietario y el log de `limpiar_pruebas`: secretos `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_WEB_*`, `R2_SITIO_*` y `R2_PRUEBAS_*`; variables `R2_ACCOUNT_ID`, `R2_BUCKET`, `R2_WEB_BUCKET`, `R2_SITIO_BUCKET` y `R2_PRUEBAS_BUCKET`.
- Sin confirmar: que haya borrado del entorno `publicacion` las copias viejas de `R2_SITIO_*` y `R2_PRUEBAS_*` (un secreto de entorno tapa al de repositorio).
- Las claves de pruebas funcionan: `limpiar_pruebas` pasa en `main` desde la #1104.
- Avisado al propietario, sin decisión: `OPENAI_API_KEY` no lo lee ningún workflow; los secretos de la app de registro están también a nivel de repositorio, así que no solo los ven los jobs del entorno `registro` (D-162 pretendía lo contrario).

## Lo ocurrido desde el traspaso anterior
- Noche del 29 al 30-11: los artefactos del mapa de las 52 provincias (campaña del 15/16-11) caducaron en Actions entre las 19:41Z y las 04:52Z. El propietario no ejecutó el rescate manual que se le ofreció. La ruta rápida de la noche (reutilizar el mapa) quedó sin provincias y el Planificador llevó los resultados de 2026 a la regeneración.
- #1075 fusionada: fichas de la noche 1.1.0 y de la regeneración 1.2.0 (hoy 1.3.0 en `main`).
- Gasto semanal medido a las 12:49Z: semana 2026-W49, 2.626 de 15.000 min (17,5 %).

## Runs
| Run | Qué | Resultado |
|---|---|---|
| 46423835988 | Publicación «Solo el sitio» para probar las claves R2 de la web | en vuelo; Pages bien, subida a R2 en curso |

## Lecciones (las duraderas van también a CLAUDE.md y a `.claude/rules/` en esta PR)
- **Caducidad del mapa.** La puerta 02 solo acepta el artefacto vivo o la copia de `localizar_artefacto_durable`, y la incorporación de resultados lo baja de Actions con el run de origen. El archivo de R2 solo guarda un paquete mínimo. Antes de planear nada sobre mapas existentes, mirar `caducidad_original` en `motor/orchestracion/archivo_r2.json`.
- **Plan en seco sin lanzar.** Con la receta de `tests/test_t568_vigente_2026.py` (raíz temporal con enlaces y las 104 filas) se ejecuta `python -m herramientas.resolver_ejecucion_completa` por modo y `gestor_campanas_2.build` para el Gestor. Con el registro en 2026, «Ejecutar desde el principio» daba `TEMPORAL_CONTRACT_BLOCK` y Huesca no se podía regenerar; lo aborda T-581.
- **Guion de lanzar (T-516).** `python motor/herramientas/guion_lanzar.py <ficha> --workflow 00 --territorio nacNN` compone el dispatch; sin la frase en la ficha sale con 3 y no imprime nada.
- **GitHub desde la nube.** El MCP de GitHub está retirado: todo con `gh api` REST. El dispatch de la publicación funcionó así; el run nuevo se localiza filtrando por `created_at` posterior al dispatch.
- **Gasto semanal.** `motor/orchestracion/metricas_proceso.json` no traía `gasto_semanal`; se mide con `python motor/herramientas/metricas_proceso.py --dias 1 --max-logs 0 --presupuesto-min 5 --salida <fichero fuera del repo>`.
- **Rama de la sesión.** Solo se puede empujar a la rama asignada; tras el squash de su PR se fusiona `origin/main` en ella (sin forzar).
- **Consumo.** Este chat corrió con un modelo grande a esfuerzo máximo y gastó el 66 % del contexto en 14 horas. El rol tiene asignado `sonnet` y `medium` en `motor/configuracion/presupuesto_ventana.json`.
