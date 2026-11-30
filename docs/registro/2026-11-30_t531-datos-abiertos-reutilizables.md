## 2026-11-30 — T-531 — Datos abiertos reutilizables: descriptor de máquina, validador y guion (E-4)

- Causa: el paquete de `datos_abiertos/` solo traía su `INDEX.json` propio, README y fichas: sin descriptor estándar, sin datos
  estructurados de conjunto de datos y sin los votos por partido de T-476 (#1045). Un tercero no podía validarlo ni pintar una
  provincia sin leer otros documentos.
- Cambio: `herramientas/paquete_datos_abiertos.py` 1.0.0. `empaquetar DIR` (sobre un paquete materializado con los GeoJSON) añade
  `votos/` (votos por partido y composición de T-476), `datapackage.json` (Frictionless: CC BY 4.0, fuentes Interior e INE con su
  licencia acreditada por `licencias_fuentes.py` de T-530, 106 recursos con bytes, sha256 y esquema de tabla), un bloque
  `application/ld+json` (schema.org Dataset con URL y sha256 de cada fichero) en `index.html` y `pintar_provincia.py`
  (`herramientas/pintar_provincia.py`: 9 líneas, solo biblioteca estándar, escribe un SVG). `validar DIR` (stdlib) comprueba sha256 y
  bytes contra el disco y contra `INDEX.json`, columnas del esquema, distritos 1..K de cada GeoJSON, votos y JSON-LD.
- Pruebas: `tests/test_t531_paquete_datos_abiertos.py` (7: válido; un byte cambiado; JSON-LD ausente; distritos 0..K-1; guion pinta 3
  distritos; 52×2 recursos; sha256 literal de nac01). En local con los 52 GeoJSON reales (`generar_datos_abiertos.py
  --materializar`): `validar` sin errores y `frictionless validate datapackage.json` (5.21.0) sin errores en los 106 recursos;
  `pintar_provincia.py nac28` dibuja los 59 distritos de Madrid.
- Riesgos: no cambia huellas ni exige 00. No se toca `generar_datos_abiertos.py` ni la P40: el descriptor y el JSON-LD se escriben
  en una copia, no en `datos_abiertos/` de main (que no lleva los GeoJSON). Pendiente, fuera de esta tarea: que la P40 los incluya
  (toca generador y workflow) y el DOI (publicar). La versión del paquete sale de `INDEX.json` (1.1.0); un paquete con distinto
  contenido y la misma versión no se distingue: el DOI lo resolverá. Autonómicas (E-4) no incluidas: solo hay 52 provincias.
