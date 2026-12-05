# Autorización de campaña 2026-12-05_semana-autonoma

VERSIÓN: 1.0.0
FECHA: 2026-12-05
ESTADO: PENDIENTE de la frase del propietario en el chat del Operador; vigente hasta 2026-12-12 14:00
CAMBIOS: ficha nueva
MOTIVO: D-286 (modelo de trabajo autónomo por semana)
ANTERIOR: ninguna (fichero nuevo)

- Decisión: D-52 (autorización por campaña) con el modelo autónomo de D-286. Chat del Operador: session_01KQDtFu9x2BwY1fd5PTwrSV.
- Frase literal del propietario (copiada del chat del Operador, entre comillas): «…» (la añade el Operador al recibirla).
- Fecha y hora de la frase (Europe/Madrid): pendiente.
- Caducidad: 2026-12-12 14:00 (Europe/Madrid).
- Gasto semanal al autorizar: lo anota el Operador (tope de D-281).

## Límites
- **Qué se lanza:** cualquier familia del catálogo de workflows (P00 en todos sus modos, P10, P20, P30, P40, P70, P74, P80) para cerrar los temas de la semana: 2, 3, 5, 6, 9, 10, 11, 13 y 15.
- **Elección y territorios:** generales 2023 y 29-11-2026, autonómicas e histórico 2011-2023; cualquier territorio del catálogo.
- **Publica:** sí, en el visor (P40).
- **Tope de coste:** 20.000 min por semana (frase del propietario del 05-12 en el chat del Operador; D-46/D-281). Aviso al 70 % (14.000 min); parada al 90 % (18.000 min).
- **Reintentos:** tras un fallo no transitorio, se arregla en una PR, se fusiona y se reintenta. Hasta 3 intentos por territorio y familia; al tercer fallo se para y se informa.
- **Rollback:** si un cambio fusionado rompe algo, `git revert` de la PR y se reintenta.
- **FUERA:**
  - cambiar los criterios del motor (qué es un mapa válido), la excepción de D-286;
  - P50, publicación académica con DOI;
  - borrar ejecuciones, releases u objetos de R2 fuera de las reglas ya aprobadas.
- **Condición de parada:** la excepción, el tope de gasto, el tercer fallo o la caducidad.

## Ejecutado
| Hora | Territorio | Workflow y modo | Run | Resultado | Ejecuciones/min acumulados | Reintento (n/R) |
|---|---|---|---|---|---|---|

## Cierre
Estado: `EN_CURSO`. Último uso: —.
