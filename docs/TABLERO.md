# Tablero de tareas

Generado por `motor/herramientas/generar_tablero.py` desde `docs/tareas/` (T-514). No se edita a mano: cambia la ficha y ejecuta `python motor/herramientas/generar_tablero.py --escribir`.

Resumen: PENDIENTE 2 · EN_CURSO 3 · REVISION 2 · total 7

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

## Cerradas

Ninguna.
