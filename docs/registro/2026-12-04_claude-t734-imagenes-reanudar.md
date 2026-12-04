## 2026-12-04 — T-734 — P10 imágenes de distritos: reanudar sin descartar fichas, User-Agent y ritmo fijo

**Causa.** Run 47309249162: traía 281 fichas previas, pero tras T-731 (#1340) la versión de la herramienta y la configuración (incl. `sorted(HOSTS)`) entraban en la huella de cada ficha; se descartaron todas, se empezó de cero, se bajaron 60 de 295 y se agotaron los 20 min (exit 4). Además, las ráfagas con reintentos a `upload.wikimedia.org` provocaban 429.

**Cambio.** `herramientas/imagenes_distritos.py` 1.2.0 (copia previa en `legacy/herramientas/imagenes_distritos_v1.1.4_20261204.py`):
- Reanudación por ficha: se reutiliza si el WebP existe y su sha256 cuadra y la URL de origen (descripción en Commons) coincide con la actual, sea cual sea la versión, territorio o configuración de la ficha (sirve para artefactos 1.1.x, que ya guardan `origen_url`). `huella_ficha` = URL de origen + sha256, separada de `huella_config` (que queda como dato informativo). Para comparar la URL se consultan siempre Wikidata y Commons (API, 1 + 6 peticiones), no las imágenes. Se rebaja: sha alterado, URL cambiada o imagen que ya no es admisible (el log dice cuántas y por qué).
- `User-Agent`: `DiputadoDeDistrito/<versión> (imagenes_distritos; cliente de solo lectura)`, sin datos personales.
- Ritmo fijo: `MIN_INTERVALO_IMAGEN` = 1,5 s entre peticiones a upload/thumb (API: 0,5 s); se elimina el `sleep` suelto. Manejo del 429 de T-731 intacto. 295 imágenes ≈ 7,5 min de ritmo, dentro de los 20 min del paso; si no alcanza, sigue saliendo con 4 y «relanzar continúa» (workflow sin tocar).

**Decisión pendiente del propietario.** La política de Wikimedia pide un contacto (URL o correo) en el User-Agent. `CONTACTO` queda vacío; el propietario decide qué poner (p. ej. la URL del proyecto), sin datos personales si no quiere.

**Pruebas.** `test_t462` 1.5.0: reanuda desde un artefacto «de la versión anterior» reutilizando todas las fichas (ninguna imagen pedida); controles negativos con sha alterado y con URL cambiada; ritmo fijo con servidor falso y reloj simulado (`_dormir` parcheado, sin dormir); la huella de ficha no depende de versión ni configuración. Ningún valor vivo fijado (T-728). Catálogo vivo (`--nuevos`) y `tiempos_ci` actualizados.

**Riesgos / efectos.** Sin cambio de contrato ni de huellas de motor (no afecta a M04/M05). No se reutiliza una ficha si se cambian `ANCHO` o `CALIDAD_WEBP`: ese cambio exigiría borrar `img/` (o subir la URL); aceptado por la orden de T-734.
