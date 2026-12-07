## 2026-12-04 — T-729 — P10 imágenes de distritos: `thumb.wikimedia.org` como host de imagen permitido

**Causa.** P10 «Imágenes de distritos» (run 47284394734): 287 de 295 municipios sin imagen con `IMG_HOST: host no permitido: thumb.wikimedia.org`.
Commons sirve ahora las miniaturas (`thumburl`) desde ese host y `HOSTS` solo admitía `commons.wikimedia.org` y `upload.wikimedia.org`.

**Cambio.** `herramientas/imagenes_distritos.py` 1.1.3: `HOSTS["thumb.wikimedia.org"] = "imagen"`. Host exacto, sin comodines ni patrones
(la comprobación es `hostname in HOSTS`, también para la redirección). `VERSION` pasa a 1.1.3 (estaba en 1.1.1 con la cabecera en 1.1.2).
Copia previa en `legacy/herramientas/imagenes_distritos_v1.1.2_20261204.py`. Tests (`test_t462` 1.3.0): thumb pasa el filtro de host;
`thumb.wikimedia.org.malo.com`, `evil.org`, `http://thumb…` y `x.thumb.wikimedia.org` siguen dando `IMG_HOST`. Catálogo vivo regenerado con `--nuevos`.

**Comprobado.** Ni `test_t711_espejo_unico` ni `espejo_unico.py` ni ningún guion fijan el sha256 de esta herramienta.
Otros hosts de Commons (p. ej. `upload.wikimedia.org` ya permitido; redirecciones a otros) no se añaden: sin evidencia en el log.

**Riesgos.** `hosts` entra en la huella de configuración: las fichas reanudables de runs anteriores se descartan y se bajan de nuevo (esperado).
Tras fusionar, hace falta relanzar la P10 «Imágenes de distritos» (permiso del propietario; no se lanza aquí). No toca M04/M05 ni política.
