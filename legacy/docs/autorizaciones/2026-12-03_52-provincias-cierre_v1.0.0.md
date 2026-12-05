# Autorización de campaña 2026-12-03_52-provincias-cierre

VERSIÓN: 1.0.0
FECHA: 2026-12-03
ESTADO: VIGENTE hasta 2026-12-05 14:00 (frase del propietario en el chat del Operador; no se hereda)
CAMBIOS: ficha nueva.
MOTIVO: D-52 y la frase del propietario del 03-12 en el chat del Operador (cerrar las 52 provincias con mapa y resultados).
ANTERIOR: ninguna (fichero nuevo)

- Decisión: D-52 (autorización por campaña). Chat del Operador: session_01KQDtFu9x2BwY1fd5PTwrSV.
- Frase literal del propietario (03-12, copiada del chat): «Autorizo la campaña "52 provincias 2025, cierre" hasta el 05-12 a las 14:00: (1) P00 "Mapa y resultados" en lotes de hasta 15 de todas las provincias con fuentes en verde, por "Regenerar desde la fuente acreditada", y Madrid, Málaga y Tarragona por "Desde el principio"; (2) P00 "Reutilizar lo ya hecho" con "Mapa y resultados" para las provincias hechas solo con mapa; (3) hasta dos reintentos por provincia, cada uno solo tras un arreglo fusionado; (4) una P40 al terminar cada lote con todo lo que esté en verde con mapa y resultados; (5) la P75 de las comunidades cuyo resultado cambie con la regla nueva del voto exterior, y su P40; (6) rehacer y republicar las provincias que declaren cambiadas T-666c o T-704, Las Palmas incluida; (7) la hoja de contactos de las imágenes de distritos al terminar las 52, sin subir las imágenes; (8) la P76 del Censo 2011 cuando esté su copia. Queda excluido: borrar nada, Zenodo real y subir imágenes sin que yo apruebe la hoja.»
- Fecha y hora de la frase (Europe/Madrid): 03-12 ~10:20 (hora aproximada).
- Caducidad: 2026-12-05 14:00 (Europe/Madrid).
- Gasto semanal al autorizar: 9.440 min (62,9 %) de 15.000 (`metricas_proceso.py`, 09:25Z). Previsto de la campaña: sin estimación fiable (el propietario fijó el tope en «lo necesario para terminar las 52», frase del 02-12). Aviso al Coordinador al pasar del 70 % y por lote.

## Límites
- Qué se lanza: P00 «Mapa y resultados» (`p00-campana.yml`), antes «Solo comprobar»; P40 «Territorios» tras cada lote; P75 y su P40 (punto 5); P00 de rehacer (punto 6); hoja de contactos (punto 7); P76 (punto 8).
- Territorios: lotes de hasta 15; un solo P00 vivo (`CAMPANA_EN_CURSO`); `main` en verde antes de cada lanzamiento.
- Publica: solo con la P40 de cada lote (punto 4), `publicar` = no en la P00. La P40 no entra con «solo mapa» (T-708).
- Reintentos: hasta dos por provincia, cada uno solo tras un arreglo fusionado en `main`. Un fallo no transitorio aparta la provincia; las demás siguen. Parada del lote: 2 fallos con la misma causa o 3 en total.
- FUERA: borrar nada, Zenodo real, subir imágenes sin que el propietario apruebe la hoja de contactos, publicar fuera de lo anterior, ajustes del repositorio, fusionar `no-automerge`.

## Dudas abiertas
- La P40 de Ceuta y Melilla (aut18/aut19) falló el 03-12 (run 47074766323, artefactos caducados, T-709). Su campaña daba un intento; si el reintento tras T-709 cabe en el punto 5 o necesita frase propia lo decide el propietario.

## Ejecutado
| Hora | Territorio | Workflow y modo | Run | Resultado | Ejecuciones/min acumulados | Reintento (n/2) |
|---|---|---|---|---|---|---|

## Cierre
Estado: `EN_CURSO`. Último uso: —.
Una línea al Coordinador por run y al cierre; el fichero se actualiza en una PR de documentación del Operador (sin código).
