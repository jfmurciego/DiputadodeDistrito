## 2026-11-30 — T-579 — «Busca tu distrito» por calle (indicador apagado)

- **Causa:** T-482 (#1074) diseñó el buscador; faltaba acreditar la licencia del INE y construirlo.
- **Licencia:** el aviso legal del INE autoriza la reutilización comercial o no citando la fuente (texto literal y URL en `docs/ESTUDIOS/T482_BUSCA_TU_DISTRITO/LICENCIA_INE.md`).
- **Cambio:** `herramientas/construir_indice_calles.py` (ZIP del INE con sha256 + composición del mapa publicado, validada contra `datos_abiertos/INDEX.json`
  en población exacta por distrito; emite 47 ficheros de municipio, `municipios.json` y `MANIFEST.json`); `visor/v4/mapa/buscar.js` (municipio → calle →
  número → distrito, sin red salvo ficheros estáticos); `explorar.js` 1.10.0 con `BUSCA_TU_DISTRITO=false` (apagado: no crea ni pide nada; `buscar.js` no está en
  `index.html`). Hallazgos: el diseño cortaba mal el nombre de vía en VIAS (el nombre empieza en [33], no en [31]); las vías se repiten entre unidades
  poblacionales (Murcia) y deben separarse por unidad; la composición correcta es la del run publicado, no `congreso_*.csv`.
- **Pruebas:** `tests/test_visor_v4_busca.{py,js}`; con `DDD_CALLEJERO_ZIP` pasa los 200.988 tramos con vía de los 47 municipios por `buscar.js`
  (lector independiente): 0 con distrito distinto; 99,886 % de los 202.427 tramos con distrito; índice 755 KB gzip, mayor 86 KB. 125 tramos (0,06 %)
  comparten un número con otro tramo de otro distrito en el propio INE: se dice, no se adivina (no se cumple «0» en sentido estricto).
- **Riesgos:** no publica nada ni toca el motor. Falta el paso de P40 que construya y suba `datos/calles/` (workflow compartido, no tocado) y
  que el propietario encienda la bandera; solo cubre los 47 municipios repartidos (no municipio/código postal).
