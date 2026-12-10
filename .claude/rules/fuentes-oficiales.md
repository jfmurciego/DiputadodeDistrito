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

## Lecciones 08-09/12 (T-757…T-775; Coordinador)
- Observatorio vasco: la web viva republicó `data/` con otro sha (mismo contenido reserializado) y sirve ya otra provincia en `01.json`; los sha fijados están en el espejo R2 (312/312 distintos del sitio). Identifica la provincia por el prefijo de sección de 10 cifras (`s[:2]`), nunca por las primeras siglas; pseudo-secciones declaradas (CERA) y clave desconocida falla cerrado. El Paso A baja de R2 por clave+sha (`historico_campana._bajar_r2_primero`, núcleo reutilizable); sin R2 el sitio solo con sha fijado. Antes de aplicar «R2 primero» a todos los bajadores comprueba cuáles descargan (2 de 4 no).
- P76 (`subir_fuentes_r2.seleccionar_piezas`) solo sube el grupo padrón: añadir entradas a `fuentes_r2.json` no las sube y las con `origin_url` del Observatorio rompen el filtro del ps1 del propietario (t356/t530). El Observatorio autonómico lo fija P77 en su primera ejecución (D-291, clave D-188 sin sufijo). Deuda T-760: grupo nuevo + ps1.
- Tablas `equivalencia_seccionado_ine_<año>_a_2023`: solo listan secciones que cambian; cobertura = «en tabla O en mapa 2023». El seccionado de ene-AAAA ya trae fusionadas secciones que votaron en nov-AAAA-1: se rellena con la fila de la tabla del seccionado anterior (T-85, sin geometría). M07 declara lo no asignado en `result_only_sections` (no en `unassigned_sections`). Deuda: 13 secciones de 2011-11 sin seccionado nov-2011 fijado; votos verificables con `auditar_equivalencia_votos.py --verificar` y el espejo R2.
- Zenodo: la serie es 24093967; el concepto sale de `doi_concepto` del informe del job de depósito, no del plan; «Registrar el DOI» SKIPPED en real es por diseño (T-678, D-52).
- Un release puede tener solo el asset (sin MANIFIESTO.json): `gh api repos/<r>/releases/tags/<tag> --jq '.assets[].name'` antes de depender de él; el id del «asset» que da un chat puede ser el del release.
- Lecciones 09/12 (T-775 a T-782; Coordinador): el camino «época» (`contrato_historico_epoca.py electoral`, D-125) casa los votos por id con el seccionado de la época y NO lee ninguna tabla año→2023 (esa solo la usa el camino «mapa 2023»): antes de arreglar una tabla de equivalencia mira qué camino lee la P00 de esa época. Una sección con votos y sin geometría en el seccionado de la época (1205002001 de nac12, 523 votos) se reparte a la sucesora del donante más cercano con `asignar_sin_seccionado` (T-396); los donantes 2012 a 2022 llegan a `fuentes/seccionados/` por `bajar_fuentes.sh` y el Censo 2011 también cuando el contrato lo lista. Los votos perdidos de una época se miden por ids del espejo ausentes del seccionado (`contrato_historico_epoca.py votos-sin-geometria`), no por la tabla. D-158 (provincias de 2011-11 apartadas por votos) se mide contra el 0,1 %; la puerta decide con el tope D70 en votos: un «PASS» en seco no la levanta. Desde la nube no hay INE ni R2: la medición de seccionados la hace el Operador desde Actions; un «pendiente de subir» de `fuentes_r2.json` puede estar obsoleto (inventario P74).
- Lecciones 10/12 (T-779 a T-787; Coordinador): (1) 2011-11: las cinco provincias apartadas por votos (D-158) tenían excepciones D70 en votos; con el reparto de votos sin geometría a la sucesora (T-780) y el Censo 2011 como donante (T-781), cuatro dan 0 votos perdidos y pasaron a LISTA por D-298; Alicante (M04 `ENTRADA_MUNICIPIO_NO_CONEXO` en 03014, isla de Tabarca) sigue apartada. Un «PASS» en seco de una apartada no levanta D-158: lo decide el propietario. (2) El ensayo en seco ejecuta UNA fila: para N provincias, N lanzamientos. (3) `SIN_ANIO` de aut08 y aut11 no es un año que falte: el Observatorio no tiene votos por sección de esas dos y no hay vía de reagregación; ningún MANIFEST guarda el sha de la tabla de homologación, así que el AL_DIA de P77 no puede activarse hasta que `preparar` lo estampe (nunca a mano). (4) La poda de R2 (ola 2, T-760) fija el sha de la lista en SHA256_APROBADO.txt y p70_resolver: esa fijación es la aprobación del propietario (en el chat del Planificador) y el borrado real exige además su frase en el chat del Operador y las dos puertas de GitHub.
