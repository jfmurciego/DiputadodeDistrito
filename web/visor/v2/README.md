<!--
Nombre: Visor v2 (vista previa privada)
Versión: 1.0.1
CAMBIOS 1.0.1 (T-750, D-293): rutas de la mudanza de la raíz (cambio mecánico y de pruebas; sin cambio de comportamiento).
Fecha: 2026-12-07
Anterior: legacy/visor/v2/README_v1.0.0_20261108.md
Alcance: visor/v2/ (T-109, D-24)
Estado: candidato
Cambios/motivo: fichero nuevo; implementa la especificación documentacion/ARQUITECTURA/visor_v2/
Anterior: ninguna (fichero nuevo)
-->

# Visor v2 · vista previa privada

Implementa `documentacion/ARQUITECTURA/visor_v2/LEEME.md`. **No está enlazado ni publicado**: la v1 (`web/visor/`, `web/visor/nacional/`) sigue igual
hasta que el propietario apruebe esta versión.

## Verla (Mac, zsh), desde la raíz del repositorio en la rama de la PR
```
python3 -m http.server 8000
```
y abrir `http://localhost:8000/visor/v2/` (con `?edit=1` aparece «Editar textos»). `visor/v2/` se queda en la raíz y se agrupará en `web/` en la fase 2 (lo usa `ddd_ensemble`). Alternativa, un solo fichero que se abre con doble clic:
`python3 visor/v2/construir_vista_previa.py ~/Desktop/visor_v2.html` (necesita internet para MapLibre).

## Datos
- `datos/provincias.json` y `datos/comunidades.json`: geometría INE (CC BY 4.0, espejo del Observatorio) de la maqueta, con dos
  correcciones: se quitaron 156 polígonos vacíos (rompían MapLibre) y se recolocó Ávila (estaba desplazada −5,6° / −6,6°; encaja en su
  hueco con IoU 0,9999). Votos y escaños = `motor/configuracion/resultados_oficiales_congreso_2023.csv` (BOE-A-2023-18907), comprobados
  contra la maqueta: 52 provincias sin diferencias, 350 escaños y 407 distritos.
- La geometría provincial propia del proyecto no está versionada (solo los GeoJSON de distritos, que no se versionan);
  las pestañas Nacional y Elecciones incrustan el visor de producción `../nacional/`.
- Textos: `web/textos.md` (`## clave`), vacío hasta que lo escriba el propietario; los huecos solo se ven con `?edit=1`.

## Capa de secciones censales (T-119)
Chip «Secciones»: se activa solo si la publicación trae `datos/secciones/INDEX.json`; elige una provincia y colorea cada sección por su
distrito (ficha: sección, municipio, población, distrito). La generan `motor/herramientas/generar_secciones_visor.py` y el job de publicación
(seccionado INE 2025 de `motor/inputs/partes`, sha256 verificado, unido a `motor/datos/composicion/congreso_*.csv`); no se versiona. En local:
`python3 motor/herramientas/generar_secciones_visor.py --seccionado motor/inputs/seccionado_2025.zip --salida visor/v2/datos/secciones`.
Algunas secciones de la composición no existen en el seccionado 2025 y salen sin geometría (`sin_geometria` en el INDEX).

## Vista Territorial y selector (T-119 PR-C)
Selector «Vista: Electoral / Territorial» en la portada (Congreso). Territorial no usa resultados: colorea cada provincia por la mayor
desviación de un distrito respecto a la media y, al elegir una provincia, lista sus distritos (población, objetivo, desviación, techo,
suelo/exención, secciones y municipios con topónimo español) y activa la capa de secciones. Datos: `motor/herramientas/generar_territorial_visor.py`
(M06 de `datos_abiertos` con sha256 de `INDEX.json`, nombres de `datos/distritos/`), generados en la publicación; sin ellos el botón queda «sin datos».
