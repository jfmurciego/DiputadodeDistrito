# M02 — Construir adyacencias territoriales

## Propósito
M02 transforma la cartografía de M01 en una relación explícita de vecindad entre secciones. El producto son **todas las aristas CUSEC↔CUSEC**, no un contador.

## Por qué existe
La contigüidad de un distrito no puede decidirse por apariencia visual ni por proximidad de centroides. Debe existir una relación topológica reproducible que indique qué unidades pueden transferirse entre distritos y qué conjunto permanece conectado.

## Entrada
GeoJSON canónico de M01.

## Criterio vigente
Lo fija cada contrato en `modulos.modulo_02_construir_adyacencias` y M02 no inventa la longitud mínima: si `min_shared_border_m` falta, se detiene; en un territorio continental productivo debe ser mayor que 0. Lo que declaran los contratos vigentes:

- **Predicado `contact`.** Dos secciones son vecinas si sus geometrías se intersecan, la frontera que comparten (longitud de la intersección de sus contornos) mide al menos `min_shared_border_m` y, o solo se tocan por el borde, o se solapan en un área de como máximo `max_precision_overlap_area_m2`. Si un contrato no declara `predicate`, el código usa `touches`; `touches` e `intersects` se aceptan con la misma longitud mínima, pero ningún contrato vigente los usa; cualquier otro valor detiene M02.
- **`min_shared_border_m`: 1,0 m.** Un contacto por un vértice, o por menos de 1,0 m de borde, no crea arista.
- **`max_precision_overlap_area_m2`: 1,0 m²** (2,0 m² en nac21 y congreso350_huelva; 0,025 m² en aut02). Tolera el solape de precisión entre dos secciones que comparten frontera; un solape mayor descarta la pareja.
- **CRS de trabajo (`working_crs`):** EPSG:3035 (ETRS89-extended / LAEA Europe) en la mayoría de contratos y EPSG:25830 (ETRS89 / UTM 30N) en el resto; si el contrato no lo declara, M02 usa EPSG:25830. La frontera compartida se mide en ese CRS, así que una pareja cercana al umbral de 1,0 m puede quedar a uno u otro lado si cambia el CRS.
- Sin buffer ni simplificación (`buffer_m` y `simplify_m` valen 0,0 en todos los contratos).

Casos (con `min_shared_border_m` 1,0 y `max_precision_overlap_area_m2` 1,0):

| Caso | ¿Arista? |
|---|---|
| Se tocan en un solo vértice | No |
| Comparten un borde de 0,99 m | No |
| Comparten un borde de 1,00 m | Sí |
| Se solapan 5 m² | No |
| Se solapan 0,5 m² y comparten 1,0 m de borde | Sí |
| No se intersecan | No |

El índice espacial genera un superset de candidatos; todos sus resultados se ordenan de forma estable y se comprueban topológicamente. `max_candidates` se conserva por compatibilidad de configuración, pero no trunca la enumeración ni puede eliminar contactos válidos.

## Producto canónico
`<territorio>_<año>_m02_adyacencias.jsonl` (por ejemplo, `nac22_2025_m02_adyacencias.jsonl`). Cada línea es una arista real `{u, v, edge_type}`; desde M02 7.4.0 (T-297), las geométricas llevan además `shared_border_m`, la longitud en metros (3 decimales) de la frontera compartida en el CRS de trabajo, la misma que decide la adyacencia (la usa la frontera cortada de D8). El número de relaciones depende del territorio y consta en el informe de M03 (`edges`). La ejecución publica el JSONL completo en `M02/adyacencias.jsonl` y su identidad en `PRODUCTOS.json`.

## Validaciones
CUSEC de ambos extremos debe existir en M01; no se permiten auto-aristas; la pareja se canonicaliza para no duplicar A-B/B-A; el número de aislados se verifica en M03.

## Escritura atómica (M02 7.5.1, auditoría P33)
El JSONL se escribe a `<salida>.tmp` y se mueve con `os.replace` (`ddd_core.escritura_atomica`): una excepción a mitad de la escritura no deja un JSONL parcial ni pisa el anterior. Las aristas, su orden y los bytes son los de 7.5.0.

## Lectura del GeoJSON (M02 7.5.3, auditoría M-A8-18)
M02 lee el GeoJSON de M01 con `ddd_core.lector_geodatos.leer_geodatos`, la misma función que usan M03 y M06 (antes cada uno llevaba su copia de `_gpd_read_file`): pyogrio y, si falla, geopandas con su motor por defecto. Cada lectura deja una línea en el registro de la ejecución (la salida de errores), `[lector_geodatos] <fichero>: leído con pyogrio (filas=N)`, o, si pyogrio cae, el lector que abrió el fichero y por qué cayó pyogrio. Con `DDD_LECTOR_GEODATOS_CRUZADO=1` se leen los dos lectores y la ejecución para si difieren en columnas, tipos, CRS, filas, valores o geometrías; apagado por defecto (duplicaría el coste de la lectura). El GeoDataFrame leído, las aristas, su orden y los bytes del JSONL son los de 7.5.2.

## Textos de las pasarelas (M02 7.5.2, auditoría)
`ddd_core.config.load_params_yaml` resuelve como ruta contra la raíz del contrato cualquier cadena con «/» o con extensión conocida, también un texto libre como el `source` de una pasarela. M02 lo copiaba así al JSONL, con la ruta absoluta del checkout delante, y la huella del JSONL y la del grafo de M03 de 19 territorios dependían del directorio de ejecución. Desde 7.5.2 los textos de cada pasarela (`source`, `reason`…) se escriben tal como los declara el contrato: `texto_declarado` quita la raíz de delante y deja igual lo que no cuelga de ella. Las aristas, su orden y su número no cambian.

## Huecos cartográficos (M02 7.5.0, T-666c, P31)
En los territorios continentales sin particiones físicas, M02 llama a `deslinde.entradas.normalizar_huecos` (`ENTRADA_HUECO`): une los componentes de cada provincia por los huecos más cortos ≤ `TOLERANCIA_HUECO_M` y los escribe como `cartographic_gap` (uno ya declarado en el contrato no se repite). La tolerancia es única y vive en Deslinde; hoy está sin activar (None, D-275) porque 15 comunidades no se han podido medir con la edición de su seccionado, así que la salida no cambia y los dos enlaces de Burgos siguen declarados en sus contratos.

## Reutilización
Solo debe recalcularse si cambia la geometría, el conjunto de secciones o el criterio de adyacencia. No depende del algoritmo de distritación ni de las elecciones.
