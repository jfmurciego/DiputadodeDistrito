# Datos abiertos de Diputado de Distrito

Paquete por provincia (52 provincias nacionales completas) con:

- `<territorio>/distritos.geojson`: distritos del producto territorial M06 publicado (EPSG:4326 / CRS84), con la propiedad `distrito` (1..K) en lugar
  del `district_id` interno del motor; `INDEX.json` lleva su sha256 (`geojson.sha256`) y el del GeoJSON M06 de origen (`sha256_origen`).
- `<territorio>/resultados.csv`: ganador por distrito en las elecciones generales de 2023 (congreso) (columnas: distrito, poblacion,
  votos_totales, ganador, votos_ganador, porcentaje_ganador). Solo consta el ganador. `votos_totales` suma los votos que se asignaron a algún distrito de la provincia y puede quedar
  por debajo del total oficial de la provincia (`motor/herramientas/datos_abiertos_votos.py conservacion` mide la diferencia por provincia).
- `<territorio>/distrito-<n>.html`: ficha estática del distrito. Los distritos se numeran de 1 a K en cada provincia
  (no existe el distrito 0); hasta la versión 1.0 del paquete se numeraban desde 0 (`distrito-0.html` pasa a ser `distrito-1.html`, etc.).
- `votos/` (solo en el paquete publicado, no en el repositorio): `votos_partido_distrito.csv` (votos de cada partido por distrito) y `composicion_distrito.csv`;
  `datapackage.json` describe cada fichero.
- `cobertura_epoca.json`: para cada provincia y cada elección general anterior (2011-11, 2015-12, 2016-06, 2019-04 y 2019-11), si la provincia está lista para generar el mapa de su época (`LISTA`; no quiere decir que ese mapa esté ya generado ni publicado) o no (`BLOQUEADA_…` o `APARTADA_…`) y el motivo;
  lo escribe `motor/herramientas/cobertura_epoca.py` desde los contratos por época.
- `INDEX.json`: por territorio, run de origen, `blob_sha` del producto en git, sha256 del ZIP de origen, del GeoJSON y del CSV.

## Licencia

**Creative Commons Atribución 4.0 Internacional (CC-BY-4.0)**, <https://creativecommons.org/licenses/by/4.0/deed.es>. Puede copiar, redistribuir, adaptar y usar los datos,
también con fines comerciales, citando la fuente: «Diputado de Distrito (https://github.com/jfmurciego/DiputadodeDistrito)», y el run de procedencia. Se propone CC BY 4.0 por ser
la licencia abierta más usada para datos públicos y exigir solo atribución. Las fuentes oficiales subyacentes (INE,
Ministerio del Interior, BOE) conservan sus propias condiciones de reutilización.

## Verificación

`sha256sum` de cada fichero debe coincidir con `INDEX.json`. El GeoJSON procede del blob `blob_sha` del repositorio
`jfmurciego/DiputadodeDistrito` (ZIP con huella `sha256_origen`).
