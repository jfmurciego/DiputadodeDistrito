# M03 — Construir grafo territorial

## Propósito
M03 convierte M01+M02 en el **contrato matemático del territorio**: cada sección es un nodo con población y cada adyacencia es una arista.

## Por qué existe
Separa GIS de optimización. M04 y M05 no deberían volver a interpretar polígonos para saber conectividad; deben trabajar contra un grafo estable, pequeño, versionable y verificable.

## Entradas
Secciones con población de M01 y aristas de M02.

## Producto canónico
El grafo contiene arrays completos `nodes` y `edges`. Cada nodo conserva identificador y población y, cuando M01 los aporta, `COMARCA_CODIGO` y `COMARCA_NOMBRE`. Esos atributos no crean, eliminan ni penalizan aristas: son evidencia transportada, no una restricción del optimizador.

## Validaciones
Todos los nodos tienen CUSEC y población; todas las aristas apuntan a nodos existentes; se contabilizan aislados; se conserva la suma de población de M01.

## Por qué está antes de M04
M04 necesita una estructura de conectividad determinista para crecer distritos contiguos. Cambiar el motor de distritación no debe cambiar el territorio de entrada.

## Longitud de frontera (M03 7.6.0, T-297)
Cada arista del grafo conserva `shared_border_m` de M02 7.4.0 (si falta, no se inventa). La conectividad y las auditorías no cambian.

## Lectura del GeoJSON (M03 7.7.1, auditoría M-A8-18)
M03 lee el GeoJSON de M01 con `ddd_core.lector_geodatos.leer_geodatos`, la misma función que usan M02 y M06 (antes cada uno llevaba su copia de `_gpd_read_file`): pyogrio y, si falla, geopandas con su motor por defecto. Cada lectura deja una línea en el registro de la ejecución (la salida de errores) con el lector que abrió el fichero y, si pyogrio cae, por qué; con `DDD_LECTOR_GEODATOS_CRUZADO=1` se leen los dos lectores y la ejecución para si difieren (apagado por defecto). El grafo y el informe son los mismos bytes que con 7.7.0 salvo `version`.

## Validar antes de escribir (M03 7.7.0, auditoría P33)
M03 evalúa los motivos que lo paran (acreditación topológica obsoleta, componentes administrativos acreditados inválidos, provincias o municipios desconectados con su `require_*` activo) ANTES de escribir nada. Si alguno falla no escribe el grafo ni el informe, borra los de una ejecución anterior en el mismo destino y escribe solo `<informe>_fallido.json` (el informe de siempre más `status: FAILED`, `failure` y `graph_written: false`; `<grafo>_informe_fallido.json` si el contrato no declara `out_report`) antes de terminar con el mensaje de siempre. Con una ejecución correcta se borra un `_fallido.json` anterior. El grafo y el informe se escriben a `<salida>.tmp` y se mueven con `os.replace`: una excepción a mitad de la escritura no deja un fichero parcial ni un `.tmp` huérfano. Con entradas válidas el grafo y el informe son los mismos bytes que con 7.6.0 salvo `version`. El diagnóstico de bloqueo de `p20-distritos.yml` busca por contenido (`module: "03"`) bajo el directorio de caché y de ejecución, así que lee también el informe fallido.

## Secciones multiparte (medición, M-A2-13)
Una sección cuya geometría es un `MultiPolygon` es un único nodo del grafo aunque sus partes estén separadas: «grafo conexo» no implica contigüidad geométrica. `motor/herramientas/auditar_secciones_multiparte.py` solo MIDE (por provincia: secciones con más de una parte, partes y distancia máxima entre partes de una misma sección); no cambia ninguna regla de contigüidad, que es decisión del propietario. Con los datos del repositorio reproduce Soria (9 de 218 secciones multiparte, 227 partes) con `motor/ejemplos/soria_2025/datos/`; las cifras de Baleares (46 de 674; 837 partes) y Madrid (15 de 4.518; 4.536 partes) son las medidas por la auditoría del 18-12 sobre el seccionado nacional (`motor/inputs/seccionado_2025.zip`, sha256 `55c9da7e34d3bb3cb725400c35b58e72f4db2ea8321ef91237a89e708d2dbcc4`) y no están fijadas en ningún test porque la imagen de CI no lleva ese fichero.
