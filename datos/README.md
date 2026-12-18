# Datos

datos — los datos de entrada y los resultados: censo, votos y mapas.

Incluye las fuentes oficiales y su catálogo, los resultados electorales, los distritos calculados y los datos abiertos por provincia.
Cada fichero lleva su huella digital para poder comprobar que no se ha alterado.

Carpetas:

- `datos/abiertos/`: paquete de datos abiertos por provincia (CC BY 4.0): fichas, resultados de 2023, `INDEX.json` con las huellas y `cobertura_epoca.json` con la cobertura por elección anterior. Su `README.md` describe cada fichero.
- `datos/distritos/`: nombres, informes por provincia y su `MANIFEST.json`.
- `datos/esquemas/`: esquemas JSON de los contratos y productos.
- `datos/fuentes/`: ficheros de las fuentes oficiales de cada territorio y su catálogo (`catalogo_oficial.yaml`).
- `datos/homologacion_siglas/`: tablas que reúnen las siglas de un mismo partido entre elecciones.
- `datos/publicado/`: el panel (`datos/publicado/dashboard/`) tal como se publica.
- `datos/resultados/`: votos por distrito de cada territorio (un CSV por territorio y su `MANIFEST.json`) y, en `datos/resultados/historico/`, los de las elecciones generales de 2011 a 2023 reagregados a los distritos vigentes; su `MANIFEST.json` contrasta cada elección con el resultado oficial del BOE solo en los partidos del BOE cuya sigla coincide con la de la reagregación (`partidos_comparados`); los que no coinciden (`sin_homologar`, p. ej. por siglas distintas o truncadas) no se comparan, de modo que una parte de los votos oficiales de cada provincia queda fuera del contraste y `ok: true` no la cubre. Esa lista está, por provincia y elección, en el campo `oficial.sin_homologar` de cada bloque `cuadre` de ese `MANIFEST.json`.

Procedencia de los votos: los de 2023 proceden del Ministerio del Interior (resultados por mesa); los de 2011 a 2019 vienen de una fuente de terceros (Observatorio Electoral de las Naciones) y se contrastan con el BOE, no con Interior.
