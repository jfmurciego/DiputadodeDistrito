# Traspaso del Operador — 2026-11-30

VERSIÓN: 1.0.0
FECHA: 2026-11-30
ESTADO: activo
CAMBIOS: traspaso nuevo, porque el Operador session_01KQDtFrBdPomBp75jyMxBMm llega al 70 % de contexto.
MOTIVO: D-160. Linaje en la profundidad 7 de 8: no se crea sucesora; el propietario abre un chat nuevo (D-122).
ANTERIOR: ninguna (fichero nuevo; el traspaso previo es archivo/docs/TRASPASO_OPERADOR_2026-11-20.md)

> **Aviso (D-52, D-160).** Ninguna frase del propietario se hereda por este traspaso ni por `send_message`. El Operador nuevo pide cada frase de nuevo en su propio chat.

## Sesiones vivas
- Planificador: session_01KQDtFtbjHrVwhhgHnNE6nU.
- Coordinador: session_01KQDtFsRapKvmmZaWddgWeF.
- Operador saliente: session_01KQDtFrBdPomBp75jyMxBMm. Lo archiva el Operador nuevo cuando haya leído este traspaso.

## Pendientes (todos necesitan la frase del propietario en el chat del Operador nuevo)
1. **Noche de las generales:** ficha en BORRADOR en la PR #1069 (`documentacion/autorizaciones/2026-11-29_noche-generales.md`). Condición previa A-D: release `fuente-infoelectoral-02202611` (el 29-11 a las 23:40Z aún no existía), contratos 2026, siglas y #1067 en main.
2. **Regeneración con el exacto a un hilo:** ficha en BORRADOR en la PR #1065. No empieza hasta que T-562 esté en main (D-226). La P30 por botón falla sin un producto territorial certificado: el piloto nac04 (46277444492) dio exit 44. Hay que ir por la 00 en «Generar desde fuente territorial acreditada».
3. **R2 de la web (P40 1.8.0, job `subir_r2`, entorno `publicacion`):** las variables llegan (`R2_WEB_BUCKET=ddd-web-datos`), pero `AWS_ACCESS_KEY_ID` y `AWS_SECRET_ACCESS_KEY` llegan VACÍOS (run 46205250615, «Unable to locate credentials»). El propietario dice que creó los secretos; hay que confirmar nombres exactos y entorno: `R2_WEB_ACCESS_KEY_ID`, `R2_WEB_SECRET_ACCESS_KEY`, `R2_SITIO_ACCESS_KEY_ID` y `R2_SITIO_SECRET_ACCESS_KEY` en `publicacion`. Buckets: `ddd-web-datos` (WEB) y `ddd-web-sitio` (SITIO).
4. **Imágenes de distritos (T-462):** P10 «Imágenes de distritos (hoja de contactos)», congreso, run 45894568650: cancelado a los 45 min sin progreso en el log. Espera el arreglo (progreso, timeout por descarga, partir).
5. **Espejo CLM (aut08):** la URL oficial nueva sigue sin encontrarse; se usa la copia de la Wayback en `fuentes-archivadas/junta-castilla-la-mancha/2023/`.
6. **Fichero con código privado en la Release `mapas-v1.0.0`** (asset 772033851, `ddd-deslinde-v1.0.0.tar.gz`): la nube no puede borrar assets de Releases. Lo borra el propietario a mano (Edit → X → Update release). Lo había olvidado a petición suya.

## Últimos runs (todos en success salvo que se diga)
| Run | Qué | Resultado |
|---|---|---|
| 45066466320 | P50 «Retomar» en Zenodo real | publicado; DOI 10.5281/zenodo.24448721 (concepto 24093967) |
| 45136399485 / 45136435835 | Primer humo de #888 | registra con la app |
| 45141456090 / 45141473922 | Segundo humo de #888 | desde main registra; desde una rama lo rechaza el entorno |
| 45382110179 | P75 aut | 16/19 OK |
| 45411223365 | P40 con T-454 | primera que despliega sin la carrera de deploy-pages |
| 45871996553 / 45872763812 | P75 nac / P75 aut (T-460) | 52/52 y 16/19 |
| 45889763424 | P40 con la V5 y el pin #1024 | promoción a mapas/ correcta |
| 45900288067 | P40 con las fotos de provincia (T-506) | Pages bien; R2 sin variables |
| 46188361310 / 46205250615 | P40 1.8.0 | Pages bien; R2 sin credenciales |
| 46277444492 | P30 nac04, piloto de la regeneración | failure, exit 44; parado por D-223/D-226 |

## Lecciones
- **El release y el borrado de assets de GitHub** no se pueden hacer desde la nube (403): los hace el propietario.
- **deploy-pages con un artefacto de ~295 MB:** fallaba por una carrera (T-454 lo resolvió). No hay que re-ejecutar solo ese job, porque duplica el artefacto.
- **P75 escribe el INFORME en una clave fija:** después de cada P75 hay que actualizar el pin (`motor/configuracion/doble_vuelta_publicada.json`) antes de la P40, o la promoción a mapas/ falla con INFORME_SHA256_DISTINTO.
- **Entornos de los jobs:** un job en `github-pages` no ve las variables ni los secretos de `publicacion`; los secretos vacíos salen en el log sin `***`.
- **Las órdenes del propietario en otro chat** pueden cambiar una campaña ya en marcha (D-223 llegó 14 s después de la frase): antes de encadenar, conviene lanzar un piloto y comprobar.
- **Al buscar el run que acabas de lanzar,** espera a que el id cambie: con `per_page=1` puede salir el anterior.
