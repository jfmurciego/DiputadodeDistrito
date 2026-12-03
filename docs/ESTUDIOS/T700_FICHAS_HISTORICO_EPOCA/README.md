# T-700 · Fichas del histórico por época

VERSIÓN: 1.0.0 · FECHA: 2026-12-03 · ESTADO: informe · ANTERIOR: ninguna (fichero nuevo)
MOTIVO: T-700, fichas del histórico por época para cuando el propietario suba el Censo 2011 (sustituyen a la PR #842, cerrada por antigua). Solo documentación; todo sale de ficheros de `main` con sha256.

Una ficha por elección general anterior a 2023, con época, fuente oficial (URL y sha256), estado en el espejo o en R2 y qué falta para generar. Se rehacen desde `main` (la PR #842 se cerró por antigua) y no son fichas de autorización D-52.

Antecedentes: `docs/ESTUDIOS/T599a_FUENTES_HISTORICO_R2/INVENTARIO_Y_GUIA.md` (estado de R2 según el listado del Operador, run 46858707193, 02-12), `docs/ESTUDIOS/T365_HISTORICO_POR_EPOCA/`, `docs/ESTUDIOS/T691_ESPEJO_CENSO2011/` (guiones del espejo del Censo 2011, #1260), `orchestracion/fuentes_r2.json` y los contratos `configuracion/historico_epoca/`.

| Elección | Seccionado | Provincias LISTA | No LISTA | Bloqueo de fuentes | Ficha |
|---|---|---|---|---|---|
| 2011-11 | 2012 | 47 | 5 | Censo 2011 por sección y cartografía (R2) | `FICHA_2011-11.md` |
| 2015-12 | 2015 | 27 | 25 | Censo 2011 por sección (R2) | `FICHA_2015-12.md` |
| 2016-06 | 2016 | 33 | 19 | Censo 2011 por sección (R2) | `FICHA_2016-06.md` |
| 2019-04 | 2019 | 35 | 17 | Censo 2011 por sección (R2) | `FICHA_2019-04.md` |
| 2019-11 | 2020 | 46 | 6 | Censo 2011 por sección (R2) | `FICHA_2019-11.md` |

Común a las cinco: el Censo 2011 por sección sigue sin estar en R2 (T-599a §1.1). Hasta que el propietario suba el espejo (T-691) y P76 lo pase a R2, ninguna población de época se puede reconstruir desde la nube. Las piezas del Observatorio constan en el índice como «pendiente de subir» y T-599a no las confirma.
Nota de método: «R2 confirmado» recoge lo que el Operador comunicó el 02-12; este chat no puede leer R2. Los sha256 son los de los contratos y del índice; ninguno es de memoria.
