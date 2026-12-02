# M02 — Construir adyacencias territoriales

## Propósito
M02 transforma la cartografía de M01 en una relación explícita de vecindad entre secciones. El producto son **todas las aristas CUSEC↔CUSEC**, no un contador.

## Por qué existe
La contigüidad de un distrito no puede decidirse por apariencia visual ni por proximidad de centroides. Debe existir una relación topológica reproducible que indique qué unidades pueden transferirse entre distritos y qué conjunto permanece conectado.

## Entrada
GeoJSON canónico de M01.

## Criterio vigente
Predicado `touches`, CRS métrico ETRS89/UTM 30N, sin buffer ni simplificación y sin longitud mínima de frontera configurada. El índice espacial genera un superset de candidatos; todos sus resultados se ordenan de forma estable y se comprueban topológicamente. `max_candidates` se conserva por compatibilidad de configuración, pero no trunca la enumeración ni puede eliminar contactos válidos.

## Producto canónico
`aragon_2025_m02_adyacencias.jsonl`. Cada línea es una arista real `{u, v, edge_type}`; desde M02 7.4.0 (T-297), las geométricas llevan además `shared_border_m`, la longitud en metros (3 decimales) de la frontera compartida en el CRS de trabajo, la misma que decide la adyacencia (la usa la frontera cortada de D8). En la base vigente contiene 4.293 relaciones. La ejecución publica el JSONL completo en `M02/adyacencias.jsonl` y su identidad en `PRODUCTOS.json`.

## Validaciones
CUSEC de ambos extremos debe existir en M01; no se permiten auto-aristas; la pareja se canonicaliza para no duplicar A-B/B-A; el número de aislados se verifica en M03.

## Reutilización
Solo debe recalcularse si cambia la geometría, el conjunto de secciones o el criterio de adyacencia. No depende del algoritmo de distritación ni de las elecciones.

## Normalización de huecos cartográficos (7.5.0, T-666b, P31)
Si, tras las aristas geométricas y las pasarelas declaradas, una provincia de un territorio continental sigue partida,
M02 la une por los huecos más cortos que no superen la tolerancia única de Deslinde
(`deslinde.entradas.TOLERANCIA_HUECO_M`), con aristas `cartographic_gap` que llevan su distancia (`gap_m`). Nunca se
aplica a territorios con particiones físicas (islas). Una provincia conexa no recibe ninguna arista. La tolerancia
está sin activar (None): se activa solo si, medida en las 52 provincias y las 19 comunidades, crea exactamente los
huecos declarados hoy. Sin activar, la salida es la de 7.4.0 byte a byte.
