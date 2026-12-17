# Tablero de tareas

Generado por `herramientas/generar_tablero.py` desde `archivo/docs/tareas/` (T-514). No se edita a mano: cambia la ficha y ejecuta `python herramientas/generar_tablero.py --escribir`.

Resumen: PENDIENTE 16 · EN_CURSO 8 · REVISION 6 · RETENIDA 2 · HECHA 10 · CERRADA 4 · total 46

## Abiertas

| Tarea | Estado | Responsable | Criterio | Refs |
|---|---|---|---|---|
| T-309 | RETENIDA | D1 | inventario de los usos de `mismo_territorio(` clasificados por riesgo y un test que impide usos nuevos sin clasificar; el endurecimiento espera a que `LECTURAS_LEGACY` esté a cero un ciclo. | archivo/docs/PLAN_TRIAGE_P2P3_2026-12-16.md; D-229 (sin motor que cambie huellas hasta la regeneración) |
| T-513 | REVISION | D1 | El guion del libro de costes sale con error si un chat de rol pasa de 200.000 tokens usados o de linaje 6; en su resumen semanal, coordinación < 15 %. | #1366; D-160, D-272; informe T-509 apartado 4 |
| T-514 | EN_CURSO | D1 | wc -c del plan < 20.000; un test falla si una tarea abierta no tiene ficha con criterio; la CI falla si el tablero versionado difiere del generado. | D-272; informe T-509 apartado 4 |
| T-517 | PENDIENTE | D1 | ≥ 15 escenarios (3 por rol) y un resultado por agente y modelo posterior al último cambio de reglas. | Informe T-509 apartado 4; tras las dos primeras semanas |
| T-518 | RETENIDA | D1 | 4 tests en `test_t78_rol_herramientas` (hook 1.1.0). | #1096; D-238 |
| T-520 | PENDIENTE | D1 | 200 instancias iguales a la enumeración. | Ventana 5; depende del diagnóstico de nac06, nac17, nac18, nac31 y nac45 (T-519) |
| T-521 | PENDIENTE | D1 | Batería con código 6 sin la variable de entorno; CI con una instancia versionada en óptimo. | Ventana 6; T-561 (HILOS=1) hecho |
| T-522 | PENDIENTE | D1 | Mejora local óptima en ≥ 6 de 7 territorios y ráfagas en ≥ 2 de 3, nunca peor que la base. | Ventana 5; T-562 (#1068) hecha |
| T-523 | PENDIENTE | D1 | Cota ≤ óptimo en 4 territorios; certificado de Sevilla con un segundo resolutor. | Informe T-509 apartado 4; D-92 |
| T-524 | PENDIENTE | D1 | Tabla de tamaños de los 9 contratos; nac38 deja de dar «no aplica». | Depende de T-520 |
| T-525 | PENDIENTE | D1 | Segunda competición de nac41 en ≤ 40 s con la misma huella; grafo leído ≤ 2 veces. | Depende de T-520 |
| T-526 | PENDIENTE | D1 | Tablas de 3 filas en 4 territorios y distritos fuera de tolerancia con la población de 4 años antes. | Informe T-509 apartado 4 |
| T-532 | PENDIENTE | D1 | Todo sha256 responde en `publicado/<sha256>`; paquete de fuentes por DOI. | D-271, D-188, D-146; T-678 (sandbox) hecho |
| T-535 | REVISION | D1 | Test del caso 26-11 falla antes de desplegar; el log imprime la versión servida; existe «volver a la anterior». | P40 1.9.0 (T-582, D-232) |
| T-539 | PENDIENTE | D1 | Entorno ≤ 25 % del run (hoy 56–57 %); misma composición en 3 territorios. | Ventana 7; T-697 y T-704B |
| T-540 | PENDIENTE | D1 | Tramo P20 ≤ 12 minutos (hoy 35,0); 0 runs lanzados por el bot; reloj ≤ 30 minutos por territorio (hoy unos 90). | D-143 reabierta; espera #1360 y la PR-1 de B |
| T-541 | PENDIENTE | D1 | Relanzar sin cambios ejecuta 0 etapas; un byte de M02 invalida de M02 en adelante. | T-541a (`reanudacion.py`) hecha, D-262 |
| T-542 | PENDIENTE | D1 | ≤ 2 commits de robot por campaña; ≤ 3 ficheros de evidencia por territorio. | Medida en `2026-12-05_claude-d1-medidas-t547-t542-t539` |
| T-543 | REVISION | D1 | Documento de diseño con tres apartados (etapas, migración en sombra, fecha de retirada de la ruta vieja); el revisor independiente lo da por conforme; git diff --stat de la PR no toca .github/. | #1364; D-143 |
| T-546 | EN_CURSO | D1 | Árbol < 600 MB (hoy 817); copias exactas < 50 MB (hoy 244); cada fichero retirado, en un índice con sha256. | #1363; D-272 |
| T-547 | REVISION | D1 | PR solo de `docs/` < 3 min; −30 % de minutos por PR fusionada. | P90 1.6.0 (T-583, D-232) |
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

T-203, T-205, T-208, T-226, T-227, T-235, T-242, T-248, T-251, T-258, T-259, T-260, T-269, T-545
