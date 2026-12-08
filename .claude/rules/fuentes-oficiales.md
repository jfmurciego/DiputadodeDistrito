---
paths:
  - "motor/herramientas/adquirir_fuentes_oficiales.py"
  - "motor/herramientas/espejo_*.py"
  - "motor/herramientas/subir_fuentes_r2.py"
  - "motor/herramientas/reagregacion_autonomicas.py"
  - "motor/orchestracion/espejo_*.json"
  - "motor/orchestracion/fuentes_r2.json"
  - "archivo/docs/ESTUDIOS/T683_*/**"
  - "archivo/docs/ESTUDIOS/T691_*/**"
---

# Fuentes oficiales y espejos

- El INE (OGC) cambia en cada respuesta solo el `timeStamp` de primer nivel: dos descargas se comparan sin ese campo, se
  sube la primera tal cual con su sha256 real y la huella normalizada sale de `espejo_ine_ogc.huella_normalizada` (una sola
  función). Da 4xx/5xx intermitentes también desde una red doméstica. Toda lectura OGC recorre `rel=next` y compara
  `numberMatched` (T-689); antes se aceptaba una página parcial.
- Desde la nube el INE no manda el intermedio FNMT y el proxy bloquea www.cert.fnmt.es: nunca desactivar TLS; van por el
  espejo que el propietario sube desde su ordenador (guion fijado a SHA + `Get-FileHash`, primera pasada `-SoloBajar`;
  PowerShell 5.1 solo ASCII y token por stdin sin CRLF). La nube no ejecuta PowerShell: tests con stubs de curl/gh.
- Una edición de seccionado, un release (`fuente-ine-ogc-secciones-<edición>`) y un guion con `-Edicion`/`EDICION`; las ediciones que usa algún territorio salen de `catalogo_procedencia.json` (`espejo_ine_ogc.py cobertura`; un hueco es un error). Variables de PowerShell que solo difieren en mayúsculas son la misma; en zsh `for x in $VAR` no divide.
- Ceuta y Melilla son 51001 y 52001 en el ZIP municipal de Interior; los ids del BOE salen de su API, nunca de memoria. Un
  cuadre con CERA derivado solo vale con condiciones independientes (D-274). Una comunidad sin filas de bloques se aparta
  con motivo, no rompe la P75 (T-692).
- Una procedencia escrita a mano en un MANIFEST la pisa el generador de otro origen: la guarda va en la función que
  escribe, por destino; un espejo pasa a oficial solo comparando su sha256 con el del original publicado.
