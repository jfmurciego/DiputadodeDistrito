# Datos abiertos de Diputado de Distrito

Paquete por provincia (52 provincias nacionales completas) con:

- `<territorio>/distritos.geojson`: distritos del producto territorial M06 publicado (EPSG:4326 / CRS84), con la propiedad `distrito` (1..K) en lugar
  del `district_id` interno del motor; `INDEX.json` lleva su sha256 (`geojson.sha256`) y el del GeoJSON M06 de origen (`sha256_origen`).
- `<territorio>/resultados.csv`: ganador por distrito en las elecciones generales de 2023 (congreso) (columnas: distrito, poblacion,
  votos_totales, ganador, votos_ganador, porcentaje_ganador). Solo consta el ganador. `votos_totales` suma los votos que se asignaron a algún distrito de la provincia y puede quedar
  por debajo del total oficial de la provincia (`motor/herramientas/datos_abiertos_votos.py conservacion` mide la diferencia por provincia).
- `<territorio>/distrito-<n>.html`: ficha estática del distrito. Los distritos se numeran de 1 a K en cada provincia
  (no existe el distrito 0); hasta la versión 1.0 del paquete se numeraban desde 0 (`distrito-0.html` pasa a ser `distrito-1.html`, etc.). Si el contrato del territorio exime a un distrito del suelo
  de población, su ficha lleva un aviso (véase «Excepciones al suelo de población»).
- `votos/` (solo en el paquete publicado, no en el repositorio): `votos_partido_distrito.csv` (votos de cada partido por distrito) y `composicion_distrito.csv`;
  `datapackage.json` describe cada fichero.
- `cobertura_epoca.json`: para cada provincia y cada elección general anterior (2011-11, 2015-12, 2016-06, 2019-04 y 2019-11), si la provincia está lista para generar el mapa de su época (`LISTA`; no quiere decir que ese mapa esté ya generado ni publicado) o no (`BLOQUEADA_…` o `APARTADA_…`) y el motivo;
  lo escribe `motor/herramientas/cobertura_epoca.py` desde los contratos por época.
- `INDEX.json`: por territorio, run de origen, `blob_sha` del producto en git, sha256 del ZIP de origen, del GeoJSON y del CSV y, si el contrato del territorio exime distritos del suelo de población, el bloque `excepciones`.

## Excepciones al suelo de población

Cada mapa tiene un suelo de población por distrito (`suelo_poblacion`, dentro del bloque `excepciones` de cada territorio de `INDEX.json`). Un distrito puede quedar por debajo cuando el contrato de su territorio lo exime expresamente del suelo: cada decisión consta en ese contrato (`motor/territorios/<territorio>/config/<territorio>_2025.yaml`), en el bloque `excepciones` de `INDEX.json`, en un aviso de la ficha `distrito-<n>.html` de cada distrito exento y en la tabla siguiente. «Distritos» son los números públicos (1..K) de los distritos exentos; «ninguno en este mapa» quiere decir que el contrato declara la exención pero ningún distrito del mapa publicado la usa.

| Territorio | Provincia | Exención | Decidida el | Por | Distritos |
|---|---|---|---|---|---|
| `nac07` | Baleares | la partición 07-C02 | 31 de octubre de 2026 | propietario | 8 |
| `nac07` | Baleares | la partición 07-G01 | 31 de octubre de 2026 | propietario | 9, 10 |
| `nac08` | Barcelona | el municipio 08073 (Cornellá de Llobregat) | 1 de noviembre de 2026 | propietario | 41 |
| `nac11` | Cádiz | el municipio 11031 (San Fernando) | 1 de noviembre de 2026 | propietario | 8 |
| `nac29` | Málaga | el municipio 29054 (Fuengirola) | 7 de noviembre de 2026 | propietario | 11 |
| `nac30` | Murcia | el municipio 30003 (Águilas) | 2 de noviembre de 2026 | propietario | 7 |
| `nac35` | Las Palmas | el municipio 35012 (Mogán) | 1 de noviembre de 2026 | propietario | 8 |
| `nac35` | Las Palmas | la partición 35-G01 | 2 de diciembre de 2026 | propietario | ninguno en este mapa |
| `nac36` | Pontevedra | el municipio 36008 (Cangas) | 1 de noviembre de 2026 | propietario | 8 |

## Licencia

**Creative Commons Atribución 4.0 Internacional (CC-BY-4.0)**, <https://creativecommons.org/licenses/by/4.0/deed.es>. Puede copiar, redistribuir, adaptar y usar los datos,
también con fines comerciales, citando la fuente: «Diputado de Distrito (https://github.com/jfmurciego/DiputadodeDistrito)», y el run de procedencia. Se propone CC BY 4.0 por ser
la licencia abierta más usada para datos públicos y exigir solo atribución. Las fuentes oficiales subyacentes (INE,
Ministerio del Interior, BOE) conservan sus propias condiciones de reutilización.

**Fuentes no oficiales.** Los resultados de 2023 de este paquete son oficiales. Los votos de las elecciones generales de 2011 a 2019 que lleva `votos/` (solo en los
territorios cuyo mapa es el mismo) parten de una fuente secundaria, el Observatorio Electoral de las Naciones, contrastada con el BOE: su licencia no está acreditada. Los
resultados autonómicos del proyecto, que no forman parte de este paquete, parten, según el caso, de esa misma fuente o de una copia archivada en Internet Archive
(Wayback Machine). El detalle, producto a producto, está en `documentacion/AVISOS_LICENCIA.md` y en la salida de `python motor/herramientas/licencias_fuentes.py informe`.

## Verificación

`sha256sum` de cada fichero debe coincidir con `INDEX.json`. El GeoJSON procede del blob `blob_sha` del repositorio
`jfmurciego/DiputadodeDistrito` (ZIP con huella `sha256_origen`).
