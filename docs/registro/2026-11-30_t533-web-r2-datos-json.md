## 2026-11-30 — T-533 — La web que sube a R2 lleva `mapa/datos.json` con la dirección de los datos

**Causa.** F-2 de T-509: `visor/v4/mapa/datos.json` es `{"actual": ""}` (Pages sirve los datos por ruta relativa) y `publicar_sitio_r2.py` lo subía tal cual. En R2 el mapa pediría `../v2/datos/provincias.json`, recibiría 404 y diría «No es posible inicializar el visor». Ninguna comprobación lo exigía. La parte F-1 (la subida nunca corría) ya la cerró T-510 (P40 1.8.0, job `subir_r2`).

**Cambio.** `herramientas/publicar_sitio_r2.py` 1.0.0 → 1.1.0 (copia en `legacy/herramientas/`): al plan de subida se le sustituye `mapa/datos.json` por `{"actual": "https://datos.diputadodedistrito.es/web/actual/actual.json"}` (la que escribe `publicar_datos_web.py`), o la de `DATOS_WEB_ACTUAL` / `--datos-actual`. El fichero del repo y el de Pages no cambian. Una dirección que `explorar.js` no aceptaría aborta antes de subir nada. El sha256 del índice `_sitio/actual.json` cubre el fichero subido. No se toca P40 ni el peso del visor (mismo fichero, unos bytes).

**Pruebas.** `tests.test_t430_sitio_r2` (3 nuevas: el objeto subido lleva la dirección literal y el del sitio queda intacto; otra dirección válida; tres direcciones inválidas abortan sin escribir; el árbol real `visor/v4` produce un `datos.json` con https), `test_visor_v4_mapa`, `test_t430_pruebas_web`.

**Riesgos y huellas.** Sin efecto en M04/M05 ni en huellas. Sin 00 ni publicación. Solo actúa cuando P40 sube a R2 (variables `R2_SITIO_BUCKET`). Si el dominio de datos cambia, basta `vars.DATOS_WEB_ACTUAL` en `subir_r2` (cambio de P40, no hecho aquí). Pendiente fuera de T-533: aviso en el resumen del job si falta variable (T-510/T-535) y humo de navegador sobre R2.

**Corrección de CI (T-533).** El test del árbol real `visor/v4` se mueve de `test_t430_sitio_r2` a `test_t430_pruebas_web` (lee la web, así que debe correr en el job «web», `test_ahorro_ci_pruebas`); `test_t430_web_fusion` espera ahora `mapa/datos.json` entre lo subido, porque la PR lo añade a propósito.
