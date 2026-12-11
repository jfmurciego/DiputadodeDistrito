# Autorización de campaña 2026-12-12_semana-autonoma-2

VERSIÓN: 1.0.0
FECHA: 2026-12-09
ESTADO: autorizada; entra en vigor el 2026-12-12 06:05 (Europe/Madrid) (adelantada por el propietario el 10-12)
MOTIVO: D-52 y D-286 (modelo de trabajo autónomo por semana); sustituye a «semana autónoma» (caduca el 12-12 14:00)

- Decisión: D-52 con el modelo autónomo de D-286. Chat del Operador: session_01KQDtFu9x2BwY1fd5PTwrSV.
- Frase literal del propietario (09-12, chat del Operador): «Autorizo la campaña "semana autónoma 2" desde el 12-12 a las 14:00 hasta el 19-12 a las 14:00 según su ficha: todas las ejecuciones necesarias para los temas de la semana (publicar el histórico, autonómicas, validación de Deslinde, generales del 29-11 y limpieza de R2), con hasta 3 intentos por territorio y familia tras cada arreglo y rollback si algo se rompe. Excluido: cambiar criterios del motor, publicar en el visor o en Zenodo sin mi revisión previa, y borrar en R2 fuera de una lista aprobada por mí».
- Adelanto parcial (11-12 22:47Z, mensaje del propietario citado por la Coordinadora): «avanza con la mitad de las tareas que tenias programadas para manana a las 6, hay cuota aun sobrante». Vale desde ya, dentro de esta ficha y sus límites, solo para la mitad: ensayo y run real de nac03 (2011-11) y T-785 (aut03, aut09, aut14). El resto empieza a las 06:05 del 12-12.
- Ampliación (11-12 22:52Z, mensaje del propietario citado por la Coordinadora): «avanza a todo vapor, con todas las tareas que tenias progrmadas para manana a la 6». El adelanto pasa a ser total, dentro de los mismos límites.
- Caducidad: 2026-12-19 14:00 (Europe/Madrid).
- Adelanto (10-12, chat del Operador sucesor, citado por la Coordinadora): el propietario escribe «adelantala» y la entrada en vigor pasa del 12-12 14:00 al 12-12 06:05. Mismos límites y caducidad. Confirmó también que la autorización vale para el Operador sucesor (este hilo).
- Gasto semanal al autorizar: sin cifra fiable desde la nube (`metricas_proceso.py` agota el tiempo; la API de facturación está cerrada). Último dato medido: 14.085 min (70,4 %) el 05-12. El propietario aporta la cifra de la página de facturación de GitHub.

## Límites
- **Qué se lanza:** las ejecuciones necesarias para los temas de la semana: publicar el histórico, autonómicas, validación de Deslinde, generales del 29-11 y limpieza de R2 (P00 en todos sus modos, P10, P20, P30, P40, P70, P74, P77, P80).
- **Elección y territorios:** cualquier territorio del catálogo, generales y autonómicas, histórico 2011-2023.
- **Publica:** el histórico y lo demás solo tras la revisión previa del propietario (ver FUERA).
- **Tope de coste:** el semanal de D-281 (20.000 min por semana; aviso al 70 %, parada al 90 %), salvo cifra nueva del propietario.
- **Reintentos:** hasta 3 intentos por territorio y familia tras cada arreglo. Rollback (`git revert`) si un cambio fusionado rompe algo.
- **FUERA:** cambiar los criterios del motor; publicar en el visor o en Zenodo sin la revisión previa del propietario; borrar en R2 fuera de una lista aprobada por el propietario.
- **Condición de parada:** un criterio del motor, el tope de gasto, el tercer fallo o la caducidad.

## Ejecutado
| Hora | Territorio | Workflow y modo | Run | Resultado | Ejecuciones/min acumulados | Reintento (n/R) |
|---|---|---|---|---|---|---|
| 11-12 22:48Z | nac03 (2011-11) | P00 Campaña, ensayo en seco, desde el principio, sin publicar | 48892352009 | EN_VUELO | — | 1/3 |

## Cierre
Estado: `PENDIENTE` (entra en vigor el 12-12 06:05). Último uso: —.
