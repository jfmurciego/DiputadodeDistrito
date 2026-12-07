<!--
PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Verificación de las tareas abiertas contra el código (30-11)
FECHA: 2026-11-30
ESTADO: anexo del plan 1.0.86. No autoriza lanzar, publicar ni fusionar
CAMBIOS: 1.0.0 — fichero nuevo
MOTIVO: el triage del 29-11 se apoyó en el tablero y falló en 7 de 14 tareas (D-229)
ANTERIOR: archivo/docs/PLAN_TRIAGE_2026-11-29.md (queda como histórico)
-->

# Verificación de las tareas abiertas contra el código — 30-11

Cada tarea VIVA o DUDOSA del triage del 29-11, contrastada con el código, las pruebas y los workflows de `main` a las 07:30Z del 30-11. Hecha en solo lectura con Sonnet.
Sustituye al triage donde discrepen. Varias filas han cambiado después (cierres del 30-11): manda `documentacion/PLAN.md`.
Límites: el criterio de T-550, T-552 y T-554 es privado y no se contrastó; en las tareas de D-217 la base es que no hay rastro de su identificador en `main`.

Recuento: VIVA 31, HECHA 11, ESPERA_PROPIETARIO 11, EN_CURSO 9, HECHA_EN_PARTE 7, NO_SE 3, ESPERA_LANZAMIENTO 2, OBSOLETA 1 (total 75).

## VIVA (31)

| Tarea | Evidencia | Falta |
|---|---|---|
| T-194b | Sin tests ni fixtures con datos reales de Melilla/Soria (solo tests/fixtures/raiz_congelada...), sin commit | Medir si caben en ≤2 MB y ≤60 s y anadir un test de CI con Soria o Melilla |
| T-226 | Sin 'incremental' en motor/modulos/01, solo ESTADO.md:33 «cola» | Plan de cachés y decodificacion incremental en motor/modulos/01 con Toledo (cambia M01, huellas) |
| T-227 | Sin evidencia en el codigo (solo menciones en docs) | Diagnostico en local de Madrid (resto de Leganes aislado) y Malaga 2025 |
| T-231 | generar_estado_operativo.py sin tratamiento de muchas ejecuciones a la vez | Reproducir el caso con varias 00 simultaneas y fijar el comportamiento del dashboard |
| T-238 | publicacion_visor_<run>.json solo lo escribe p40-publicacion.yml y lo prueba tests/test_t237_publicacion_lotes.py, ningun informe de la 00 lo lee | Hacer que el informe de la 00 lea publicacion_visor_<run>.json del lote (con la proxima PR del informe) |
| T-242 | Huellas 057a38a7... (archivo/docs/AUDITORIAS/CIERRE_FUENTES_20261011) y 253f7c0d... (documentacion/ARQUITECTURA/corte_5_0_0/catalogo_procedencia.json:61) de Andalucia sin explicacion | Comparar ambas en solo lectura. Baja prioridad, quiza superada por regeneraciones posteriores |
| T-269 | motor/paquetes/deslinde/src/deslinde/excepcion_d66.py:34 PENDIENTE «el nucleo aun no la aplica: T-269», validar() falla si el contrato declara una excepcion | Condicional: solo si aparece un territorio infactible, con su prueba. Hoy no hay disparador conocido |
| T-309 | Quedan 89 usos de mismo_territorio( fuera de legacy y tests (motor/ddd_core/congreso_contract.py:289, electoral_contract.py:621, territory_contract.py:115,151, motor/herramientas/*), motor/ddd_core/territorio_ids.py:167 acepta ids legacy | Inventario de usos que deben pasar a igualdad estricta, empezando por los contratos de ddd_core, con tests. Toca ddd_core (huellas) |
| T-313 | archivo/docs/ESTUDIOS/T313_MIGRACION_FASES/DISENO.md (#898, D-166), motor/modulos/01..08 siguen con nombre M0x. T-379 PR 3 (#1084) abierta | PR 1 del diseno: tabla de alias + resolvedor + lectores con alias (visor, registro de publicaciones, selector de checkpoint, archivo_r2) sin cambiar comportamiento. Antes, T-379 PR 3 en main. Invalida huellas: despues de regenerar |
| T-347 | secciones_censales (kind ogc_features, datos/fuentes/catalogo_oficial.yaml:29) no figura entre las 651 fuentes de motor/orchestracion/fuentes_r2.json, el P10 la descarga del geoserver del INE | Copiar las secciones a R2 con sha256, comparar en P10 y parar si cambian CUSEC o geometria (amplia D-112/D-117) |
| T-381 | Solo existe seleccionar_checkpoint_productivo.py con rechazo por M05 incompatible, nada de deteccion de puntos de control incompatibles con el contrato vigente | Diseno al detalle para el propietario (D-216) antes de implementar. T-377 ya esta (#880) |
| T-514 | documentacion/PLAN.md pesa 210.374 bytes (criterio <20.000), sin fichas ni test de ficha con criterio | Decision del formato de fichas, test de CI y generador del tablero |
| T-516 | Sin referencias en main. Las skills lanzar-00 y lanzar-campana existen pero sin guion que devuelva codigo 2/3 | Guion que salga 2 con ficha caducada o fuera de ficha, 3 con run en curso y que imprima el envio sin enviarlo |
| T-517 | Sin referencias en main | Minimo 15 escenarios (3 por rol) y resultados por agente y modelo, con test de CI |
| T-518 | Existe .claude/hooks/rol_herramientas.py y tests/test_t78_rol_herramientas.py (solo-lectura y operador sin edicion), «sin rol: deja pasar», no hay rol planificador ni bloqueo de lanzar sin rol | Cuatro tests nuevos: lanzar sin rol operador -> 2, con -> 0, editar documentacion/PLAN.md sin rol planificador -> 2, con -> 0 |
| T-520 | Sin referencias en main (tests de 200 instancias contra enumeracion no existen). Depende de T-519 (rama t519-repeticion-exacto sin PR, falta diagnostico de nac06, nac17, nac18, nac31, nac45) | Diagnostico de los 5 sin solucion y test de 200 instancias (50 con diferencias <1 m). Motor, cambia huellas |
| T-521 | Sin referencias en main. T-561 (HILOS=1) en curso lo acerca | Orden de la bateria que salga con codigo 6 sin la variable y CI que resuelva una instancia versionada en optimo |
| T-522 | Sin referencias en main (existe archivo/docs/ESTUDIOS/T559_DISENO_MEJORA_LOCAL/DISENO.md, T-562 PR #1068 en curso) | Estudio: mejora local optima en ≥6 de 7 y rafagas en ≥2 de 3, nunca peor que la linea base |
| T-523 | Sin referencias en main | Cota ≤ optimo demostrado en 4 territorios y certificado de Sevilla con segundo resolutor. Estudio interno mientras D-92 no cambie |
| T-524 | motor/paquetes/deslinde/src/deslinde/exacto.py: TAMANO_MAX 2.000 atomos×K, no hay modo por circunscripcion | Tabla de tamanos de los 9 contratos y exacto por circunscripcion (nac38 deja de dar «no aplica»). Motor, depende de T-520 |
| T-525 | Sin referencias en main | Certificados guardados: segunda competicion de nac41 ≤40 s con la misma huella y grafo leido ≤2 veces. Motor |
| T-526 | Sin referencias en main | Tablas de 3 filas por territorio en 4 territorios y distritos fuera de tolerancia con poblacion de 4 anos antes. Estudio interno |
| T-539 | Sin referencias en main. Depende de T-538 (codigo hecho, fichero sin regenerar) | Imagen construida una vez: entorno ≤25 % del run (hoy 56-57 %), misma composicion en 3 territorios |
| T-541 | Sin referencias en main | Reanudar por clave y huella unica: relanzar sin cambios ejecuta 0 etapas, cambiar un byte de M02 invalida de M02 en adelante. Depende de T-539 |
| T-542 | Sin referencias en main. Depende de T-379 (PR 3, 3b y 3c abiertas: #1084 #1085 #1088) | ≤2 commits de robot por campana y ≤3 ficheros de evidencia por territorio |
| T-546 | Sin referencias salvo T-544 (#1051 hecha), legacy/ tiene 2.748 ficheros, tamano del arbol no medido aqui | Arbol <600 MB, copias exactas <50 MB, indice con sha256 por fichero retirado |
| T-549 | Sin referencias en main. Depende de T-543 | Workflows de 11.193 a <8.000 lineas sin cambiar comportamiento |
| T-550 | Sin referencias en main (existe .github/CODEOWNERS, CI sin criterio en main). Criterio en el resumen privado | Pedir el resumen privado para el criterio. Gobierno de fusiones en CI |
| T-552 | Sin referencias en main. Depende de T-550. Criterio privado | Custodia de llaves (CI y publicacion) |
| T-111 | Sin contrato ni campana congreso_350_2026, solo la fila del plan y los runs antiguos datos/*/runs/congreso350_*. motor/configuracion/escanos_oficiales_congreso_2026.csv: Madrid 38 (2023: 37). D-27/D-76: el mapa de 350 nunca se publica y la 00 rechaza congreso350_* | Aclarar si sigue interesando (el mapa de 350 no se publica), si si: contrato de Cadiz K=8 y Madrid K=38 en una PR |
| T-288 | README.md rev. 5.0.0-r3 es BORRADOR para el corte 5.0.0, sin etiqueta 5.0.0 (tags: fuente-*, mapas-v1.0.0, mapa-congreso_huesca-v1.0.0) | Todo al final: fijar README definitivo y etiqueta 5.0.0 con el propietario |

## HECHA (11)

| Tarea | Evidencia | Falta |
|---|---|---|
| T-234 | motor2 por defecto en ejecucion-completa-proyecto.yml:80 y :292, registro 1.0.375 (documentacion/registro/2026-11-11_claude-t234-relevo-motor2.md, ruta m05 retirada con warning) | Nota: el registro dice que nada se renombra (M04/M05 siguen en motor/modulos/), si «canonico a legacy» significa moverlos, no se hizo. ESTADO.md la da aun por aparcada (#716) |
| T-318 | datos/resultados/historico/{201111,201512,201606,201904,201911}: 52 *_partidos.csv cada uno, T-328 tablas ano->2023, T-329 #799, T-389 #865, fichas documentacion/autorizaciones/2026-11-14_historico-paso-a-49x6.md. El plan era un paso previo ya superado por la ejecucion | Cerrar la fila |
| T-326 | tests/test_catalogo_procedencia.py:134 test_versionado_coincide_en_raiz_congelada y :138 skipIf DDD_EN_PR, comparacion con el vivo en job «Estado vivo» (p90-automatico.yml:696), registro 1.0.427 |  |
| T-337 | motor/herramientas/preflight_preparacion_fuente.py:125-130 (1.0.1 T-349 #818): solo prefijo canonico exacto, alias -> ID_NO_CANONICO. mismo_territorio solo queda en la rama de procedencia historica (l.184) |  |
| T-343 | dado por el solicitante |  |
| T-405 | dado por el solicitante |  |
| T-413 | dado por el solicitante |  |
| T-482 | archivo/docs/ESTUDIOS/T482_BUSCA_TU_DISTRITO/DISENO.md y medir_callejero.py (#1074). La fila pide solo el diseno | Implementar exige licencia del callejero INE y verdad externa (abiertos) y aprobacion del propietario |
| T-206 | dado por el solicitante |  |
| T-340 | documentacion/registro/2026-11-15_t340-ficha-historico-2023.md y documentacion/autorizaciones/2026-11-14_historico-paso-a-49x6.md con Condicion previa, Mapa y Puerta (D-115) |  |
| T-94 | documentacion/ARTICULO_JOSS/{paper.md,paper.bib,REQUISITOS_Y_PENDIENTES.md}, registro T-94b y T-94c (LICENSE) | Riesgo: LICENSE es ahora PolyForm Strict (T-557 #1046, D-218) y el fichero de requisitos cita OSI (JOSS exige licencia OSI): comprobar antes de enviar, el envio es del propietario |

## ESPERA_PROPIETARIO (11)

| Tarea | Evidencia | Falta |
|---|---|---|
| T-424 | archivo/docs/ESTUDIOS/T424_DATOS_FUENTES/DISENO.md (#950), sin paginas Datos/Fuentes en web/visor/v4. Plan: APARCADA por D-184 | Decision del propietario para reactivarla y aprobar el diseno (8 preguntas). T-531 cubre solo el paquete de datos |
| T-513 | Sin referencias en main. Cambia D-160 (relevo): D-217 dice que no queda aprobado con el «si a todo» | Si expreso del propietario a cambiar D-160. Luego: guion del libro de costes (herramientas libro_costes.py existe, #1041) que falle si un chat pasa de 200.000 tokens o linaje 6 |
| T-532 | Sin referencias en main. Choca con D-188 y D-146 | Si expreso a reabrir D-188 y D-146, luego diseno publicado/<sha256> y paquete de fuentes con DOI |
| T-534 | PR #1079 abierta (no en main), propone no retirar Pages en el corte, cambia D-194 | Revision y decision del propietario sobre D-194, fusion, y que T-533 (#1083) este en main |
| T-535 | PR #1071 abierta (solo diseno, 3 preguntas) | Respuesta a las 3 preguntas, fusion del diseno y despues implementacion en p40 con test del caso 26-11 y modo volver a la anterior |
| T-540 | Sin referencias en main. Reabre D-143 y depende de T-379 (#1084/#1085/#1088 abiertas) | Si expreso a reabrir D-143 y T-379 PR 3 en main |
| T-543 | Sin referencias en main. Reabre D-143 (solo diseno) | Si expreso a reabrir D-143, luego documento de diseno con etapas, migracion en sombra y fecha de retirada |
| T-545 | legacy/ tiene 2.748 ficheros (criterio T-509: <550) y la regla de gobernanza (.claude/rules/gobernanza.md:15) sigue exigiendo copia | Si expreso a cambiar la regla de legacy (choca con D-82 y gobernanza), luego dejar de copiar y retirar lo que nadie cita con indice sha256 |
| T-547 | PR #1080 abierta (solo diseno), revisa D-49 | Decision del propietario sobre D-49, luego implementar CI por niveles |
| T-554 | Sin referencias en main. Criterio en resumen privado. Pide excepciones a D-127 y T-293 | Si expreso a las excepciones, luego implementar (CI) |
| T-556 | PR #1072 abierta (P90 1.5.5). En main p90-automatico.yml solo tiene environment: registro (l.505,570,637,921), publicar_web/pruebas_web/limpiar_pruebas sin entorno publicacion | El propietario elige a o b para pruebas_web (falla con el entorno protegido) y fusion |

## EN_CURSO (9)

| Tarea | Evidencia | Falta |
|---|---|---|
| T-253 | dado por el solicitante |  |
| T-316 | dado por el solicitante |  |
| T-400 | dado por el solicitante |  |
| T-402 | dado por el solicitante |  |
| T-533 | dado por el solicitante |  |
| T-553 | dado por el solicitante |  |
| T-561 | dado por el solicitante |  |
| T-562 | dado por el solicitante |  |
| T-322 | dado por el solicitante |  |

## HECHA_EN_PARTE (7)

| Tarea | Evidencia | Falta |
|---|---|---|
| T-320 | motor/herramientas/almacen_m06_r2.py (archivar/listar/indexar, 51 archivados), motor/herramientas/borrar_almacen_m06.ps1 con -WhatIf, archivo/docs/ESTUDIOS/T302_LISTA_BORRADO_ALMACEN_M06.md | Job de solo lectura nuevo que compruebe en vivo las 51 claves en R2 (no existe) y el borrado, que es del propietario (T-302, D-108) |
| T-421 | dado por el solicitante | Extremadura |
| T-430 | p40-publicacion.yml 1.8.0 job subir_r2 con entorno publicacion (#1042, #957, #973...) sube la web a R2, upload-pages-artifact/deploy-pages siguen en p40-publicacion.yml:715 | R2 recibe credenciales vacias (traspaso del Operador 30-11 pto 3), ensayo del corte (#1083 T-533, #1079 T-534, #1071 T-535 abiertas) y retirar Pages (D-194: T-534 propone no retirarlo, decide el propietario) |
| T-491 | motor/herramientas/medir_fallos_repetidos.py, tests/test_t491..., archivo/docs/ESTUDIOS/T491_A_LA_PRIMERA/MEDICION.md (#1077): 15,2 % de minutos en runs fallidos, 53 de 75 territorios a la primera | La reduccion: puerta de relanzamiento y comprobaciones previas por causa, esperan aprobacion del propietario (diseno) |
| T-531 | motor/herramientas/paquete_datos_abiertos.py (empaquetar/validar), motor/herramientas/pintar_provincia.py, tests/test_t531_paquete_datos_abiertos.py (#1087). En main datos/abiertos/index.html NO tiene application/ld+json ni hay datapackage.json | Ejecutar empaquetar sobre el paquete materializado, publicarlo (JSON-LD en la pagina) y asignar DOI. Es publicacion: frase del propietario |
| T-538 | motor/herramientas/metricas_proceso.py 1.2.0 con motor_por_territorio (#1082), 22 tests. Pero motor/orchestracion/metricas_proceso.json en main sigue con generado=2026-11-09 y sin motor_por_territorio | Que el job semanal de P90 regenere el fichero (proximo lunes 7-12 segun el registro) y comprobar fecha posterior y % motor por territorio |
| T-548 | archivo/docs/ESTUDIOS/T-548_TESTS_Y_CODIGO_SIN_USO_2026-11-30.md y T-548_inventario/ (#1089): 18,6 % aserciones de texto, 104 de 398 ficheros de codigo sin cita | Bajar aserciones de texto a <10 % y 0 ficheros de codigo sin cita ni motivo (criterio T-509): cambios de tests y retiradas |

## NO_SE (3)

| Tarea | Evidencia | Falta |
|---|---|---|
| T-260 | exhaustivo.py:74 elige con metricas(...)['clave'] y naturalidad_clave.py:22 dice que la competicion usa la clave D8, pero no hay medicion registrada ni se ve si exhaustivo usa D8 o A | Mirar motor/paquetes/deslinde/src/deslinde/exhaustivo.py y competicion.py: que funcion de calidad entra en clave, y comparar planes elegidos con A y con D8 en los 25 territorios del exacto |
| T-284 | Sin textos de solicitud en docs/. El plan D-196 (repositorio publico, versiones antiguas Apache-2.0) cambia el contexto, ESTADO.md: DOI 24093968 solo mapa de Huesca | Mirar en Zenodo que contiene hoy el registro del 9-11 y si D-196 vuelve innecesario retirarlo, decidir con el propietario |
| T-76 | Poda ejecutada el 10-11 (archivo/docs/ESTUDIOS/T145_PODA_R2/informes/podado_20261110T110029Z.json), ESTADO.md: «borrado real lanzado», p70 tiene P73 podar. No hay medida del tamano actual de R2 en main | Medir R2 hoy (P70 «P74 listar», inventario de T-530) frente al criterio de 10 GB. Quedan ~2,2 GB y 22 paquetes antiguos para borrar tras el 29-11 (D-178, D-190) |

## ESPERA_LANZAMIENTO (2)

| Tarea | Evidencia | Falta |
|---|---|---|
| T-90 | Pasos 1-2: motor/configuracion/escanos_oficiales_congreso_2026.csv, elecciones_generales_2026.yaml. Paso 4 en local: motor/herramientas/generar_contratos_infoelectoral_2026.py y tests/test_t564 (#1062) con ZIP 2023 disfrazado. gh api releases/tags/fuente-infoelectoral-02202611 da 404 | Subir el ZIP 2026 por mesa de Interior como release fuente-infoelectoral-02202611 y generar los 52 contratos con --escribir, luego probar la 03 real |
| T-92 | Sin M08 2026, depende de T-90 y de la ficha documentacion/autorizaciones/2026-11-29_noche-generales.md (#1069 fusionada, es BORRADOR, condicion previa release 02202611 inexistente) | Release del ZIP, T-533..., frase del propietario al Operador para la 00 por territorio (piloto Soria) y publicar |

## OBSOLETA (1)

| Tarea | Evidencia | Falta |
|---|---|---|
| T-289 | Fila paraguas que lista T-206 y T-203 (HECHAS), T-226, T-227, T-231, T-233, T-238, T-242, T-253, ya con fila propia | Cerrar la fila y dejar las hijas |
