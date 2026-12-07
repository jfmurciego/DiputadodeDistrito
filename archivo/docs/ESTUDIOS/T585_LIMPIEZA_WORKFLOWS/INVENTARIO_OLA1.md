# T-585 · Inventario de ejecuciones de Actions para la ola 1 de borrado

Generado el 2026-11-30 14:34 UTC con `inventario_ola1.py` (solo lectura de la API REST de `jfmurciego/DiputadodeDistrito`).

## Total de la primera tanda (ola 1)

**12.514 ejecuciones** de **103 procesos retirados**
(los que no figuran como workflow vivo —estado «deleted» o fichero ausente de `main`—, incluido el fantasma
«Pruebas de la Plataforma»). Criterio: DISENO.md §B4. No toca ningún proceso activo ni los internos de GitHub (`dynamic/…`: Dependabot, Pages).

- Ejecuciones de procesos activos que la ola 2 retirará (no cuentan aquí): 3.801.
- Ejecuciones leídas: 25.129; suma por proceso: 25.129; total declarado por la API (`actions/runs`): 25.146 (NO coinciden: entraron ejecuciones nuevas durante la lectura).
- Contraste con el diseño: ≈12.515 (7.506 + 5.009).

## Procesos

| Nombre visible | Fichero | Estado | Ejecuciones | Última | Ola |
|---|---|---|---:|---|---|
| _P90 Automático — Fusión automática | `auto-merge.yml` | activo | 5522 | 2026-11-30 |  |
| P00 Campaña | `ejecucion-completa-proyecto.yml` | activo | 2505 | 2026-11-30 | 2 (no cuenta) |
| _P90 Automático — Revisor de PR | `revisor-pr.yml` | activo | 1914 | 2026-11-30 |  |
| P90 Automático | `p90-automatico.yml` | activo | 1202 | 2026-11-30 |  |
| P00 Campaña — Gestor | `gestor-campanas.yml` | activo | 919 | 2026-11-30 | 2 (no cuenta) |
| P00 Campaña — Legislatura | `preparacion-legislatura-vigente.yml` | activo | 375 | 2026-11-16 | 2 (no cuenta) |
| Dependabot Updates | `dependabot-updates` | activo | 62 | 2026-11-23 |  |
| Interno · P40 Puerta de validación | `_reutilizable-puerta-validacion.yml` | activo | 26 | 2026-09-21 |  |
| P70 Archivo | `p70-archivo.yml` | activo | 25 | 2026-11-29 |  |
| P40 Publicación | `p40-publicacion.yml` | activo | 22 | 2026-11-30 |  |
| P00 Campaña | `p00-campana.yml` | activo | 21 | 2026-11-30 |  |
| P10 Fuentes | `p10-fuentes.yml` | activo | 9 | 2026-11-26 |  |
| Dependency Graph | `update-graph` | activo | 5 | 2026-11-30 |  |
| P50 Publicación académica | `p50-publicacion-academica.yml` | activo | 4 | 2026-11-22 |  |
| _P00 Campaña — Elección | `activacion-por-eleccion.yml` | activo | 2 | 2026-11-01 | 2 (no cuenta) |
| P30 Resultados electorales | `p30-resultados-electorales.yml` | activo | 1 | 2026-11-29 |  |
| pages-build-deployment | `pages-build-deployment` | activo | 1 | 2026-09-14 |  |
| _P00 Campaña — cadena de un territorio | `p00-cadena.yml` | activo | 0 |  |  |
| P20 Distritos | `p20-distritos.yml` | activo | 0 |  |  |
| P80 Verificación del motor | `p80-verificacion-motor.yml` | activo | 0 |  |  |
| Pruebas de la Plataforma | `pruebas-plataforma.yml` | retirado | 7506 | 2026-11-16 | 1 |
| Pruebas DDD — R015 | `pruebas-ddd.yml` | retirado | 663 | 2026-09-18 | 1 |
| _Interno — Validar Contratos Territoriales | `validar-contratos-territoriales.yml` | retirado | 515 | 2026-11-10 | 1 |
| Verificar EleccionesDB · doce elecciones | `diagnostico-eleccionesdb-grupo-a.yml` | retirado | 395 | 2026-10-31 | 1 |
| Verificar Cataluña 2024 · paquete y registro en copia | `verificar-cataluna-2024.yml` | retirado | 395 | 2026-10-28 | 1 |
| _Interno — Forense de la 00 | `forense-00.yml` | retirado | 386 | 2026-11-16 | 1 |
| Verificar Minsait provisional · copia gobernada | `verificar-andalucia-2026-provisional.yml` | retirado | 362 | 2026-10-31 | 1 |
| Batería del motor motor2 D8 N=10 nac52 | `bateria-motor.yml` | retirado | 234 | 2026-11-16 | 1 |
| _Interno — Catálogo de procedencia | `catalogo-procedencia.yml` | retirado | 215 | 2026-11-10 | 1 |
| Verificar fuentes pendientes · Andalucía y Extremadura | `diagnostico-fuentes-electorales-pendientes.yml` | retirado | 203 | 2026-10-31 | 1 |
| P10 Fuentes — P11 Territoriales | `preparacion-fuentes.yml` | retirado | 198 | 2026-11-15 | 1 |
| _Interno — Numeración del Registro | `numerar-registro.yml` | retirado | 189 | 2026-11-10 | 1 |
| P50 Publicación | `desplegar-visor-publico.yml` | retirado | 147 | 2026-11-16 | 1 |
| P10 Fuentes — P12 Electorales | `preparacion-resultados-electorales.yml` | retirado | 124 | 2026-11-11 | 1 |
| P0 Verificación remota no productiva | `p0-verificacion-remota.yml` | retirado | 119 | 2026-10-31 | 1 |
| 06 Escenarios y Ensembles | `generar-alternativas-territoriales.yml` | retirado | 63 | 2026-11-09 | 1 |
| 02 Generación de Distritos Autonómicos | `produccion-distritos.yml` | retirado | 61 | 2026-10-25 | 1 |
| _Interno — Resultados ligeros | `resultados-ligeros.yml` | retirado | 57 | 2026-11-10 | 1 |
| Investigación — INE población 2026 Aragón | `validar-poblacion-ine-2026-aragon.yml` | retirado | 38 | 2026-10-28 | 1 |
| _Interno — Validar Productos Públicos | `validar-productos-publicos.yml` | retirado | 38 | 2026-11-09 | 1 |
| 06 Congreso — Preflight analítico León y Cáceres | `congreso-piloto-leon.yml` | retirado | 36 | 2026-10-28 | 1 |
| .github/workflows/_reutilizable-generacion-territorial.yml | `_reutilizable-generacion-territorial.yml` | retirado | 30 | 2026-10-26 | 1 |
| .github/workflows/_reutilizable-publicar-sitio.yml | `_reutilizable-publicar-sitio.yml` | retirado | 29 | 2026-09-23 | 1 |
| F10 electoral receipts — Asturias and Galicia | `f10-electoral-receipts-asturias-galicia.yml` | retirado | 29 | 2026-10-30 | 1 |
| .github/workflows/_reutilizable-incorporacion-electoral.yml | `_reutilizable-incorporacion-electoral.yml` | retirado | 28 | 2026-09-21 | 1 |
| Preparación DDD — territorio | `preparar-territorio.yml` | retirado | 25 | 2026-09-12 | 1 |
| .github/workflows/prueba-fuentes-oficiales.yml | `prueba-fuentes-oficiales.yml` | retirado | 25 | 2026-09-21 | 1 |
| .github/workflows/incorporacion-resultados-electorales.yml | `incorporacion-resultados-electorales.yml` | retirado | 24 | 2026-09-21 | 1 |
| Producción de distritos | `ejecucion-generacion-distritos.yml` | retirado | 21 | 2026-09-18 | 1 |
| DDD — prueba histórica IGN 2025 vs 2026 | `verificar_ign_temporal_2025.yml` | retirado | 20 | 2026-10-28 | 1 |
| Regresión M06 — Aragón | `regresion-m06-aragon.yml` | retirado | 19 | 2026-09-13 | 1 |
| Regresión M06 — Castilla y León | `regresion-m06-castilla-y-leon.yml` | retirado | 18 | 2026-09-13 | 1 |
| Optimización DDD — territorio | `optimizar-territorio.yml` | retirado | 16 | 2026-09-12 | 1 |
| G10 — Control de lote | `g10-control.yml` | retirado | 15 | 2026-09-16 | 1 |
| .github/workflows/publicar-checkpoint-cyl-m06.yml | `publicar-checkpoint-cyl-m06.yml` | retirado | 15 | 2026-09-21 | 1 |
| _Interno — Validar documentación pública | `validar-documentacion-publica.yml` | retirado | 14 | 2026-11-09 | 1 |
| F10 official electoral sources | `f10-electoral-source-validation.yml` | retirado | 13 | 2026-10-28 | 1 |
| Publicar sitio (GitHub Pages) | `publicar-sitio.yml` | retirado | 13 | 2026-09-14 | 1 |
| .github/workflows/smoke-gerrychain-galicia.yml | `smoke-gerrychain-galicia.yml` | retirado | 13 | 2026-09-21 | 1 |
| Consolidación DDD — territorio | `consolidar-territorio.yml` | retirado | 11 | 2026-09-12 | 1 |
| EXT-03 — M05 granular JSON | `extremadura-m05-json-probe.yml` | retirado | 11 | 2026-09-12 | 1 |
| Operación territorial DDD — M01 a M08 | `operacion-territorial.yml` | retirado | 11 | 2026-09-16 | 1 |
| F10 Preparación territorial aislada | `f10-preparacion-territorial-aislada.yml` | retirado | 9 | 2026-10-19 | 1 |
| Procedimiento DDD — Aragón | `procedimiento-ddd.yml` | retirado | 9 | 2026-09-11 | 1 |
| Adquirir SIEL Andalucía 2026 · snapshot | `adquirir-siel-andalucia-2026.yml` | retirado | 8 | 2026-09-27 | 1 |
| Operación territorial DDD — M01 a M08 | `picadora-territorial.yml` | retirado | 8 | 2026-09-15 | 1 |
| Auditoría M02-M03 — Extremadura | `auditar-topologia-extremadura.yml` | retirado | 7 | 2026-09-12 | 1 |
| EXT-03 — Barrido M04 Extremadura | `extremadura-m04-probe.yml` | retirado | 7 | 2026-09-12 | 1 |
| Mantenimiento programado · métricas | `mantenimiento-programado.yml` | retirado | 7 | 2026-11-16 | 1 |
| EXT-06 — C020 swap-polish | `extremadura-c020-swap-polish.yml` | retirado | 6 | 2026-09-12 | 1 |
| EXT-05 — C020 M05 polish probe | `extremadura-c020-m05-polish-probe.yml` | retirado | 5 | 2026-09-12 | 1 |
| _Interno — Controlar Ejecución | `orquestacion-control.yml` | retirado | 5 | 2026-11-10 | 1 |
| Archivar artefactos en R2 · todo lo vivo | `archivar-artefactos-r2.yml` | retirado | 4 | 2026-11-09 | 1 |
| CAT-03 — Cataluña cierre topológico | `cataluna-baseline-topologia.yml` | retirado | 4 | 2026-09-12 | 1 |
| Inventario M01 — Extremadura | `inventario-extremadura.yml` | retirado | 4 | 2026-09-11 | 1 |
| R015 — Migración de gobernanza | `r015-migracion.yml` | retirado | 4 | 2026-09-11 | 1 |
| Auditoría M02-M03 — Andalucía | `auditar-topologia-andalucia.yml` | retirado | 3 | 2026-09-12 | 1 |
| Exportar Aragón final para Flourish | `exportar-aragon-flourish.yml` | retirado | 3 | 2026-09-14 | 1 |
| EXT-03 — Prueba granular-open M04 | `extremadura-m04-granular-probe.yml` | retirado | 3 | 2026-09-12 | 1 |
| EXT-09 — Ventana M04 017-024 | `extremadura-window-sweep.yml` | retirado | 3 | 2026-09-12 | 1 |
| Inventario M01 — Andalucía | `inventario-andalucia.yml` | retirado | 3 | 2026-09-11 | 1 |
| Lote autónomo F1 — auditoría y GeoJSON | `lote-autonomo-f1-auditoria-geojson.yml` | retirado | 3 | 2026-09-12 | 1 |
| Poda de R2 · BORRADO | `podar-r2.yml` | retirado | 3 | 2026-11-10 | 1 |
| R016 — Aplicar candidato M05 | `r016-aplicar.yml` | retirado | 3 | 2026-09-11 | 1 |
| AND-06 — Barrido fino M04 Andalucía | `andalucia-and05-m04-sweep.yml` | retirado | 2 | 2026-09-12 | 1 |
| Aragón — M01 a M08 y visor | `aragon-ejecucion-integral.yml` | retirado | 2 | 2026-09-15 | 1 |
| C-01 — Robustez frente a semilla Aragón | `auditar-robustez-semillas-aragon.yml` | retirado | 2 | 2026-09-14 | 1 |
| EXT-07 — C020 1x2 probe | `extremadura-c020-1x2-probe.yml` | retirado | 2 | 2026-09-12 | 1 |
| EXT-08 — C020 2x2 probe | `extremadura-c020-2x2-probe.yml` | retirado | 2 | 2026-09-12 | 1 |
| EXT-11 — C020 fragility | `extremadura-c020-fragility.yml` | retirado | 2 | 2026-09-11 | 1 |
| EXT-13 — C020 topology A-B | `extremadura-c020-topology-ab.yml` | retirado | 2 | 2026-09-12 | 1 |
| EXT-12 — C020 topology move probe | `extremadura-c020-topology-move-probe.yml` | retirado | 2 | 2026-09-12 | 1 |
| EXT-13 — C020 topology polish | `extremadura-c020-topology-polish.yml` | retirado | 2 | 2026-09-12 | 1 |
| EXT-19 — D25 targeted 2x2 relay | `extremadura-d25-targeted-2x2.yml` | retirado | 2 | 2026-09-12 | 1 |
| EXT-04 — Sweep unidades internas M04 | `extremadura-internal-unit-sweep.yml` | retirado | 2 | 2026-09-11 | 1 |
| EXT-03 — Prueba granular M04-M05 | `extremadura-m05-granular-probe.yml` | retirado | 2 | 2026-09-11 | 1 |
| EXT-16 — M50 incoming bundle probe | `extremadura-m50-incoming-bundles.yml` | retirado | 2 | 2026-09-12 | 1 |
| EXT-18 — M50 asymmetric relay bundles | `extremadura-m50-relay-bundles.yml` | retirado | 2 | 2026-09-12 | 1 |
| EXT-17 — M50 relay probe | `extremadura-m50-relay-probe.yml` | retirado | 2 | 2026-09-12 | 1 |
| F1.4 — Extremadura M01-M06 canónico | `f104-extremadura-canonica.yml` | retirado | 2 | 2026-09-12 | 1 |
| Cierre complementario F1 — auditoría, salud y visualización | `f106-cierre-complementario-f1.yml` | retirado | 2 | 2026-09-12 | 1 |
| G10 — Operar lote durable | `g10-operar-lote.yml` | retirado | 2 | 2026-09-12 | 1 |
| R027 — M04 Cataluña y Madrid | `r027-m04-cataluna-madrid.yml` | retirado | 2 | 2026-09-12 | 1 |
| Verify Cloudflare R2 | `r2-test.yml` | retirado | 2 | 2026-11-03 | 1 |
| AND-04 — Andalucía M04-M05 topology polish | `andalucia-m04-m05-polish.yml` | retirado | 1 | 2026-09-12 | 1 |
| AND-03 — Preparación M04 Andalucía | `andalucia-m04-readiness.yml` | retirado | 1 | 2026-09-11 | 1 |
| R022 — Bootstrap España M01-M03 | `bootstrap-espana.yml` | retirado | 1 | 2026-09-12 | 1 |
| 05 Cadena de Publicación | `cadena-publicacion.yml` | retirado | 1 | 2026-11-08 | 1 |
| Extraer composición M06 · todos | `extraer-composicion-m06.yml` | retirado | 1 | 2026-11-07 | 1 |
| EXT-10 — C020 seed sweep | `extremadura-c020-seed-sweep.yml` | retirado | 1 | 2026-09-11 | 1 |
| EXT-14 — C020 topology polish sweep | `extremadura-c020-topology-polish-sweep.yml` | retirado | 1 | 2026-09-11 | 1 |
| EXT-03 — Auditoría conectividad M04 | `extremadura-m04-connectivity-audit.yml` | retirado | 1 | 2026-09-11 | 1 |
| EXT-15 — M50 residual outlier topology | `extremadura-m50-outlier-topology.yml` | retirado | 1 | 2026-09-11 | 1 |
| F1.2b — Persistir evidencia Castilla y León | `f102b-persistir-evidencia-cyl.yml` | retirado | 1 | 2026-09-12 | 1 |
| F1.4b — Persistir evidencia Extremadura | `f104b-persistir-evidencia-extremadura.yml` | retirado | 1 | 2026-09-12 | 1 |
| .github/workflows/g10-ejecutar-tramo-certificado.yml | `g10-ejecutar-tramo-certificado.yml` | retirado | 1 | 2026-09-12 | 1 |
| _Interno — Métricas del proceso | `metricas-proceso.yml` | retirado | 1 | 2026-11-09 | 1 |
| Prueba OpenAI | `prueba-openai.yml` | retirado | 1 | 2026-09-18 | 1 |
| Publicar versión de mapa | `publicar-version-mapa.yml` | retirado | 1 | 2026-11-09 | 1 |
| R023 — Diagnóstico topológico continental | `r023-diagnostico-topologico-continental.yml` | retirado | 1 | 2026-09-12 | 1 |
| R024 — Persistir diagnóstico R023 | `r024-persistir-r023.yml` | retirado | 1 | 2026-09-12 | 1 |
| R025 — Promoción continental M01-M03 | `r025-promocion-continental.yml` | retirado | 1 | 2026-09-12 | 1 |
| R026 — Inventario archipelágico | `r026-inventario-archipielagos.yml` | retirado | 1 | 2026-09-12 | 1 |

Reproducir: `python docs/ESTUDIOS/T585_LIMPIEZA_WORKFLOWS/inventario_ola1.py`.
