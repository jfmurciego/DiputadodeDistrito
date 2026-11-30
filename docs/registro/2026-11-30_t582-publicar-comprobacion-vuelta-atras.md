## 2026-11-30 — T-582 — Publicar con comprobación y vuelta atrás

- **Causa:** diseño T-535 (PR #1071) aprobado por el propietario (D-216; decisiones D-232): el caso del 26-11 (`INFORME_SHA256_DISTINTO`)
  solo se detectaba tras desplegar, nadie comprobaba la web pública y retirar una publicación errónea costaba más de 40 min.
- **Cambio:** P40 1.8.2 → 1.9.0 (`legacy/workflows/p40-publicacion_v1.8.2_20261130.yml`):
  - «Comprobar la promoción antes de desplegar (T-535)»: `publicar_doble_vuelta.py promover --comprobar` (1.3.0 → 1.4.0) valida sin escribir,
    antes de `upload-pages-artifact`.
  - «Huella del sitio (T-535)»: `herramientas/version_sitio.py` (nuevo) deja `version.json` y `_sitio/ficheros.sha256` en el sitio.
  - «Comprobar lo público (T-535)», tras promover: imprime «version.json público = …»; si no coincide, `PUBLICO_DISTINTO` (no deshace nada).
  - «Guardar la versión en R2 (T-535)» (D-233: nada en artefactos de GitHub): cada P40 guarda el sitio desplegado en R2
    (`versiones-web/<run>.<intento>/`, sha256 comprobado, CLI `aws`); sin claves de R2, `R2_SIN_CLAVES`.
  - Opción «Volver a la anterior» de «Qué publicar»: baja de R2 la versión más reciente anterior a la pública, exige su sha256 y su huella
    byte a byte y la vuelve a desplegar, sin reconstruir. `preparar` solo hace de puerta; no persiste el registro de publicaciones ni promueve
    (D-232); `subir_r2` sube ese mismo sitio.
  - Retención de las versiones en R2: `RETENCION_VERSIONES_WEB_DIAS: 14` en el job `publicar`, único sitio del número (D-232: puede bajarse
    a 7); poda tras guardar, nunca las dos más recientes. El artefacto de Pages conserva su retención por defecto.
  - Diseño: `docs/ESTUDIOS/T535_PUBLICAR_CON_COMPROBACION_Y_VUELTA_ATRAS_2026-11-29.md` 1.1.0 (§7, cambio D-233; las tres respuestas del
    propietario no cambian). Trae el fichero de la PR #1071 (si esa entra antes, conflicto add/add: quedarse con esta versión).
- **Pruebas:** `tests/test_t582_publicar_vuelta_atras.py` (criterios 1-3 del diseño; R2, CLI `aws` y servidor simulados; bloques `run:` nuevos bajo
  `bash -eo pipefail`, rc 0 y fallo); `tests/_t582.py` deshace la 1.9.0 para las equivalencias congeladas (t372, t379_2a, t443, t510);
  suite de P40 en verde en local.
- **Riesgos:** cambia publicación y CI (`no-automerge`). El tope de 10 min de «Comprobar lo público» y el tiempo de la vuelta atrás se miden
  en la primera P40 real con la frase del propietario. Hasta que haya dos P40 con la 1.9.0 en R2, «Volver a la anterior» falla
  cerrado (`SIN_VERSION_ANTERIOR`). Unos 5,3 GB en R2 con 14 días (ritmo de F-4).
