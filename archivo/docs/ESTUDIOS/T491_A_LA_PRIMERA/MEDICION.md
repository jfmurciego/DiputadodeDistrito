# T-491 · A la primera: medición y propuesta

Medición hecha con `herramientas/medir_fallos_repetidos.py` (API REST de Actions; territorio por la evidencia de la 00 o
por `TERRITORY:` de «Planificar»; una sola causa primaria por run, la del primer job que falla). Datos: 00 (`p00-campana.yml`
y `ejecucion-completa-proyecto.yml`), P10, P20, P30, P40 y el Gestor. Para repetirla: `python herramientas/medir_fallos_repetidos.py --desde AAAA-MM-DD`.

## Qué pasa hoy

- Del 1 al 29-11 fallaron 121 de 1.001 runs terminales: 15,2 % de los minutos y 70,7 % de territorios a la primera (53 de 75; metas: 10 % y 90 %).
- Desde el 16-11 las metas ya se cumplen (8,7 % de minutos; 36 de 37 territorios a la primera), con muestra pequeña. La pérdida fuerte fue la primera quincena.
- Tres causas suman el 65 % de los minutos perdidos y casi todas dejaron de aparecer: certificación bloqueada en la 02 (27 runs, 1.001 min, último 8-11),
  push rechazado del estado operativo (12 runs, 701 min, último 16-11) y par de fuentes fallido (9 runs, 583 min, último 15-11).
- Lo repetido de verdad: nac07 y nac11 fallaron 7 veces cada uno por certificación bloqueada, y **Congreso 6 veces, 5 de ellas relanzado con el mismo `main`** (también 2 y 2 en persistencia y planificación): 9 relanzamientos sin que cambiara nada.
- Lo que sigue apareciendo (desde el 16-11) son fallos de precondición que se ven en segundos: P10 «ESPEJO_ES_HTML» (la URL devuelve una web, no el fichero; 23-11), P30 «no existe producto territorial certificado para nac04» (29-11), P40 `INFORME_SHA256_DISTINTO` y `ID_FUERA_DE_RANGO` de la doble vuelta (26 y 19-11), y fallos del despliegue de Pages (24-11).

## Propuesta (diseño; no se toca ningún workflow ni motor aquí)

1. **Puerta de relanzamiento** (en «Planificar», segundos). Si el último run fallido del mismo territorio y modo tuvo causa primaria X y el HEAD no ha cambiado, parar con la causa y pedir orden expresa. Lo ve el Operador antes de gastar la hora. Criterio: con la herramienta, 14 días después, relanzamientos con la misma causa y el mismo HEAD = 0 (hoy 9, todos en Congreso).
2. **Comprobaciones previas por causa que reincida**, no un paquete único: (a) P30: existencia del producto territorial certificado antes de arrancar (exit 44); (b) P10: el espejo no es HTML antes de descargar; (c) P40: validar informe de la doble vuelta y rango de ids en `pruebas`, no en la publicación. Criterio por causa: pasa de minutos a segundos en el run (se ve en `fin - inicio` del job).
3. **Estado operativo**: sin repetición desde el 16-11; no se actúa salvo que reaparezca (si reaparece, el push debe reintentar sobre `main` actualizado y no dejar rojo un run con el producto ya hecho).
4. **Tablero**: la propia herramienta, a petición del Coordinador (sin programar vigilantes).

No cubierto: pruebas que solo ejecutan lo que un cambio toca (CI de PR, no ejecuciones) y la pérdida de datos de `herramientas/metricas_proceso.py`: no diagnosticada.

Limitaciones: 11 runs de la 00 sin territorio identificado; los nombres «Congreso», «01», «06» de «Planificar» son campañas, no un territorio; el HEAD igual es cota inferior de «nada cambió».

## Fallos repetidos de las ejecuciones desde 2026-11-01 (T-491)

- Runs terminales: 1001; fallidos: 121.
- Minutos en runs fallidos: 3537 de 23226 (15.2 %). Meta: menos del 10 %.
- Territorios con 00 identificada: 83; con éxito: 75; a la primera: 53 (70.7 %). Meta: 90 %.
- Runs de la 00 sin territorio identificado: 11.

### Causa primaria por minutos

Un run cuenta una sola vez, por el primer job que falla; «Derivados» son los jobs que caen después en el mismo run.

| Causa | Runs | Minutos | Territorios | Derivados | Último | Run de ejemplo |
|---|---|---|---|---|---|---|
| `certificacion_territorial_bloqueada` | 27 | 1001 | 9 | 11 | 2026-11-08 | 42522378370 |
| `estado_operativo_push_rechazado` | 12 | 701 | 11 | 0 | 2026-11-16 | 43792098960 |
| `par_activacion_fallida` | 9 | 583 | 8 | 0 | 2026-11-15 | 43750427977 |
| `fam_gestor_e2e` | 10 | 228 | 0 | 0 | 2026-11-15 | 43712111747 |
| `sin_clasificar` | 11 | 168 | 7 | 4 | 2026-11-11 | 43011608060 |
| `fam_04_electoral` | 5 | 162 | 5 | 0 | 2026-11-08 | 42497104110 |
| `fam_puerta_habilitacion` | 8 | 141 | 7 | 0 | 2026-11-15 | 43694989383 |
| `fam_persistencia_registro` | 6 | 132 | 1 | 12 | 2026-11-23 | 41327500079 |
| `zip_secciones_no_coinciden` | 3 | 103 | 3 | 0 | 2026-11-08 | 42490329631 |
| `producto_territorial_no_registrado` | 2 | 84 | 2 | 1 | 2026-11-16 | 43786490819 |
| `fam_puerta_validacion` | 5 | 52 | 4 | 1 | 2026-11-19 | 44609048607 |
| `artefacto_no_disponible` | 1 | 40 | 1 | 0 | 2026-11-07 | 42409764232 |
| `ruleset_rechaza_robot` | 1 | 35 | 1 | 2 | 2026-11-08 | 42463443610 |
| `poblacion_bajo_limite` | 4 | 32 | 1 | 0 | 2026-11-02 | 41429872062 |
| `pages_despliegue` | 2 | 25 | 0 | 0 | 2026-11-24 | 45386438657 |
| `id_fuera_de_rango` | 1 | 16 | 0 | 0 | 2026-11-19 | 44615106125 |
| `informe_sha256_distinto` | 1 | 15 | 0 | 0 | 2026-11-26 | 45873075949 |
| `fam_planificar` | 10 | 14 | 4 | 0 | 2026-11-10 | 42737598841 |
| `espejo_es_html` | 2 | 2 | 0 | 0 | 2026-11-23 | 45170670366 |
| `producto_territorial_ausente` | 1 | 2 | 0 | 0 | 2026-11-29 | 46277444492 |

### Misma causa primaria repetida en un territorio

«Mismo HEAD»: relanzados sin que `main` cambiase entre un fallo y el siguiente.

| Territorio | Causa | Veces | Mismo HEAD |
|---|---|---|---|
| nac07 | `certificacion_territorial_bloqueada` | 7 | 0 |
| nac11 | `certificacion_territorial_bloqueada` | 7 | 0 |
| Congreso | `certificacion_territorial_bloqueada` | 6 | 5 |
| Congreso | `fam_persistencia_registro` | 5 | 2 |
| Congreso | `fam_planificar` | 5 | 2 |
| nac35 | `poblacion_bajo_limite` | 4 | 0 |
| 01 | `fam_planificar` | 2 | 0 |
| 06 | `fam_planificar` | 2 | 0 |
| aut11 | `fam_puerta_habilitacion` | 2 | 0 |
| aut12 | `par_activacion_fallida` | 2 | 0 |
| nac01 | `sin_clasificar` | 2 | 0 |
| nac08 | `certificacion_territorial_bloqueada` | 2 | 0 |
| nac38 | `estado_operativo_push_rechazado` | 2 | 0 |

## Solo desde el 16-11 (T-491)

- Runs terminales: 271; fallidos: 13.
- Minutos en runs fallidos: 287 de 3299 (8.7 %). Meta: menos del 10 %.
- Territorios con 00 identificada: 37; con éxito: 37; a la primera: 36 (97.3 %). Meta: 90 %.
- Runs de la 00 sin territorio identificado: 11.

### Causa primaria por minutos

Un run cuenta una sola vez, por el primer job que falla; «Derivados» son los jobs que caen después en el mismo run.

| Causa | Runs | Minutos | Territorios | Derivados | Último | Run de ejemplo |
|---|---|---|---|---|---|---|
| `estado_operativo_push_rechazado` | 3 | 127 | 3 | 0 | 2026-11-16 | 43792098960 |
| `producto_territorial_no_registrado` | 1 | 63 | 1 | 0 | 2026-11-16 | 43786490819 |
| `fam_puerta_validacion` | 1 | 32 | 0 | 1 | 2026-11-19 | 44609048607 |
| `pages_despliegue` | 2 | 25 | 0 | 0 | 2026-11-24 | 45386438657 |
| `id_fuera_de_rango` | 1 | 16 | 0 | 0 | 2026-11-19 | 44615106125 |
| `informe_sha256_distinto` | 1 | 15 | 0 | 0 | 2026-11-26 | 45873075949 |
| `fam_persistencia_registro` | 1 | 5 | 0 | 1 | 2026-11-23 | 45141473922 |
| `espejo_es_html` | 2 | 2 | 0 | 0 | 2026-11-23 | 45170670366 |
| `producto_territorial_ausente` | 1 | 2 | 0 | 0 | 2026-11-29 | 46277444492 |

### Misma causa primaria repetida en un territorio

«Mismo HEAD»: relanzados sin que `main` cambiase entre un fallo y el siguiente.

| Territorio | Causa | Veces | Mismo HEAD |
|---|---|---|---|
