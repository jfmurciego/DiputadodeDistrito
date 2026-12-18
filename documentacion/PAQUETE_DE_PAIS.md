<!--
PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Paquete de país: esquema, paquete de España y límites
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: fichero nuevo.
MOTIVO: M-A9GOB-07 (auditoría del 18-12-2026, escala mundial): dejar escrito cómo se describe un país, qué hace falta para añadir otro y qué está hecho de verdad.
ANTERIOR: ninguna (fichero nuevo)
-->
# Paquete de país

Un **paquete de país** (`ddd-country-pack/1.0`) declara como datos lo que el motor necesita saber de un país: cómo se llama la unidad territorial y
su clave, qué niveles administrativos hay, qué columnas se leen, de qué fuentes y en qué CRS vienen los datos. Hoy existe un paquete, el de España,
**derivado del contrato vigente**: no cambia nada del motor. Nace para que un segundo país se pueda describir sin tocar `ddd_core` y para que
M-A9GOB-19 sustituya los literales españoles de M01-M06 por roles.

## Qué hay

| Pieza | Ruta |
|---|---|
| Esquema (JSON Schema) | `motor/configuracion/esquemas/country_pack.schema.json` |
| Paquete de España | `paises/es/pack.yaml` |
| Carga y validación | `motor/ddd_core/country_pack.py` (PyYAML y biblioteca estándar; sin `jsonschema`, que no está en los locks) |
| Pruebas | `pruebas/tests/test_paquete_de_pais.py` |

Cada país vive en `paises/<código ISO 3166-1 alfa-2 en minúsculas>/pack.yaml`. `country_pack.cargar_pack_de_pais("ES")` lo lee y lo valida; si
algo falla lanza `CountryPackError` con la lista de errores y la ruta de cada campo (por ejemplo `pack.unit.key.width: vale 11 y la suma de las
anchuras de sus niveles es 10`). Sin paquete válido no hay objeto: no hay modo «a medias».

## Cómo se describe un país

| Sección | Contenido |
|---|---|
| `country` | código ISO, nombre en español, idiomas de los nombres de las fuentes e idioma de los topónimos que muestra el proyecto. |
| `unit` | la unidad indivisible (en España, la sección censal): rol semántico (`kind`, el `unit_id_role` del contrato), columna normalizada (`id_field`, rol `unit_id`), columna de origen (`source_id_field`) y la **estructura de la clave** (`key`: alfabeto, anchura total y niveles con su anchura; es la `SectionKeySpec` de M-A2-18). |
| `levels` | niveles administrativos de arriba abajo: `admin1` y `admin2` obligatorios, `admin3` opcional. Cada uno declara su rol semántico (`admin_level_N_role` del contrato), sus columnas (`adminN_id`, `adminN_name`), qué niveles de la clave lo forman (`key_levels`, siempre un prefijo) y para qué sirve (`uses`: unidad de reparto de K, barrera dura, disciplina municipal). |
| `population` | patrón del nombre de la columna de población (`runtime.population_field`; M01 la llama `POP_<año>`). |
| `sources` | población y geometría: proveedor, formato, cadencia, columnas, CRS de la geometría, dónde se guarda la huella (`sha256_in_contract`: en el contrato de cada territorio) y, si existe, la entrada del catálogo `datos/fuentes/catalogo_oficial.yaml`. El año de la edición no va en el paquete: cambia cada año y lo declara cada contrato (`meta.source_population_year`, `meta.source_section_year`; M01 para si el filtro de población lo contradice). |
| `crs` | CRS de la geometría de entrada y CRS métrico por defecto de M02/M06. |
| `electoral` | reglas electorales como datos o marcadas `not_implemented`. El motor no las lee (`consumed_by_engine` es siempre `false` en 1.0). |

El paquete **no fija ningún criterio del motor**: suelo, techo, K, fórmula de reparto, atomicidad, tolerancias y exenciones siguen en el contrato y
en la política (`motor/configuracion/politica_generacion_territorial_2025.yaml`), que decide el propietario.

### Reglas entre campos (las comprueba `country_pack.py`)

Además del esquema, se rechaza un paquete si: la anchura total de la clave no es la suma de la de sus niveles; un nivel administrativo no es un
prefijo de la clave o no abarca más que el anterior; dos roles usan el mismo nombre de columna; `toponym_language` no está en `languages`; el CRS de
`crs.source` no coincide con el de la geometría; la columna de nivel 1 de la geometría no se llama como el campo `admin1_id` (M01 no renombra
columnas administrativas); dos niveles declaran el mismo uso; el directorio no se llama como el código ISO. Un código sin comillas como `NO` (Noruega)
lo lee YAML como booleano: el validador lo detecta y avisa de que va entre comillas.

## El paquete de España

Está derivado de `motor/territorios/nac22/config/nac22_2025.yaml` y del código de M01, M03 y M06, con la procedencia de cada valor en comentarios.
Lo esencial:

- Clave de sección de **10 cifras = 2 + 3 + 2 + 3** (provincia, municipio, distrito censal, sección); `CUMUN` (5 cifras) = provincia + municipio y
  `CUDIS` (7 cifras) = hasta el distrito censal. Fuente: `motor/herramientas/crosswalk_nacional.py` y la salida real de M01 de Aragón
  (`motor/territorios/aut02/resultados/ejecuciones/gh-34592470470-1/M01/secciones.csv`: `2201901001` → `22`, `22019`, `2201901`).
- Roles: `unit_id` = `CUSEC_KEY` (origen `CUSEC`), `admin1_id` = `CPRO` (nombre `NPRO`), `admin2_id` = `CUMUN` (nombre `NMUN`), `admin3_id` = `CUDIS`.
- Población: `POP_<año>`. Los contratos vivos usan `POP_2023`, `POP_2024` y `POP_2025`; el nombre es heredado y no siempre es el año del dato (en nac22, `POP_2023` guarda población de 2025).
- CRS: geometría en `EPSG:4326` (colección OGC del INE), métrico `EPSG:3035` (M02 trabaja en `EPSG:25830` en unos pocos contratos).

`test_paquete_de_pais.py` comprueba que el paquete coincide con lo que M01-M06 leen hoy: las columnas y roles del contrato de nac22, el vocabulario
de **todos** los contratos vivos de `motor/territorios/*/config/`, los valores por defecto y las anchuras que fija el código de M01 y M03 (leído por
AST), la estructura de la clave y los nombres de columna contra las 1463 secciones de la salida real de M01 de Aragón, el catálogo de fuentes y los
350 escaños oficiales.
Si un módulo empieza a nombrar una columna del INE que el paquete no declara, la prueba falla.

## Qué hace falta para añadir un país

1. Crear `paises/<iso>/pack.yaml` (copiar el de España como plantilla) y validarlo con `country_pack.cargar_pack(ruta)`.
2. Tener datos: geometría de la unidad mínima con su clave y población compatible, de fuentes oficiales con licencia y huella (el contrato de cada
   territorio guarda el sha256). No se escriben datos oficiales de memoria.
3. **Lo que el pack no resuelve todavía** (el trabajo real está aquí): M01-M06 siguen leyendo `CPRO`, `CUMUN`, `CUSEC`, `CUSEC_KEY` y la clave de 10
   cifras como literales del código, y los ids de territorio `nacNN`/`autNN` son los de la tabla maestra de España (`motor/configuracion/notacion_territorial.csv`). Un país con otros nombres o con otra clave no corre
   hasta que M-A9GOB-19 lea los roles del contrato. Tampoco está el adaptador «tabla larga → ancho» de la población, el CRS métrico por territorio
   ni el catálogo de territorios generado por país.

## Qué está implementado y qué no

| Tema | Estado |
|---|---|
| Esquema, validación y paquete `es` | Implementado y probado. |
| Equivalencia del paquete `es` con M01-M06 | Probada (ver arriba). |
| Uso del paquete por M01-M06 | **No implementado**: ningún módulo importa `country_pack` (lo comprueba la prueba) y por eso no entra en ninguna huella. Es M-A9GOB-19. |
| Alfabeto de clave distinto de cifras | No implementado (`charset` solo admite `digits`; M01 normaliza con dígitos). |
| Niveles administrativos por encima de `admin1` (comunidad autónoma, `CCA`) | No modelados. |
| Particiones de islas (`DDD_PARTITION`, `DDD_MUNICIPALITY_PARTITION`) | Fuera del paquete: son una función de M04, no un campo del país. |
| Reglas electorales (asignación de escaños, voto exterior, doble vuelta) | **No implementado** (`not_implemented`); hoy viven en `motor/herramientas/` y en los contratos electorales. De la cámara solo se declaran los escaños y la circunscripción, y se comprueban contra el dato oficial. Es M-A9GOB-20 y el perfil de país electoral M-A5-19. |
| Textos del visor por idioma | No implementado. |
| Segundo país (real o sintético «Cuadrícula») | No existe; es M-A9GOB-17. |

## Relación con otros documentos

- `documentacion/CONTRATO_TERRITORIO.md` §10 (internacionalización) pide mapear los conceptos a roles genéricos: el paquete es ese mapa, y
  `territory_contract.unit_id_role`, `admin_level_1_role` y `admin_level_2_role` de los contratos son los `kind` del paquete.
- `documentacion/ARQUITECTURA_MULTI_TERRITORIO.md` describe el «Nivel E — internacional» como aspiración; este paquete es su primer paso verificable.
- Seguimiento, fuera de esta entrega: **M-A9GOB-19** (M01-M06 leen los roles del contrato con el sha256 de M06 idéntico en nac22, nac51 y aut02;
  invalida checkpoints y huellas M05/N08, `.claude/rules/huellas.md`), **M-A9GOB-17** (país sintético de extremo a extremo) y **M-A9GOB-20** (reglas
  electorales e idioma tras interfaces).
