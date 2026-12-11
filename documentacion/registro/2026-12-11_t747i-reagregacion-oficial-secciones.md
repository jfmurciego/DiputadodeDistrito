## 2026-12-11 — T-747i — Vía de reagregación para las fuentes oficiales de aut04, aut06, aut10, aut15 y aut16

**Causa.** `adaptador_oficial_autonomicas.py` (T-747h) deja `secciones.csv` y `MANIFEST.json` oficiales de cinco comunidades, pero ninguna herramienta los llevaba al distrito del mapa vigente; sus MANIFEST de doble vuelta siguen en `secundaria`.

**Cambio.** `herramientas/reagregacion_autonomicas_secciones.py` 1.0.0 (nuevo), gemelo de `reagregacion_autonomicas_oficial.py` (aut12): lee la salida del adaptador, para si el esquema, la comunidad, el sha256, el control o las sumas no cuadran, reagrega con la misma equivalencia, peso y redondeo, y escribe `procedencia: oficial`. Censo y votantes salen a 0, declarados en `campos_sin_dato_a_cero`. Test `test_t747i_reagregacion_secciones` 1.0.0 (muestras sintéticas).

**Pendiente (no hecho).** (1) Los ficheros oficiales no están en ningún release: la nube no alcanza euskadi.eus, navarra.es, gva.es ni cantabria.es (proxy 403); los sube el Operador con `datos/fuentes/oficiales_autonomicas/SUBIR_RELEASES.sh`. (2) Enganche a la P77 (`reagregar_votos_aut.OFICIALES`, fichero compartido). (3) Ejecución real con seccionado y padrón: no probada aquí. Sin 00 ni publicación.
