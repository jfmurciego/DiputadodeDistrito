# Autorización de campaña 2026-12-03_52-provincias-cierre

VERSIÓN: 1.1.0
FECHA: 2026-12-03
ESTADO: VIGENTE hasta 2026-12-08 14:00 (renovada el 05-12 por frase del propietario en el chat del Operador; no se hereda)
CAMBIOS: renovada hasta 2026-12-08 14:00; se añade la P40 de Asturias (un intento, tras T-736 en main); se rellena «Ejecutado».
MOTIVO: D-52 y la frase del propietario del 03-12 en el chat del Operador (cerrar las 52 provincias con mapa y resultados).
ANTERIOR: 1.0.0 (506aaf2a, #1296)

- Decisión: D-52 (autorización por campaña). Chat del Operador: session_01KQDtFu9x2BwY1fd5PTwrSV.
- Frase literal del propietario (03-12, copiada del chat): «Autorizo la campaña "52 provincias 2025, cierre" hasta el 05-12 a las 14:00: (1) P00 "Mapa y resultados" en lotes de hasta 15 de todas las provincias con fuentes en verde, por "Regenerar desde la fuente acreditada", y Madrid, Málaga y Tarragona por "Desde el principio"; (2) P00 "Reutilizar lo ya hecho" con "Mapa y resultados" para las provincias hechas solo con mapa; (3) hasta dos reintentos por provincia, cada uno solo tras un arreglo fusionado; (4) una P40 al terminar cada lote con todo lo que esté en verde con mapa y resultados; (5) la P75 de las comunidades cuyo resultado cambie con la regla nueva del voto exterior, y su P40; (6) rehacer y republicar las provincias que declaren cambiadas T-666c o T-704, Las Palmas incluida; (7) la hoja de contactos de las imágenes de distritos al terminar las 52, sin subir las imágenes; (8) la P76 del Censo 2011 cuando esté su copia. Queda excluido: borrar nada, Zenodo real y subir imágenes sin que yo apruebe la hoja.»
- Fecha y hora de la frase (Europe/Madrid): 03-12 ~10:20 (hora aproximada).
- Caducidad: 2026-12-05 14:00 (Europe/Madrid); renovada el 05-12 hasta 2026-12-08 14:00 (frase literal más abajo).
- Frase de renovación (05-12, chat del Operador): «Renuevo la ficha "52 provincias 2025, cierre" hasta el 08-12 a las 14:00 y autorizo publicar Asturias (P40), un intento, cuando T-736 esté en main». Se añade a «Qué se lanza»: P40 «Territorios» de Asturias, un intento, solo con T-736 en `main`.
- Gasto semanal al autorizar: 9.440 min (62,9 %) de 15.000 (`metricas_proceso.py`, 09:25Z). Previsto de la campaña: sin estimación fiable (el propietario fijó el tope en «lo necesario para terminar las 52», frase del 02-12). Aviso al Coordinador al pasar del 70 % y por lote.

## Límites
- Qué se lanza: P00 «Mapa y resultados» (`p00-campana.yml`), antes «Solo comprobar»; P40 «Territorios» tras cada lote; P75 y su P40 (punto 5); P00 de rehacer (punto 6); hoja de contactos (punto 7); P76 (punto 8).
- Territorios: lotes de hasta 15; un solo P00 vivo (`CAMPANA_EN_CURSO`); `main` en verde antes de cada lanzamiento.
- Publica: solo con la P40 de cada lote (punto 4), `publicar` = no en la P00. La P40 no entra con «solo mapa» (T-708).
- Reintentos: hasta dos por provincia, cada uno solo tras un arreglo fusionado en `main`. Un fallo no transitorio aparta la provincia; las demás siguen. Parada del lote: 2 fallos con la misma causa o 3 en total.
- FUERA: borrar nada, Zenodo real, subir imágenes sin que el propietario apruebe la hoja de contactos, publicar fuera de lo anterior, ajustes del repositorio, fusionar `no-automerge`.

## Dudas abiertas
- Ceuta y Melilla: la P40 falló dos veces (03-12 run 47074766323 y 04-12 run 47295476361) por producto caducado; se rehacen con P00 (frases del propietario del 04-12 y 05-12, un intento cada una).

## Ejecutado
| Hora | Territorio | Workflow y modo | Run | Resultado | Ejecuciones/min acumulados | Reintento (n/2) |
|---|---|---|---|---|---|---|
| 03-12 a 04-12 | 52 nac | P00 «Solo el mapa», lotes A, 2, 3a, 3b y reintentos (ids de cierre: 46998529785, 47056274691, 47096278205, 47144745368, 47186701552, 47215912597, 47233763337, 47259703909, 47272988089) | varios | 52/52 con mapa en main (solo mapa; los resultados esperan al 29-N de Interior) | — | nac35 y nac47/nac25/nac45/nac43 repetidos tras su arreglo |
| 04-12 | aut18, aut19 | P40 simulada | 47247141410 | verde (resuelve las 00 43755466122 y 43755885850) | — | — |
| 04-12 | aut18, aut19 | P40 real | 47295476361 | FALLO P40_PRODUCTO_CADUCADO (paquete R2 incompleto); nada publicado | — | intento gastado |
| 04-12 | R2 | P74 Listar (solo lectura) | 47295480603 | verde; 3.694 objetos; las 52 con auditoría y estado M06 | — | — |
| 04-12 | congreso | P10 hoja de contactos (sin subir) | 47295472442, 47303590132, 47305563754, 47309249162, 47318680764, 47322369735 | 284/295 con imagen en 47322369735; cierre aceptado por el Planificador (11 «sin imagen») | — | reanudaciones por T-731 y T-734; 47330987895 cancelado |
| 04-12 | aut18, aut19 | P00 «Desde el principio», «Mapa y resultados» | 47367120519 | FALLO CAPTURA_RUTA_NO_ROBOT (D-147), arreglado por T-735 | — | intento gastado |
| 05-12 | aut18, aut19 | P00 «Desde el principio», «Mapa y resultados» | 47507292269 | en curso | — | — |
| 06-12 | aut18, aut19 | P00 «Desde el principio», «Mapa y resultados» (con #1384) | 47598808416 | verde | — | intento nuevo tras el arreglo |
| 06-12 | aut18, aut19 | P80 «comparar con el publicado» | 47604020908 | coinciden con lo publicado (0 distritos/secciones distintas, 0 población movida) | — | — |
| 06-12 | aut18, aut19 | P40 real | 47604168866 | verde; Ceuta y Melilla publicadas | — | — |

## Cierre
Estado: `EN_CURSO`. Último uso: —.
Una línea al Coordinador por run y al cierre; el fichero se actualiza en una PR de documentación del Operador (sin código).
