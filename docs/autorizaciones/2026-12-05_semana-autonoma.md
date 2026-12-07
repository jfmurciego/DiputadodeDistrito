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
| 05-12 | aut03 | P00 3/3 | 47542153579 | verde (tras T-739, #1381) | — | 3/3 |
| 05-12 | aut03 | P40 real | 47548993712, 47555566252 | 1.º INFORME_SHA256_DISTINTO (pin, #1386); 2.º verde | — | 2/3 |
| 05-12 | aut02, aut07, aut12 | P00 «Desde el principio» | 47557396352 | verde (el 47552418059 falló por CAP_PRE_M04_EVIDENCE; aut17 por PRODUCTO_AUSENTE, T-743) | — | 2.º |
| 05-12 | 19 aut | P75 | 47576125121, 47595174772 | 17/19 (T-749); 18/19 con pin definitivo (#1406) | — | — |
| 05-12 | aut03 | P72 | 47576552416 | nada que recuperar | — | — |
| 05-12 | época ensayo | P00 `nacNN_h2019_11` | 47591188393 | FALLO curl SSL en INE; a la espera de #1404/#1405 | — | 1 |
| 06-12 | aut18, aut19 | P00, P80 y P40 | 47598808416, 47604020908, 47604168866 | verde; publicadas | — | — |
| 06-12 | aut02, aut07, aut12 | P40 real (D-289) | 47629254264 | verde; mapas nuevos publicados | — | — |

Frase del propietario (05-12, chat del Operador): «Autorizo la campaña "semana autónoma" hasta el 12-12 a las 14:00 según su ficha: todas las ejecuciones y publicaciones en el visor necesarias para cerrar los temas 2, 3, 5, 6, 9, 10, 11, 13 y 15, con hasta 3 intentos por territorio y familia tras cada arreglo, y rollback si algo se rompe. Queda excluido: cambiar los criterios del motor, Zenodo/DOI y borrar nada». Frase del 06-12 (mismo chat): «Publica los mapas nuevos de aut02, aut07 y aut12 del run 47557396352 (D-289)». Gasto al autorizar: 14.085 min = 70,4 % de 20.000.

## Cierre
Estado: `EN_CURSO`. Último uso: —.
