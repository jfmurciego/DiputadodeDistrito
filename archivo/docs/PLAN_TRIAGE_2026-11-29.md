<!--
PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Triage de las tareas abiertas del plan (29-11)
FECHA: 2026-11-29
ESTADO: anexo del plan 1.0.83. No autoriza lanzar, publicar ni fusionar
CAMBIOS: 1.0.0 — fichero nuevo
MOTIVO: unas 150 filas del plan tenían estados antiguos; el propietario pidió avance claro (29-11)
ANTERIOR: ninguna (fichero nuevo)
-->

# Triage de las tareas abiertas del plan — 29-11

Cada tarea que no figuraba como hecha en `documentacion/PLAN.md` 1.0.82, contrastada con `documentacion/ESTADO.md`, `documentacion/registro/` y el estado real de las PR.
Hecho en solo lectura por una sesión con Sonnet. Límite: la evidencia sale sobre todo del tablero y del registro, no de cada diff; lo dudoso queda como DUDOSA.
Donde este anexo y una fila antigua del plan discrepen, vale este anexo (D-224).

Correcciones del 30-11: T-343 y T-206 figuraban como VIVA y ya estaban hechas en `main` (#813/#816 y #753). Toda tarea VIVA de este anexo se comprueba en `main` antes de abrirla.

Recuento: ESPERA_PROPIETARIO 12, VIVA 63, DUDOSA 8, OBSOLETA 16, HECHA_SIN_ANOTAR 79 (total 178).

## ESPERA_PROPIETARIO (12)

| Tarea | Evidencia | Acción |
|---|---|---|
| T-278 | Borrado de 176 GB de artefactos: frase del propietario al Operador | Frase al Operador |
| T-285 | Frase del propietario al Operador para borrar releases antiguas (D-178) | Frase al Operador |
| T-294 | Código fusionado (#778,#780,#783); D-106: lo despliega el propietario en Cloudflare | Desplegar el Worker contador (guía #780) o confirmar que ya está |
| T-302 | #785 fusionada (índice/lista BORRAR); falta el script de borrado | Propietario ejecuta el borrado (lista BORRAR/CONSERVAR) |
| T-379c | #956 abierta, borrador; ESTADO.md: no antes del 29-11 | Orden de fusión tras la noche electoral |
| T-380 | #849 fusionada; faltan P40 «solo sitio» y borrado de 3 Releases (frase) | Frase al Operador |
| T-420 | #926 y #935 fusionadas; falta el listado de R2 del Operador | Frase al Operador (P70) |
| T-461 | #1021/#1022 fusionadas; parte 2 tras P10 descubrir de capitalidad-partidos-judiciales (ESTADO.md 26-11) | Frase al Operador para P10 descubrir |
| T-462 | #1023 fusionada; P10 imágenes rechazada por tiempo (arreglo #1036); parte 2 tras nuevo run | Frase al Operador para P10 imágenes |
| T-527 | #1053 fusionada 29-11; el empuje de la referencia lo hace el Operador con frase | Frase al Operador |
| T-528 | #1054 fusionada (solo diseño); espera la aprobación del propietario | Aprobar el diseño |
| T-551 | Ajustes de GitHub: los hace el propietario | Propietario aplica ajustes |

## VIVA (63)

| Tarea | Evidencia | Acción |
|---|---|---|
| T-194b | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-226 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-227 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-231 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-234 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-238 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-242 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-253 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-269 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-289 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-309 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-313 | Ventana tras el 29-11 (D-166/D-104) | Programar tras la noche |
| T-316 | Ventana tras el 29-11 (D-166/D-104) | Programar tras la noche |
| T-318 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-320 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-326 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-337 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-343 | Registro: sin_homologar 2011 51/52; sin commit | Implementar mapa espejo→sigla BOE |
| T-347 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-381 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-413 | #905 y #910 fusionadas; resto sin publicar | Terminar V3 doble vuelta |
| T-421 | Bloques propuestos y aprobados; faltan datos de 4 comunidades | Continuar |
| T-424 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-430 | Varias PR fusionadas (#990…); falta retirar Pages (D-194) | Terminar corte de Pages a R2 |
| T-482 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-491 | Pendiente en el plan, sin commit ni PR que la cumpla | Mantener |
| T-513 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-514 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-516 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-517 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-518 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-520 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-521 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-522 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-523 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-524 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-525 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-526 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-531 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-532 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-533 | D-217 bloque 4, sin commit | Hacer en su ventana |
| T-534 | D-217 bloque 4, sin commit | Hacer en su ventana |
| T-535 | D-217 bloque 4, sin commit | Hacer en su ventana |
| T-538 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-539 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-540 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-541 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-542 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-543 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-545 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-546 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-547 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-548 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-549 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-550 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-552 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-553 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-554 | D-217 (28-11): pendiente en su ventana, sin commit | Mantener por ventanas |
| T-556 | Sin commit; CI de publicación tras la regeneración | Diseño y arreglo |
| T-561 | #1059 (diseño) fusionada; implementación pendiente (D-222) | Implementar HILOS=1/MODELO 1.1.0 y regenerar |
| T-562 | Depende de T-561 (D-221, #1049) | Tras T-561 |
| T-90 | Pasos 1-2 hechos (RD 806/2026, escanos_oficiales_congreso_2026.csv, elecciones_generales_2026.yaml); pasos 3-4 esperan el ZIP de Interior | Subir ZIP 2026 por mesa a un release y probar 03 + M07/M08 (ver Parte 2) |
| T-92 | Sin M08 2026; depende del ZIP de Interior y de T-90 3-4 | Tras T-90: paso A de las 52 y publicar con frase |

## DUDOSA (8)

| Tarea | Evidencia | Acción |
|---|---|---|
| T-111 | Mapa de 350 con escaños 2026; sin registro propio | Confirmar |
| T-260 | Condicional («solo si cambia alguna selección»); sin medida | Confirmar si se midió |
| T-284 | Textos a Zenodo/Software Heritage: sin evidencia de redacción ni envío; D-196 cambia el contexto | Decidir si sigue |
| T-288 | Corte 5.0.0 «al final»; no consta si sigue siendo el plan | Confirmar |
| T-340 | Ficha del paso A del histórico; las fichas por época de T-365 (#842, borrador) pueden sustituirla | Confirmar |
| T-400 | Plan: La Graciosa (35); el registro T-400 es otra cosa (exención 38-G01, #954) | Aclarar alcance |
| T-76 | Poda de R2: podar_r2 #998 y tablero «borrado real lanzado»; sin cierre explícito | Confirmar con el Operador |
| T-94 | Artículo JOSS: el registro T-94 es otra tarea; sin evidencia | Confirmar |

## OBSOLETA (16)

| Tarea | Evidencia | Acción |
|---|---|---|
| T-196 | Superada por r4 (71/71, P50 6/6 el 16-11) y por T-286/regeneración posterior al 29-11 | Cerrar |
| T-257 | D-196 (22-11): el repositorio sigue público; deja sin efecto la parte privada de D-91 a D-95 (público nuevo, puente, runner, mover Deslinde) | Cerrar o reformular las que sigan valiendo (p. ej. T-282 esquema JSON) |
| T-273 | D-196 (22-11): el repositorio sigue público; deja sin efecto la parte privada de D-91 a D-95 (público nuevo, puente, runner, mover Deslinde) | Cerrar o reformular las que sigan valiendo (p. ej. T-282 esquema JSON) |
| T-274 | D-196 (22-11): el repositorio sigue público; deja sin efecto la parte privada de D-91 a D-95 (público nuevo, puente, runner, mover Deslinde) | Cerrar o reformular las que sigan valiendo (p. ej. T-282 esquema JSON) |
| T-275 | D-196 (22-11): el repositorio sigue público; deja sin efecto la parte privada de D-91 a D-95 (público nuevo, puente, runner, mover Deslinde) | Cerrar o reformular las que sigan valiendo (p. ej. T-282 esquema JSON) |
| T-276 | D-196 (22-11): el repositorio sigue público; deja sin efecto la parte privada de D-91 a D-95 (público nuevo, puente, runner, mover Deslinde) | Cerrar o reformular las que sigan valiendo (p. ej. T-282 esquema JSON) |
| T-279 | Relevo automático D-160/T-403 (#889) lo sustituye | Cerrar |
| T-282 | D-196 (22-11): el repositorio sigue público; deja sin efecto la parte privada de D-91 a D-95 (público nuevo, puente, runner, mover Deslinde) | Cerrar o reformular las que sigan valiendo (p. ej. T-282 esquema JSON) |
| T-283 | D-196 (22-11): el repositorio sigue público; deja sin efecto la parte privada de D-91 a D-95 (público nuevo, puente, runner, mover Deslinde) | Cerrar o reformular las que sigan valiendo (p. ej. T-282 esquema JSON) |
| T-286 | D-196 (22-11): el repositorio sigue público; deja sin efecto la parte privada de D-91 a D-95 (público nuevo, puente, runner, mover Deslinde) | Cerrar o reformular las que sigan valiendo (p. ej. T-282 esquema JSON) |
| T-287 | D-196 (22-11): el repositorio sigue público; deja sin efecto la parte privada de D-91 a D-95 (público nuevo, puente, runner, mover Deslinde) | Cerrar o reformular las que sigan valiendo (p. ej. T-282 esquema JSON) |
| T-292 | Id «sin uso» según el propio plan | Borrar fila |
| T-359 | «NO NECESARIA (se cura sola)» en el plan | Borrar fila |
| T-79 | Superada: ESTADO.md da 52 nacionales y 19 autonómicas publicadas | Cerrar |
| T-80 | Superada: ESTADO.md da 52 nacionales y 19 autonómicas publicadas | Cerrar |
| T-91 | Ensembles del motor viejo retirados (T-380/D-141, #849) | Cerrar |

## HECHA_SIN_ANOTAR (79)

| Tarea | Evidencia | Acción |
|---|---|---|
| T-07 | Registro 2026-11-07: cierre del chat T-07; autonómicas publicadas (ESTADO.md) | Anotar HECHA |
| T-101 | Entrada de registro 1.0.185 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-102 | Entrada de registro 1.0.194 (49 territorios) | Anotar HECHA (tabla antigua sin columna de estado) |
| T-103 | Entrada de registro 1.0.188 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-104 | Entrada de registro 1.0.192/1.0.193 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-109 | Entrada de registro 1.0.208 (visor v2) | Anotar HECHA (tabla antigua sin columna de estado) |
| T-110 | Entrada de registro 1.0.204 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-112 | Entrada de registro 1.0.205 y motor/configuracion/candidaturas_congreso_2026.csv | Anotar HECHA (tabla antigua sin columna de estado) |
| T-113 | Entrada de registro 1.0.206 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-114 | Entrada de registro 1.0.202 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-115 | Entrada de registro 1.0.211 (M05 7.4.4) | Anotar HECHA (tabla antigua sin columna de estado) |
| T-203 | Catálogo por elección fusionado (#748, relevo 14-11); ESTADO.md lo da hecha | Anotar HECHA |
| T-205 | ESTADO.md fila «hecha» (tareas del motor 10-11) | Anotar HECHA en PLAN |
| T-206 | Texto D-69 fusionado (#753, relevo 14-11 en ESTADO.md) | Anotar HECHA |
| T-208 | Registro: motor/ddd_motor2/produccion.py usa competir_publico «de la batería T-208» | Anotar HECHA |
| T-211 | ESTADO.md fila «hecha» (tareas del motor 10-11) | Anotar HECHA en PLAN |
| T-214 | ESTADO.md fila «hecha» (tareas del motor 10-11); pasos 1-2 y 4 del corte fusionados | Anotar HECHA en PLAN |
| T-215 | ESTADO.md fila «hecha» (tareas del motor 10-11); pasos 1-2 y 4 del corte fusionados | Anotar HECHA en PLAN |
| T-216 | ESTADO.md fila «hecha» (tareas del motor 10-11); pasos 1-2 y 4 del corte fusionados | Anotar HECHA en PLAN |
| T-217 | ESTADO.md fila «hecha» (tareas del motor 10-11) | Anotar HECHA en PLAN |
| T-218 | ESTADO.md fila «hecha» (tareas del motor 10-11) | Anotar HECHA en PLAN |
| T-220 | motor/territorios/ ya con ids nuevos (aut01…); relevo 14-11: renombrado T-220 (#747) | Anotar HECHA |
| T-235 | ESTADO.md: exención K=1 Las Palmas (#736) y esquema excepción D-66 (#733 fusionada 12-11) | Anotar HECHA |
| T-246 | ESTADO.md: comprobación previa del paquete (#728) y puerta 503 (#726) | Anotar HECHA |
| T-248 | #732 fusionada el 12-11 (README 5.0.0-r0) | Anotar HECHA; el README final va con el corte (T-288) |
| T-251 | ESTADO.md: comprobación previa del paquete (#728) y puerta 503 (#726) | Anotar HECHA |
| T-258 | ESTADO.md: un único vigente = el publicado (#734) | Anotar HECHA |
| T-259 | ESTADO.md: esquema de excepción D-66 (#733) | Anotar HECHA |
| T-261 | ESTADO.md fila «hecha»: optimización bit a bit, código muerto, puentes, semilla D-90 (#731, #723, #730) | Anotar HECHA |
| T-262 | ESTADO.md fila «hecha»: optimización bit a bit, código muerto, puentes, semilla D-90 (#731, #723, #730) | Anotar HECHA |
| T-263 | ESTADO.md fila «hecha»: optimización bit a bit, código muerto, puentes, semilla D-90 (#731, #723, #730) | Anotar HECHA |
| T-264 | ESTADO.md fila «hecha»: optimización bit a bit, código muerto, puentes, semilla D-90 (#731, #723, #730) | Anotar HECHA |
| T-265 | ESTADO.md fila «hecha»: optimización bit a bit, código muerto, puentes, semilla D-90 (#731, #723, #730) | Anotar HECHA |
| T-271 | Relevo 14-11 en ESTADO.md: T-271 fusionada (#742) | Anotar HECHA |
| T-280 | Relevo 14-11/ESTADO.md: licencias fusionadas (#744) | Anotar HECHA |
| T-281 | Commit e4f305a50 y plan 1.0.76; fila T-281 HECHA en plan l.604 (#995) | Borrar fila duplicada vieja |
| T-290 | Plan D-91 a D-95 fusionado; el plan va por 1.0.82 | Anotar HECHA |
| T-314 | Plan: respuesta de lectura de código en #788 (closed 2026-11-14T20:45:34Z) | Anotar |
| T-315 | OSM declarado en #783 (fusionada 14-11); contador #780/#783 fusionados | Anotar código HECHO; ver T-294 despliegue |
| T-322 | Registro 1.0.424 2026-11-14: aut11/aut12 a raíz congelada (continuación #793) | Anotar HECHA |
| T-323 | Commit fc1770aff (#797) | Anotar HECHA |
| T-332 | Commit 5c81f7156 (#800): PR fusionada el 16-11 (el plan la da por borrador) | Corregir plan: fusionada |
| T-333 | Commit 3ca25902f (#801) fusionada 16-11; release fuente-ensayo-congreso-2026-11-29 publicado 16-11; sha en contratos | Corregir plan: fusionada y release subido |
| T-338 | #808 fusionada 15-11 | Anotar HECHA |
| T-339 | tests/test_t339_smoke_entrypoints.py y registro 2026-11-15 | Anotar HECHA |
| T-341 | Plan 1.0.49 (#810) y 1.0.55 (#848) fusionados | Anotar HECHA |
| T-382 | Plan 1.0.49 (#810) y 1.0.55 (#848) fusionados | Anotar HECHA |
| T-383 | Commit b08f49327 (#894) | Anotar HECHA |
| T-397c | Commit cb1fa0a2e (#895) | Anotar HECHA |
| T-399 | Commit c417e43c9 (#883 fusionada 17-11) | Anotar HECHA |
| T-402 | Commit 26ba219bb (#886) | Anotar HECHA |
| T-403 | Commit 4f3632e72 (#889) | Anotar HECHA |
| T-405 | Commit a210d89ac (#893) | Anotar HECHA |
| T-41 | Entradas de registro 2026-11-07 (1.0.108, 1.0.110, 1.0.111, 1.0.113, T-46) | Anotar HECHA |
| T-429 | Commit 1545900bf (#949) | Anotar HECHA |
| T-45 | motor/configuracion/resultados_oficiales_congreso_2023.csv (BOE-A-2023-18907) en main | Anotar HECHA |
| T-46 | Entradas de registro 2026-11-07 (1.0.108, 1.0.110, 1.0.111, 1.0.113, T-46) | Anotar HECHA |
| T-47 | Entradas de registro 2026-11-07 (1.0.108, 1.0.110, 1.0.111, 1.0.113, T-46) | Anotar HECHA |
| T-476 | Commit 732350309 (#1045 fusionada 29-11 10:13, sin publicar) | Anotar HECHA |
| T-478 | Commit 1a6d03371 (#1044) | Anotar HECHA |
| T-48 | Entradas de registro 2026-11-07 (1.0.108, 1.0.110, 1.0.111, 1.0.113, T-46) | Anotar HECHA |
| T-49 | Entradas de registro 2026-11-07 (1.0.108, 1.0.110, 1.0.111, 1.0.113, T-46) | Anotar HECHA |
| T-536 | Commit b6627185b (#1058, enlace por distrito) | Anotar HECHA |
| T-563 | Commit 8079e1ebc (#1057) | Anotar HECHA |
| T-71 | Entrada de registro 1.0.158 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-72 | Entrada de registro 1.0.139/#471 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-73 | Entrada de registro 1.0.175 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-74 | Entrada de registro 1.0.141/#473 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-75 | Entrada de registro 1.0.142 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-77 | Entrada de registro 1.0.146 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-78 | Entrada de registro 1.0.152 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-81 | Entrada de registro 1.0.160 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-83 | Entrada de registro 1.0.167/1.0.177 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-84 | Entrada de registro 1.0.190 (visor Nacional) | Anotar HECHA (tabla antigua sin columna de estado) |
| T-85 | Entrada de registro 1.0.164 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-86 | Entrada de registro 1.0.149 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-87 | Entrada de registro 1.0.176 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-88 | Entrada de registro 1.0.150/1.0.155 | Anotar HECHA (tabla antigua sin columna de estado) |
| T-89 | Entrada de registro 1.0.153 | Anotar HECHA (tabla antigua sin columna de estado) |
