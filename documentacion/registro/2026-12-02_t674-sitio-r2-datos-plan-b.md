## 2026-12-02 — T-674 — El sitio de R2 lleva los datos propios que el mapa necesita en su plan B

**Qué pasa hoy.** Desde #1222 (T-671) el Explorar de la V4 (`explorar.js` 1.15.0) vuelve a los datos del propio sitio (`ACT=null`, rutas relativas `v2/datos/provincias.json`, `comunidades.json`, `datos/INDEX.json`, `datos/<nacNN>/distritos.geojson`, `data/viewer-results.json`, `v2/datos/{territorial,rotacion}.json`, `v2/datos/secciones/`, `mapa/datos/`) si falla `datos.diputadodedistrito.es`. Pero `publicar_sitio_r2.py` excluía esos cuatro árboles (`datos/`, `data/`, `v2/datos/`, `mapa/datos/`): tras el corte a Cloudflare el plan B no tenía a qué volver (precondición E6 de `LISTA_DE_CORTE.md`).

**Cambio.** `herramientas/publicar_sitio_r2.py` 1.3.0: los cuatro árboles del sitio candidato van al bucket `ddd-web-sitio` con su sha256 en `_sitio/actual.json`, salvo `datos/calles/` (Busca tu distrito, otra bandera, cientos de ficheros). Aborta con `DATOS_PLAN_B_INCOMPLETO`, antes de subir nada, si faltan `v2/datos/provincias.json`, `v2/datos/comunidades.json` o `datos/INDEX.json`. El log y el índice (`datos_propios`) llevan el recuento: «datos propios del sitio (plan B): N ficheros incluidos». El workflow no se toca.

**Qué recibe el propietario.** Con `datos.` caído, la web en Cloudflare sigue pintando el mapa con sus propios datos.

**Qué pasa si no.** El corte deja el mapa sin plan B real; la regla del 02-12 (sin dependencia externa sin plan B) no se cumple.

**Pruebas.** `tests/test_visor_v4_datos_caidos_sitio_r2.py` (nuevo): monta un sitio como el de P40, materializa el árbol que `plan()` subiría al bucket y lanza `tests/test_visor_v4_datos_caidos.js` 1.1.0 (`DDD_SITIO_R2`) con `datos.` cortado por red, formato y huella: 52 provincias, origen «sitio» y aviso. Falla antes del cambio (el árbol no llevaba `v2/datos/provincias.json`) y pasa después. `tests/test_t430_sitio_r2.py` actualizado (datos incluidos, sin `datos/calles/`, recuento en log e índice, aborto sin lo mínimo).

**Criterio de aceptación.** (1) el test con `datos.` caído sobre el árbol de R2 pinta 52 provincias; (2) el log registra el recuento; (3) tras fusionar, el Operador lanza P40 «solo el sitio» y confirma «Subida a R2 completa» y ese recuento.

**Fusión solo-web (revisión del Coordinador).** `web_fusion_r2.py` 1.1.0: si el índice del bucket aún no lista `DATOS_MINIMOS_PLAN_B` (anterior a la primera P40 con 1.3.0), avisa con `::warning::`, no monta nada y sale 0; el job `publicar_web` ya sale limpio sin `index.html` en el destino. Así `main` no queda en rojo y nunca se publica un sitio sin plan B. Test nuevo en `test_t430_web_fusion`.

**Riesgos.** Primera subida más larga (los GeoJSON de `datos/`, ~50 MB, y `v2/datos/secciones/`); las siguientes solo suben lo que cambia. «Busca tu distrito» sigue pidiendo `../datos/calles/` por ruta relativa, que sigue sin ir al sitio de R2 (como antes; fuera de esta tarea). No cambia huellas ni motor.
