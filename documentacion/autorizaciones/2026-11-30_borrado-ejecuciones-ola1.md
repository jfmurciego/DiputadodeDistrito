# Autorización puntual 2026-11-30_borrado-ejecuciones-ola1

VERSIÓN: 1.0.1
FECHA: 2026-12-01
ESTADO: COMPLETADA (la frase del propietario se dio el 30-11 y el borrado terminó el 01-12; 103 procesos a cero)
CAMBIOS: 1.0.1 — se anota la frase literal, su fecha y hora, y el resultado. 1.0.0 — ficha nueva.
MOTIVO: D-235 (ola 1 de borrado de ejecuciones antiguas, T-585) y orden del Planificador del 30-11.
ANTERIOR: legacy/docs/autorizaciones/2026-11-30_borrado-ejecuciones-ola1_v1.0.0.md

- Naturaleza: NO es una campaña D-52. «Borrado de runs» está en «FUERA siempre» de `documentacion/autorizaciones/README.md`: esta ficha solo prepara la petición; el permiso es una frase del propietario específica de este borrado, en el chat del Operador, sin reintentos ni herencia.
- Frase literal del propietario (30-11, ~00:24 Europe/Madrid, 23:24Z): «Autorizo el borrado de las 12.514 ejecuciones de la ola 1 tal como figura en la ficha 2026-11-30_borrado-ejecuciones-ola1.» Aclaración del 01-12: «Un error 500 cuenta como transitorio; reintenta el borrado de la ola 1.» y «si, relanza». (Antes figuraba: PENDIENTE.) Debe ser: «Autorizo el borrado de las 12.514 ejecuciones de la ola 1 tal como figura en la ficha 2026-11-30_borrado-ejecuciones-ola1.»
- Fecha y hora de la frase: 2026-11-30 23:24Z (2026-12-01 00:24 Europe/Madrid).
- Caducidad: 24 h desde la frase, es decir 2026-12-01 23:24Z. El «si, relanza» del 01-12 (~13:45Z) y la aclaración sobre el 500 no renuevan ni amplían la caducidad: se dieron dentro del plazo y solo reanudaron el mismo borrado. El borrado terminó el 01-12 antes de las 15:00Z.
- Gasto semanal: el borrado por API no consume minutos de ejecución (0 min); el Operador mide el acumulado antes de pedir la frase.

## Qué se borra
- **12.514 ejecuciones** de **103 procesos retirados** (estado «deleted» o fichero ausente de `main`), incluido el fantasma «Pruebas de la Plataforma» (7.506). Fuente: `archivo/docs/ESTUDIOS/T585_LIMPIEZA_WORKFLOWS/INVENTARIO_OLA1.csv` (sha256 `f55d96992f665de2dc34276731f8350c5bb92fd71556e50f8d2d7f2b66421483`, leído el 2026-11-30 14:34Z, #1115) y criterio de `DISENO.md` §B4.
- Irreversible: GitHub no recupera una ejecución borrada. Los registros de lo ocurrido siguen en git y en `documentacion/registro/`.
- Método: API REST, una ejecución cada vez (`DELETE actions/runs/{id}`), unas 3 h.

## Qué no se borra
Ninguna ejecución de un proceso activo (incluidos los que la ola 2 retirará: 3.801) ni los internos de GitHub (Dependabot, Pages, gráfico de dependencias).

## Antes de borrar (el Operador, el día de la frase)
1. Repetir la lectura del inventario y comparar procesos y cifras con esta ficha; si un proceso listado está vivo o difiere de forma relevante, parar e informar. Las entradas nuevas posteriores al 14:34Z solo se añaden si son de un proceso de la lista.
2. Tomar la lista de identificadores solo de esos 103 procesos retirados.

## Parada
Primer error no transitorio (no un 429 ni un reintento de red), un proceso fuera de la lista o una cifra mayor que la de la ficha: parar, informar y no reintentar.

## Lista por proceso
| Proceso | Fichero | Ejecuciones | Última |
|---|---|---:|---|
| Pruebas de la Plataforma | `pruebas-plataforma.yml` | 7506 | 2026-11-16 |
| Pruebas DDD — R015 | `pruebas-ddd.yml` | 663 | 2026-09-18 |
| _Interno — Validar Contratos Territoriales | `validar-contratos-territoriales.yml` | 515 | 2026-11-10 |
| Verificar EleccionesDB · doce elecciones | `diagnostico-eleccionesdb-grupo-a.yml` | 395 | 2026-10-31 |
| Verificar Cataluña 2024 · paquete y registro en copia | `verificar-cataluna-2024.yml` | 395 | 2026-10-28 |
| _Interno — Forense de la 00 | `forense-00.yml` | 386 | 2026-11-16 |
| Verificar Minsait provisional · copia gobernada | `verificar-andalucia-2026-provisional.yml` | 362 | 2026-10-31 |
| Batería del motor motor2 D8 N=10 nac52 | `bateria-motor.yml` | 234 | 2026-11-16 |
| _Interno — Catálogo de procedencia | `catalogo-procedencia.yml` | 215 | 2026-11-10 |
| Verificar fuentes pendientes · Andalucía y Extremadura | `diagnostico-fuentes-electorales-pendientes.yml` | 203 | 2026-10-31 |
| P10 Fuentes — P11 Territoriales | `preparacion-fuentes.yml` | 198 | 2026-11-15 |
| _Interno — Numeración del Registro | `numerar-registro.yml` | 189 | 2026-11-10 |
| P50 Publicación | `desplegar-visor-publico.yml` | 147 | 2026-11-16 |
| P10 Fuentes — P12 Electorales | `preparacion-resultados-electorales.yml` | 124 | 2026-11-11 |
| P0 Verificación remota no productiva | `p0-verificacion-remota.yml` | 119 | 2026-10-31 |
| 06 Escenarios y Ensembles | `generar-alternativas-territoriales.yml` | 63 | 2026-11-09 |
| 02 Generación de Distritos Autonómicos | `produccion-distritos.yml` | 61 | 2026-10-25 |
| _Interno — Resultados ligeros | `resultados-ligeros.yml` | 57 | 2026-11-10 |
| Investigación — INE población 2026 Aragón | `validar-poblacion-ine-2026-aragon.yml` | 38 | 2026-10-28 |
| _Interno — Validar Productos Públicos | `validar-productos-publicos.yml` | 38 | 2026-11-09 |
| 06 Congreso — Preflight analítico León y Cáceres | `congreso-piloto-leon.yml` | 36 | 2026-10-28 |
| .github/workflows/_reutilizable-generacion-territorial.yml | `_reutilizable-generacion-territorial.yml` | 30 | 2026-10-26 |
| .github/workflows/_reutilizable-publicar-sitio.yml | `_reutilizable-publicar-sitio.yml` | 29 | 2026-09-23 |
| F10 electoral receipts — Asturias and Galicia | `f10-electoral-receipts-asturias-galicia.yml` | 29 | 2026-10-30 |
| .github/workflows/_reutilizable-incorporacion-electoral.yml | `_reutilizable-incorporacion-electoral.yml` | 28 | 2026-09-21 |
| Preparación DDD — territorio | `preparar-territorio.yml` | 25 | 2026-09-12 |
| .github/workflows/prueba-fuentes-oficiales.yml | `prueba-fuentes-oficiales.yml` | 25 | 2026-09-21 |
| .github/workflows/incorporacion-resultados-electorales.yml | `incorporacion-resultados-electorales.yml` | 24 | 2026-09-21 |
| Producción de distritos | `ejecucion-generacion-distritos.yml` | 21 | 2026-09-18 |
| DDD — prueba histórica IGN 2025 vs 2026 | `verificar_ign_temporal_2025.yml` | 20 | 2026-10-28 |
| Regresión M06 — Aragón | `regresion-m06-aragon.yml` | 19 | 2026-09-13 |
| Regresión M06 — Castilla y León | `regresion-m06-castilla-y-leon.yml` | 18 | 2026-09-13 |
| Optimización DDD — territorio | `optimizar-territorio.yml` | 16 | 2026-09-12 |
| G10 — Control de lote | `g10-control.yml` | 15 | 2026-09-16 |
| .github/workflows/publicar-checkpoint-cyl-m06.yml | `publicar-checkpoint-cyl-m06.yml` | 15 | 2026-09-21 |
| _Interno — Validar documentación pública | `validar-documentacion-publica.yml` | 14 | 2026-11-09 |
| F10 official electoral sources | `f10-electoral-source-validation.yml` | 13 | 2026-10-28 |
| Publicar sitio (GitHub Pages) | `publicar-sitio.yml` | 13 | 2026-09-14 |
| .github/workflows/smoke-gerrychain-galicia.yml | `smoke-gerrychain-galicia.yml` | 13 | 2026-09-21 |
| Consolidación DDD — territorio | `consolidar-territorio.yml` | 11 | 2026-09-12 |
| EXT-03 — M05 granular JSON | `extremadura-m05-json-probe.yml` | 11 | 2026-09-12 |
| Operación territorial DDD — M01 a M08 | `operacion-territorial.yml` | 11 | 2026-09-16 |
| F10 Preparación territorial aislada | `f10-preparacion-territorial-aislada.yml` | 9 | 2026-10-19 |
| Procedimiento DDD — Aragón | `procedimiento-ddd.yml` | 9 | 2026-09-11 |
| Adquirir SIEL Andalucía 2026 · snapshot | `adquirir-siel-andalucia-2026.yml` | 8 | 2026-09-27 |
| Operación territorial DDD — M01 a M08 | `picadora-territorial.yml` | 8 | 2026-09-15 |
| Auditoría M02-M03 — Extremadura | `auditar-topologia-extremadura.yml` | 7 | 2026-09-12 |
| EXT-03 — Barrido M04 Extremadura | `extremadura-m04-probe.yml` | 7 | 2026-09-12 |
| Mantenimiento programado · métricas | `mantenimiento-programado.yml` | 7 | 2026-11-16 |
| EXT-06 — C020 swap-polish | `extremadura-c020-swap-polish.yml` | 6 | 2026-09-12 |
| EXT-05 — C020 M05 polish probe | `extremadura-c020-m05-polish-probe.yml` | 5 | 2026-09-12 |
| _Interno — Controlar Ejecución | `orquestacion-control.yml` | 5 | 2026-11-10 |
| Archivar artefactos en R2 · todo lo vivo | `archivar-artefactos-r2.yml` | 4 | 2026-11-09 |
| CAT-03 — Cataluña cierre topológico | `cataluna-baseline-topologia.yml` | 4 | 2026-09-12 |
| Inventario M01 — Extremadura | `inventario-extremadura.yml` | 4 | 2026-09-11 |
| R015 — Migración de gobernanza | `r015-migracion.yml` | 4 | 2026-09-11 |
| Auditoría M02-M03 — Andalucía | `auditar-topologia-andalucia.yml` | 3 | 2026-09-12 |
| Exportar Aragón final para Flourish | `exportar-aragon-flourish.yml` | 3 | 2026-09-14 |
| EXT-03 — Prueba granular-open M04 | `extremadura-m04-granular-probe.yml` | 3 | 2026-09-12 |
| EXT-09 — Ventana M04 017-024 | `extremadura-window-sweep.yml` | 3 | 2026-09-12 |
| Inventario M01 — Andalucía | `inventario-andalucia.yml` | 3 | 2026-09-11 |
| Lote autónomo F1 — auditoría y GeoJSON | `lote-autonomo-f1-auditoria-geojson.yml` | 3 | 2026-09-12 |
| Poda de R2 · BORRADO | `podar-r2.yml` | 3 | 2026-11-10 |
| R016 — Aplicar candidato M05 | `r016-aplicar.yml` | 3 | 2026-09-11 |
| AND-06 — Barrido fino M04 Andalucía | `andalucia-and05-m04-sweep.yml` | 2 | 2026-09-12 |
| Aragón — M01 a M08 y visor | `aragon-ejecucion-integral.yml` | 2 | 2026-09-15 |
| C-01 — Robustez frente a semilla Aragón | `auditar-robustez-semillas-aragon.yml` | 2 | 2026-09-14 |
| EXT-07 — C020 1x2 probe | `extremadura-c020-1x2-probe.yml` | 2 | 2026-09-12 |
| EXT-08 — C020 2x2 probe | `extremadura-c020-2x2-probe.yml` | 2 | 2026-09-12 |
| EXT-11 — C020 fragility | `extremadura-c020-fragility.yml` | 2 | 2026-09-11 |
| EXT-13 — C020 topology A-B | `extremadura-c020-topology-ab.yml` | 2 | 2026-09-12 |
| EXT-12 — C020 topology move probe | `extremadura-c020-topology-move-probe.yml` | 2 | 2026-09-12 |
| EXT-13 — C020 topology polish | `extremadura-c020-topology-polish.yml` | 2 | 2026-09-12 |
| EXT-19 — D25 targeted 2x2 relay | `extremadura-d25-targeted-2x2.yml` | 2 | 2026-09-12 |
| EXT-04 — Sweep unidades internas M04 | `extremadura-internal-unit-sweep.yml` | 2 | 2026-09-11 |
| EXT-03 — Prueba granular M04-M05 | `extremadura-m05-granular-probe.yml` | 2 | 2026-09-11 |
| EXT-16 — M50 incoming bundle probe | `extremadura-m50-incoming-bundles.yml` | 2 | 2026-09-12 |
| EXT-18 — M50 asymmetric relay bundles | `extremadura-m50-relay-bundles.yml` | 2 | 2026-09-12 |
| EXT-17 — M50 relay probe | `extremadura-m50-relay-probe.yml` | 2 | 2026-09-12 |
| F1.4 — Extremadura M01-M06 canónico | `f104-extremadura-canonica.yml` | 2 | 2026-09-12 |
| Cierre complementario F1 — auditoría, salud y visualización | `f106-cierre-complementario-f1.yml` | 2 | 2026-09-12 |
| G10 — Operar lote durable | `g10-operar-lote.yml` | 2 | 2026-09-12 |
| R027 — M04 Cataluña y Madrid | `r027-m04-cataluna-madrid.yml` | 2 | 2026-09-12 |
| Verify Cloudflare R2 | `r2-test.yml` | 2 | 2026-11-03 |
| AND-04 — Andalucía M04-M05 topology polish | `andalucia-m04-m05-polish.yml` | 1 | 2026-09-12 |
| AND-03 — Preparación M04 Andalucía | `andalucia-m04-readiness.yml` | 1 | 2026-09-11 |
| R022 — Bootstrap España M01-M03 | `bootstrap-espana.yml` | 1 | 2026-09-12 |
| 05 Cadena de Publicación | `cadena-publicacion.yml` | 1 | 2026-11-08 |
| Extraer composición M06 · todos | `extraer-composicion-m06.yml` | 1 | 2026-11-07 |
| EXT-10 — C020 seed sweep | `extremadura-c020-seed-sweep.yml` | 1 | 2026-09-11 |
| EXT-14 — C020 topology polish sweep | `extremadura-c020-topology-polish-sweep.yml` | 1 | 2026-09-11 |
| EXT-03 — Auditoría conectividad M04 | `extremadura-m04-connectivity-audit.yml` | 1 | 2026-09-11 |
| EXT-15 — M50 residual outlier topology | `extremadura-m50-outlier-topology.yml` | 1 | 2026-09-11 |
| F1.2b — Persistir evidencia Castilla y León | `f102b-persistir-evidencia-cyl.yml` | 1 | 2026-09-12 |
| F1.4b — Persistir evidencia Extremadura | `f104b-persistir-evidencia-extremadura.yml` | 1 | 2026-09-12 |
| .github/workflows/g10-ejecutar-tramo-certificado.yml | `g10-ejecutar-tramo-certificado.yml` | 1 | 2026-09-12 |
| _Interno — Métricas del proceso | `metricas-proceso.yml` | 1 | 2026-11-09 |
| Prueba OpenAI | `prueba-openai.yml` | 1 | 2026-09-18 |
| Publicar versión de mapa | `publicar-version-mapa.yml` | 1 | 2026-11-09 |
| R023 — Diagnóstico topológico continental | `r023-diagnostico-topologico-continental.yml` | 1 | 2026-09-12 |
| R024 — Persistir diagnóstico R023 | `r024-persistir-r023.yml` | 1 | 2026-09-12 |
| R025 — Promoción continental M01-M03 | `r025-promocion-continental.yml` | 1 | 2026-09-12 |
| R026 — Inventario archipelágico | `r026-inventario-archipielagos.yml` | 1 | 2026-09-12 |

## Ejecutado
| Hora | Proceso | Borradas | Fallos | Resultado |
|---|---|---|---|---|

## Cierre
Estado: `COMPLETADA`. Inventario de solo lectura repetido el 2026-12-01 14:51Z: los 103 procesos a cero ejecuciones (12.514 borradas; el total del repositorio pasó de 25.393 a unas 13.230 al acabar esta ola). Último uso: 2026-12-01 ~14:30Z.
