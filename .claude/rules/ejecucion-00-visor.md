---
paths:
  - "orchestracion/**"
  - "territorios/**"
  - "herramientas/generar_estado_operativo.py"
  - ".github/workflows/ejecucion-completa-proyecto.yml"
  - ".github/workflows/p40-publicacion.yml"
---

# Ejecución 00 y visor (movido de CLAUDE.md, T-515)

## Ejecución 00 (`ejecucion-completa-proyecto.yml`)
- «Reutilizar progreso existente» reutiliza checkpoints M04 aunque haya cambiado el contrato. Tras cambiar umbrales,
  motor o fuente, usa «Generar desde fuente territorial acreditada» o «Ejecutar desde el principio».
- Si cambia el producto territorial (M06), el par electoral queda incompatible (`TERRITORIAL_READY_PAIR_INCOMPATIBLE`):
  1. si el paquete electoral ha caducado → `p10-fuentes.yml` (P10 Fuentes, tipo P12 electorales, «regenerar»);
  2. `preparacion-legislatura-vigente.yml` `prepare_one` del territorio;
  3. 00 en «Reutilizar progreso existente» (hace 03/04).
- Los artefactos de Actions caducan; un producto viejo puede ser válido en el catálogo y no descargable.
  Reutilizar un mapa exige su artefacto vivo (14 días) o la copia durable que lee `localizar_artefacto_durable`, y la incorporación de
  resultados lo baja de Actions con el run de origen. Antes de planear nada sobre mapas existentes, mira `caducidad_original` en
  `orchestracion/archivo_r2.json` (el 29/30-11 caducaron los de las 52 provincias la noche electoral).
- «Reutilizar» no ejecuta 02/04 ni archivo R2 y re-registra receipts de runs fallidos: para 04+R2 usa «Generar desde fuente»; verifica 04 y R2 antes de publicar. Restaura el último checkpoint REGISTRADO: si el run bueno no llegó a registrar (fallo de push), toma uno
  anterior (Murcia volvió al M03 en 3035, `CHECKPOINT_RUN_ID` en el log del paso M04). Mira ese valor antes de concluir.
- La 00 encadena sola par (`prepare_one`) y otra 00 como github-actions[bot] si la 04 se salta por falta de par;
  desde #389 solo si la puerta 02 pasó. El Gestor sigue la 00 que lanzó, no la hija «Reutilizar» del bot (#579).
- Desde la 1.6.0 el run-name de la 00 lleva el territorio; en runs antiguos, `territorios/*/evidencia/ejecuciones_completas/<run>.json`
  o `TERRITORY:` de «Planificar». `/timing` da 0 min facturables (repo público): usa la duración de los jobs. La API
  resetea conexiones en lotes largos: reintentos y caché.
- Identifica cada run por su territorio (`TERRITORY:` en el log del job «Planificar»), nunca por el orden: toda 00 que
  llega a M06 encadena sola «Activación de Legislatura» y otra 00 «Reutilizar» como `github-actions[bot]`, y se cuelan.

## Visor y dashboard
- El visor solo muestra lo que está en `orchestracion/publicaciones_visor.json`. Publica con
  `production_run_id=<run 00 completo>` por cada territorio nuevo; con el campo vacío (T-125, #574) la 05 es «solo sitio»: no añade nada
  al registro y nunca resuelve runs `congreso350_*` (el registro los rechaza al añadir).
- Los M08 publicados están en git como blobs: `publicaciones_visor.json` (`kind=canonical_m08`, run más reciente) →
  `gh api repos/<r>/git/blobs/<blob_sha> -H "Accept: application/vnd.github.raw"` (ZIP; comprobar el sha256).
  Solo traen el ganador por distrito (no votos por partido); versión ligera en `datos/resultados/` (#445).
  El M06 de los artefactos caduca (14 días): la extracción T-67 recuperó 16/63 composiciones; el resto, regenerar con 00.
- El dashboard (`herramientas/generar_estado_operativo.py`) acepta un M08 de otro run si el manifiesto de ese run
  acredita la 02 con el M06 vigente y la 04 en success (#354).
