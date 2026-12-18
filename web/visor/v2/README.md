<!--
Nombre: Visor v2
Versión: 1.0.2
CAMBIOS 1.0.1 (T-750, D-293): rutas de la mudanza de la raíz (cambio mecánico y de pruebas; sin cambio de comportamiento).
CAMBIOS 1.0.2 (M-A6-05): estado real: se publica en /v2/ y el mapa V4 usa sus activos; las órdenes de «Verla» y de la capa de secciones usan las rutas actuales (`web/visor/v2/`).
Fecha: 2026-12-18
Anterior: archivo/legacy/visor/v2/README_v1.0.1_20261218.md
Alcance: visor/v2/ (T-109, D-24)
Estado: candidato
Cambios/motivo: fichero nuevo; implementa la especificación documentacion/ARQUITECTURA/visor_v2/
Anterior: ninguna (fichero nuevo)
-->

# Visor v2

Implementa `documentacion/ARQUITECTURA/visor_v2/LEEME.md`. **Se publica en `/v2/`** con cada publicación (P40 copia `web/visor/v2/`, sin este README ni `construir_vista_previa.py`,
y `web/textos.md` como `v2/textos.md`) y el mapa V4 usa sus activos (`vendor/maplibre-gl/`, `galeria/`). La v1 (`web/visor/`, `web/visor/nacional/`) no cambia.

## Verla (Mac, zsh), desde la raíz del repositorio en la rama de la PR
```
python3 -m http.server 8000
```
y abrir `http://localhost:8000/web/visor/v2/` (con `?edit=1` aparece «Editar textos»). Alternativa, un solo fichero que se abre con doble clic:
`python3 web/visor/v2/construir_vista_previa.py ~/Desktop/visor_v2.html` (necesita internet para MapLibre).

## Datos
- `datos/provincias.json` y `datos/comunidades.json`: geometría INE (CC BY 4.0, espejo del Observatorio) de la maqueta, con dos
  correcciones: se quitaron 156 polígonos vacíos (rompían MapLibre) y se recolocó Ávila (estaba desplazada −5,6° / −6,6°; encaja en su
  hueco con IoU 0,9999). Votos y escaños = `motor/configuracion/resultados_oficiales_congreso_2023.csv` (BOE-A-2023-18907), comprobados
  contra la maqueta: 52 provincias sin diferencias, 350 escaños y 407 distritos.
- La geometría provincial propia del proyecto no está versionada (solo los GeoJSON de distritos, que no se versionan);
  las pestañas Nacional y Elecciones incrustan el visor de producción `../nacional/`.
- Textos: `web/textos.md` (`## clave`): solo `pieTexto` (aviso de medición de visitas) tiene texto; el resto lo escribe el propietario y los huecos solo se ven con `?edit=1`.

## Capa de secciones censales (T-119)
Chip «Secciones»: se activa solo si la publicación trae `datos/secciones/INDEX.json`; elige una provincia y colorea cada sección por su
distrito (ficha: sección, municipio, población, distrito). La generan `motor/herramientas/generar_secciones_visor.py` y el job de publicación
(seccionado INE 2025 de `motor/inputs/partes`, sha256 verificado, unido a `motor/datos/composicion/congreso_*.csv`); no se versiona. En local:
`python3 motor/herramientas/generar_secciones_visor.py --seccionado motor/inputs/seccionado_2025.zip --salida web/visor/v2/datos/secciones`.
Algunas secciones de la composición no existen en el seccionado 2025 y salen sin geometría (`sin_geometria` en el INDEX).

## Vista Territorial y selector (T-119 PR-C)
Selector «Vista: Electoral / Territorial» en la portada (Congreso). Territorial no usa resultados: colorea cada provincia por la mayor
desviación de un distrito respecto a la media y, al elegir una provincia, lista sus distritos (población, objetivo, desviación, techo,
suelo/exención, secciones y municipios con topónimo español) y activa la capa de secciones. Datos: `motor/herramientas/generar_territorial_visor.py`
(M06 de `datos_abiertos` con sha256 de `INDEX.json`, nombres de `datos/distritos/`), generados en la publicación; sin ellos el botón queda «sin datos».
