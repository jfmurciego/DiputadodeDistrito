---
paths:
  - "motor/orchestracion/**"
  - "motor/territorios/**"
  - "motor/herramientas/generar_estado_operativo.py"
  - "motor/herramientas/p40_resolver.py"
  - ".github/workflows/p00-campana.yml"
  - ".github/workflows/p00-cadena.yml"
  - ".github/workflows/p40-publicacion.yml"
---

# Ejecución 00 y visor (movido de CLAUDE.md, T-515)

## P00 Campaña (`p00-campana.yml` → `p00-cadena.yml`; la 00 antigua y la Legislatura se retiraron en T-591a-3c)
- Se lanza con la skill `lanzar-campana`. «Reutilizar lo ya hecho» reutiliza checkpoints M04 aunque haya cambiado el
  contrato: tras cambiar umbrales, motor o fuente, usa «Regenerar desde la fuente acreditada» o «Desde el principio».
- La cadena hace P11, P12 y el par en el mismo run. Si el par es incompatible o la fuente electoral no es apta, el mapa
  queda sano con lo electoral pendiente (T-591b, T-626).
- Los artefactos de Actions caducan; un producto viejo puede ser válido en el catálogo y no descargable.
  Reutilizar un mapa exige su artefacto vivo (14 días) o la copia durable que lee `localizar_artefacto_durable`, y la incorporación de
  resultados lo baja de Actions con el run de origen. Antes de planear nada sobre mapas existentes, mira `caducidad_original` en
  `motor/orchestracion/archivo_r2.json` (el 29/30-11 caducaron los de las 52 provincias la noche electoral).
- «Reutilizar» no ejecuta 02/04 ni archivo R2 y re-registra receipts de runs fallidos: para 04+R2 usa «Generar desde fuente»; verifica 04 y R2 antes de publicar. Restaura el último checkpoint REGISTRADO: si el run bueno no llegó a registrar (fallo de push), toma uno
  anterior (Murcia volvió al M03 en 3035, `CHECKPOINT_RUN_ID` en el log del paso M04). Mira ese valor antes de concluir.
- Runs antiguos de la 00 (histórico): el territorio está en el run-name (desde la 1.6.0), en
  `motor/territorios/*/evidencia/ejecuciones_completas/<run>.json` o en `TERRITORY:` de «Planificar». `/timing` da 0 min
  facturables (repo público): usa la duración de los jobs. La API resetea conexiones en lotes largos: reintentos y caché.
- En una campaña, cada territorio es una fila de la matriz «Cadena»: identifícalo por esa fila y por el semáforo del
  issue de la campaña, nunca por el orden.

## Visor y dashboard
- El visor solo muestra lo que está en `motor/orchestracion/publicaciones_visor.json`. Publica con
  `production_run_id=<run 00 completo>` por cada territorio nuevo; con el campo vacío (T-125, #574) la 05 es «solo sitio»: no añade nada
  al registro y nunca resuelve runs `congreso350_*` (el registro los rechaza al añadir).
- Los M08 publicados están en git como blobs: `publicaciones_visor.json` (`kind=canonical_m08`, run más reciente) →
  `gh api repos/<r>/git/blobs/<blob_sha> -H "Accept: application/vnd.github.raw"` (ZIP; comprobar el sha256).
  Solo traen el ganador por distrito (no votos por partido); versión ligera en `datos/resultados/` (#445).
  El M06 de los artefactos caduca (14 días): la extracción T-67 recuperó 16/63 composiciones; el resto, regenerar con 00.
- El dashboard (`motor/herramientas/generar_estado_operativo.py`) acepta un M08 de otro run si el manifiesto de ese run
  acredita la 02 con el M06 vigente y la 04 en success (#354).

## Consistencia sitio-registro-R2 (M-A6-11)
- La publicación toca Pages, el registro de `main` y R2 sin atomicidad: si «Persistir registro» sale con 48, Pages ya sirve el producto y `main` no lo tiene (y `subir_r2` no corre);
  reconstruir después desde ese registro («Solo el sitio» o «Territorios») lo retiraría en silencio.
- `python motor/herramientas/p40_resolver.py consistencia --url <web> [--registro RUTA] [--r2-actual URL|--sin-r2]` (solo lectura, sin credenciales) compara los productos (id y sha256)
  del `data/viewer-results.json` público y del que cuelga del `actual.json` de R2 con el registro de `main`. Salida 46 `P40_REGISTRO_RETRASADO`: lo público trae productos que el registro
  no tiene. Salida 47 `P40_PUBLICO_SIN_COMPROBAR`: no se lee lo público (red, 5xx, 403, respuesta cortada), `viewer-results.json` está mal formado (sin `results`, filas sin `id` o `sha256`) o el índice de R2 no corresponde a su fichero (falla cerrado); solo el 404 es «aún no publicado». Un sitio por detrás del registro pasa: «Solo el sitio» lo repara.
- Con 46 (o con un producto que el sitio sirve y el registro no tiene) no lances «Solo el sitio»: lo retiraría en silencio. El commit «chore: registrar activos persistentes del visor» de un run que salió
  con 48 solo existió en su runner: no se puede reponer. Lo que regenera la entrada es repetir P40 con «Territorios» y los mismos códigos: «Promover productos a blob persistente verificable» la reconstruye
  desde la última 00 válida del territorio (puede ser una más nueva que la perdida) y «Persistir registro» la empuja a `main`.
- «Volver a la anterior» redespliega la versión más reciente anterior a la que sirve la web entre las que R2 guarda (`versiones-web/`, 14 días). No toca el registro, retrocede UNA versión por ejecución
  (un producto más antiguo solo sale si se repite; sin versión guardada falla con `SIN_VERSION_ANTERIOR`) y no deja el producto en el registro.
- Con el paso de consistencia aplicado, el 46 también bloquea «Territorios» y la guardia no tiene anulación: antes hay que dejar lo público sin ese producto con «Volver a la anterior» (las veces que haga
  falta) y luego repetir «Territorios». Para retirar un producto a propósito: «Volver a la anterior» y después revertir su commit de registro en `main` (al revés, «Solo el sitio» queda bloqueada).
- El paso «Consistencia entre sitio, registro y R2 (M-A6-11)» de `p40-publicacion.yml` 1.16.0 ejecuta `consistencia` antes de construir (solo en `main`, no en «Volver a la anterior» ni con `simular`). Si ese cambio del workflow no está fusionado, `consistencia` se ejecuta a mano antes de publicar. No hay reintento del registro sin redeploy.
