# T-532 · DOI por versión publicada (diseño; sin código ni lanzamientos)

VERSIÓN: 1.0.1 · FECHA: 2026-12-02 · ESTADO: propuesta para el propietario (T-661, D-262) · ANTERIOR: legacy/docs/DISENO_T532_DOI_POR_VERSION_v1.0.0_20261202.md
CAMBIOS 1.0.1 (T-678): el DOI de la serie es 10.5281/zenodo.24448721 (CITATION.cff, README); 24093967 era la serie antigua de Huesca. El sandbox reparte DOI 10.5072/…, no 10.5281/….
Criterio de origen: D-217, bloque 3; informe de T-509, apartado 4. No cambia P40, P50 ni Zenodo: solo describe.

## Qué es
Que cada versión publicada de los mapas pueda citarse con un DOI propio e inmutable (hoy solo existe el DOI de la serie,
`10.5281/zenodo.24448721`, que resuelve a la última), y que las fuentes en que se apoya (INE, Interior) queden fijadas con su sha256.
Sirve para que un estudio cite «la versión que usé» y se pueda comprobar que no ha cambiado.

## Qué hay hoy
- P50 (job `zenodo`, `herramientas/zenodo_deposito.py`) ya deposita una **nueva versión de la serie** por cada paquete firmado
  `ddd-<territorio>-v<versión>.tar.gz`, y Zenodo asigna a cada una un DOI de versión (`doi`) además del de concepto (`conceptdoi`);
  el informe del depósito los devuelve (`zenodo_deposito.py:346`).
- Lo que **no** hay: (1) una tabla versión publicada → DOI de versión que lea la web; (2) la versión publicada en el visor (P40,
  `_sitio/actual.json`) no está ligada al depósito de Zenodo; (3) las fuentes llevan sha256 en `datos/datos_abiertos/INDEX.json` pero
  sin DOI propio (los datos oficiales no son nuestros: no se les puede dar DOI nuestro, solo citarlos y fijar su huella).

## Cómo se haría (tres piezas pequeñas, en este orden)
1. **Registro versión → DOI.** P50, tras depositar con éxito, escribe `configuracion/doi_versiones.json`
   (`{territorio, version, doi, concepto, fecha, sha256 del paquete}`) con un commit del bot. Solo se añade, nunca se reescribe.
2. **Cita en la web.** El pie de cada mapa y `docs/citar.html` leen ese JSON y muestran «Cita esta versión: doi:…»; si la versión no
   tiene DOI aún, no muestran nada (no se inventa). `CITATION.cff` sigue con el DOI de la serie.
3. **Fuentes fijadas.** `NOTA_FUENTES.md` (ya en el depósito) lista, por fuente, URL oficial, fecha de descarga y sha256 de
   `datos/datos_abiertos/INDEX.json`; el paquete de Zenodo lleva esa lista. Se cita la fuente oficial, sin DOI propio.
Prueba de aceptación (verificable): tras una P50 en sandbox, `doi_versiones.json` contiene la versión con un DOI `10.5281/zenodo.*`
que resuelve en sandbox, y un test falla si una versión publicada con paquete no tiene su fila.

## Qué pasa si no se hace
Se sigue citando la serie: el DOI resuelve a la última versión, así que una cita antigua apunta a datos que han cambiado. Los
estudios no pueden reproducirse contra «su» versión sin buscar el paquete a mano.

## Qué decide el propietario
| # | Decisión | Recomendación |
|---|---|---|
| 1 | ¿DOI por **cada** publicación en el visor (P40) o solo por las que pasan por P50 (versiones «citables»)? | Solo P50: P40 publica a menudo y Zenodo tiene cupo y exige versionado ordenado |
| 2 | ¿Se escribe `doi_versiones.json` en el repositorio (commit del bot) o en R2? | Repositorio: auditable; es una línea por versión |
| 3 | ¿La web muestra el DOI de versión junto al de la serie? | Sí, ambos |
| 4 | ¿Cuándo? El plan lo deja «tras las dos primeras semanas» del corte a Cloudflare (D-250) | Mantener ese orden: el pie de la web cambia con el corte |
| 5 | ¿Pasar a Zenodo real (no sandbox)? Acción de publicación: exige su frase (D-52) | Fuera de este diseño |

Riesgo: tocar P50 y `zenodo_deposito.py` son ficheros compartidos y de publicación; la implementación pide turno al Coordinador y
no se lanza ningún depósito sin permiso. Coste: una PR pequeña (piezas 1-2) y otra de texto (pieza 3); 0 € de infraestructura.
