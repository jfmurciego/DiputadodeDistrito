# Tablero de tareas

Generado por `herramientas/generar_tablero.py` desde `archivo/docs/tareas/` (T-514). No se edita a mano: cambia la ficha y ejecuta `python herramientas/generar_tablero.py --escribir`.

Resumen: PENDIENTE 4 · EN_CURSO 8 · REVISION 4 · total 16

## Abiertas

| Tarea | Estado | Responsable | Criterio | Refs |
|---|---|---|---|---|
| T-513 | REVISION | D1 | El guion del libro de costes sale con error si un chat de rol pasa de 200.000 tokens usados o de linaje 6; en su resumen semanal, coordinación < 15 %. | #1366; D-160, D-272; informe T-509 apartado 4 |
| T-514 | EN_CURSO | D1 | wc -c del plan < 20.000; un test falla si una tarea abierta no tiene ficha con criterio; la CI falla si el tablero versionado difiere del generado. | D-272; informe T-509 apartado 4 |
| T-540 | PENDIENTE | D1 | Tramo P20 ≤ 12 minutos (hoy 35,0); 0 runs lanzados por el bot; reloj ≤ 30 minutos por territorio (hoy unos 90). | D-143 reabierta; espera #1360 y la PR-1 de B |
| T-543 | REVISION | D1 | Documento de diseño con tres apartados (etapas, migración en sombra, fecha de retirada de la ruta vieja); el revisor independiente lo da por conforme; git diff --stat de la PR no toca .github/. | #1364; D-143 |
| T-546 | EN_CURSO | D1 | Árbol < 600 MB (hoy 817); copias exactas < 50 MB (hoy 244); cada fichero retirado, en un índice con sha256. | #1363; D-272 |
| T-548 | EN_CURSO | D1 | Aserciones de texto < 10 % (hoy 17,9 %); 0 ficheros de código sin cita ni motivo. | #1089, #1359, #1362 |
| T-549 | PENDIENTE | D1 | Workflows de 12.048 a < 8.000 líneas sin cambiar comportamiento. | Depende de T-543; D-143 |
| T-744 | EN_CURSO | T-744 (Coordinador) | Con catalog_source el plan de la P00 da acreditar=true y pre_m04_accreditation_planned=true, P20 recibe la M03U de la campaña y no sale CAP_PRE_M04_EVIDENCE; los otros modos planifican igual que hoy. Si cambia alguna huella, la P00 rechaza Regenerar antes de lanzar diciendo «usa Desde el principio». | D-282; vía (2) decidida por el Planificador el 07-12 |
| T-747g | EN_CURSO | T-747g (Coordinador) | Tabla de homologación con filas de todas las comunidades y fuentes oficiales con sha256 para aut04, 05, 06, 08, 10, 13, 14, 15 y 16, y aut02/aut07 a oficial; las fuentes caídas quedan anotadas. Ni un byte del motor. | D-291; T-747a-f |
| T-754 | EN_CURSO | relevo T-754 | Paso 2 (#1439): el motor en motor/ con las 687 huellas idénticas a main, cero rojos nuevos, comprobación de blobs y prueba de humo verdes antes de fusionar. | D-295; paso 1 #1437 |
| T-756 | EN_CURSO | T-756 (Coordinador) | El árbol versionado mide menos de 820 MB con lo retirado anotado en el índice de retirados, y t546 se ejecuta en un job con git en la CI. Ni un byte del motor ni de las huellas. | T-546; D-293 |
| T-757 | REVISION | T-757 (Coordinador) | Los cinco contratos de época apuntan a las 52 bases congeladas con su sha original; un test falla si una base cambia; el neto de tamaño del árbol es cero. | D-296; PR #1443 |
| T-758 | EN_CURSO | T-758 (Coordinador) | P77 acepta el run candidato y sella run y sha del mapa; P40 de un territorio aut sale con rc distinto de 0 sin tocar R2 ni el visor si no hay votos de ese run y ese sha; la resolución del territorio de un run falla cerrada. | D-292 |
| T-759 | PENDIENTE | sin asignar (tras T-756) | El control de gasto semanal lee los minutos y el coste de la facturación real de GitHub y avisa a 14.000 y para a 18.000 minutos, con test sobre una respuesta grabada. | D-46; ficha semanal |
| T-760 | PENDIENTE | sin asignar (tras T-756) | Lista de los objetos de R2 sin cita viva (31,2 GB) con su tamaño y la orden de borrado preparada; no se borra nada sin la puerta irreversible y la frase del propietario. | D-290 |
| T-761 | REVISION | Planificador | El plan recoge las decisiones D-287 a D-296 y las tareas abiertas el 07-12 con su ficha; GovernanceHeaders, guardián y t514 en verde. | PR #1444 |

## Cerradas

Ninguna.
