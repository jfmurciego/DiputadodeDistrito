# Autorización de campaña 2026-12-08_historico-cinco-epocas

VERSIÓN: 1.0.0
FECHA: 2026-12-09
ESTADO: COMPLETADA salvo las 5 provincias apartadas de 2011-11 (D-158, D-298)
MOTIVO: D-52; el Operador escribe la ficha después de lanzar por la frase del propietario (la ficha semanal D-286 cubría el histórico)

- Decisión: D-52. Chat del Operador: session_01KQDtFu9x2BwY1fd5PTwrSV.
- Frase literal del propietario (08-12): «Autorizo la campaña del histórico de las cinco épocas (2011-11, 2015-12, 2016-06, 2019-04 y 2019-11) para las 52 provincias, sin publicar hasta revisar el resultado».
- Frase posterior (09-12): «Autorizo el run real del histórico 2011-11 de León, Lugo, Orense y Asturias (D-298) cuando T-783 esté en main, sin publicar».
- Caducidad: 2026-12-12 14:00 (la ficha semanal que la cubre).

## Límites
Qué se lanza: P00 histórico por época, ensayo en seco y run real de las provincias lanzables · Elección: generales 2011-11, 2015-12, 2016-06, 2019-04, 2019-11 · Publica: no · Tope: el semanal de D-281 · Reintentos: 3 por territorio y familia · FUERA: cambiar criterios del motor, publicar · Parada: primer fallo.

## Ejecutado
| Hora | Territorio | Workflow y modo | Run | Resultado | Reintento (n/3) |
|---|---|---|---|---|---|
| 08-12 | 2019-11, 52 prov. | P00 real | 48128077444, 48144711177 | FALLO nac01: HUELLA_DISTINTA del Observatorio; TLS del INE | 1/3, 2/3 |
| 08-12 | 2019-11, nac01 | P00 ensayo | 48165837257 | verde | — |
| 08-12 | 2019-11, 52 prov. | P00 real | 48166640465 | 46 verdes; fallan nac12, 14, 27, 32, 49, 50 (KeyError participacion) | — |
| 09-12 | 2019-11, 6 prov. | P00 real | 48195105330 | FALLO nac12: 523 votos perdidos (0,18 % > 0,1 %) | 2/3 |
| 09-12 | 2019-11, nac12 | P00 ensayo | 48197699904, 48215397852 | FAIL; tras T-780, verde (perdidos 0) | — |
| 09-12 | 2019-11, 6 prov. | P00 real | 48215827985 | verde (52/52) | 3/3 |
| 09-12 | 2019-04 | P00 ensayo y real | 48217500817, 48217914128 | verde | — |
| 09-12 | 2016-06 | P00 ensayo y real | 48220407701, 48220867743 | verde | — |
| 09-12 | 2015-12 | P00 ensayo y real | 48223301890, 48223684009 | verde | — |
| 09-12 | 2011-11 | P00 ensayo y real | 48228306936, 48228905122 | verde (47 lanzables) | — |
| 09-12 | 2011-11, 5 apartadas | P00 ensayo | 48235734066, 48236249313, 48236721404, 48237115470, 48237507597 | nac24, 27, 32, 33 verdes (perdidos 0); nac03 falla M04 ENTRADA_MUNICIPIO_NO_CONEXO | — |

## Cierre
Estado: `EN_CURSO` (pendientes el run real de nac24, 27, 32 y 33 con T-783, y nac03). Último uso: 2026-12-09.
