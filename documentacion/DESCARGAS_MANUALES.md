# Descargas manuales (T-177)

Desde la nube solo responden `boe.es` e `ine.es`. Bájalo en un ordenador con acceso normal. Tras cada descarga:
`shasum -a 256 <fichero>` y anota nombre, tamaño y sha256 en `huellas.json` (se sube con los ficheros).
**Destino común:** un release de GitHub por grupo (como `fuente-infoelectoral-02202307`); la nube lo baja con
`gh api repos/<r>/releases/assets/<id> -H "Accept: application/octet-stream"`. Cada URL lleva su estado entre paréntesis:
«comprobada» (respondió el 18-12-2026), «sin comprobar» (la sesión que la revisó no tenía acceso a ese host) o «sin URL registrada»
(solo se conoce el organismo). Las notas de origen (T173, T158) son de búsqueda web, sin ficheros. Guarda también la ficha de
licencia de cada fuente.

## Prioridad 1 · Naturalidad (release `fuente-naturalidad`)
| Fichero | URL | Tamaño | Formato | Licencia |
|---|---|---|---|---|
| Comarcas agrarias (MAPA) | https://www.mapa.gob.es/es/cartografia-y-sig/ide/descargas/agricultura/comarcas_agrarias (comprobada: HTTP 200, 18-12-2026) | MB | a comprobar (SHP/GPKG/tabla) | a comprobar (INSPIRE) |
| BTN100/BCN200: hidrografía y carreteras, por provincia del piloto | https://centrodedescargas.cnig.es/CentroDescargas/ (sin comprobar: host no accesible desde la sesión) | cientos de MB en total (a comprobar) | SHP/GPKG (a comprobar) | CC BY 4.0 ign.es (a comprobar) |
| MDT de malla gruesa (25 m o 200 m) del piloto; MDT05 solo si hace falta | mismo Centro de Descargas (ficha MDT05: https://datos.gob.es/es/catalogo/e0dat0002-wmts-del-modelo-digital-de-terreno-de-espana1) (sin comprobar: host no accesible desde la sesión) | MDT05 nacional: decenas de GB | ráster por hoja MTN50 | CC BY 4.0 |
| `spain-latest.osm.pbf` (opcional, tiempos de viaje) | https://download.geofabrik.de/europe/spain.html (sin comprobar: host no accesible desde la sesión) | ~1 GB (a comprobar) | PBF | ODbL 1.0 (atribución y compartir igual) |

## Prioridad 2 · Otros ámbitos
Municipales 2023-05 y europeas 2024-06 comparten seccionado con el Congreso (ya en el repositorio).
| Fichero | URL | Tamaño | Formato | Licencia | Destino |
|---|---|---|---|---|---|
| Municipales 2023-05, resultados por mesa (nacional) | Sin URL registrada: Infoelectoral, Ministerio del Interior (descarga de ficheros por mesa) | no consta | ZIP | no verificada (cita obligada) | release `fuente-infoelectoral-02202305` |
| Europeas 2024-06, resultados por mesa (nacional) | Sin URL registrada: Infoelectoral, Ministerio del Interior | no consta | ZIP | no verificada | release `fuente-infoelectoral-02202406` |
| Cartografía municipal más fina que la sección (manzana/portal) | Sin URL registrada: CNIG, Catastro | no consta | no consta | no verificada (CNIG suele ser CC BY 4.0) | release `fuente-municipales-cartografia` |
| Ecuador: resultados por junta receptora/recinto (CNE; 2021 y 2023) | Sin URL registrada: portal de datos abiertos del CNE | no consta | no consta | no consta | release `fuente-ecuador` |
| Ecuador: límites político-administrativos y sectores/zonas censales, Censo 2022 (INEC) | Sin URL registrada: INEC | no consta | no consta | no consta | `fuente-ecuador` |
| Ecuador: cartografía base (IGM) | Sin URL registrada: Instituto Geográfico Militar | no consta | no consta | no consta | `fuente-ecuador` |
| Ecuador: población (Censo 2022, proyecciones) y normativa vigente (Código de la Democracia; Asamblea Nacional) | Sin URL registrada: INEC; Registro Oficial/CNE; sitio de la Asamblea | no consta | no consta | no consta | `fuente-ecuador` |

Europeas: los agregados de results.elections.europa.eu no traen sección; no hace falta bajarlos.

## Alternativa
Si el administrador del entorno permite los hosts `centrodedescargas.cnig.es` y `www.mapa.gob.es`, la prioridad 1
(salvo OSM) se descarga desde la nube sin pasos manuales.
