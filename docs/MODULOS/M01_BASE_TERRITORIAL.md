# M01 — Preparar base territorial y población

## Propósito
M01 convierte dos fuentes oficiales heterogéneas —cartografía censal y población— en la **unidad territorial canónica del procedimiento**. Su producto no es «1.463 secciones»: son las 1.463 entidades censales individualizadas, con identificador CUSEC normalizado, atributos administrativos, población y geometría.

## Por qué existe
Todo lo posterior opera sobre secciones. Si una sección falta, se duplica, tiene población incorrecta o CUSEC ambiguo, el error se propaga a adyacencias, grafo, distritos y resultados electorales. M01 aísla la ingestión pesada del algoritmo iterativo y permite reutilizar una base estable.

## Entradas
Cartografía, población y, opcionalmente, una tabla de comunidades de interés. El adaptador comarcal usa exclusivamente `Municipio código` normalizado a cinco dígitos, equivalente al prefijo municipal de `CUSEC_KEY`; nunca une por nombre.

## Transformaciones
Filtra Aragón antes de cargar innecesariamente toda España; normaliza CUSEC a 10 dígitos; filtra población por año/sexo total/edad total; asocia población por CUSEC; conserva atributos administrativos y geometría.

## Producto canónico
`aragon_2025_m01_secciones_poblacion.geojson.zip`: una feature por sección, con geometría y atributos. La capa auditable añade `M01/secciones.csv`, que expone todas las filas y atributos no geométricos. `PRODUCTOS.json` identifica el GeoJSON por ruta, bytes y SHA-256.

## Validaciones mínimas
CUSEC no nulo y único; población asociada; provincias declaradas; hash de fuentes conocido. Si `io.input.comarcas.enabled` está activo, se rechazan códigos municipales inválidos, asignaciones comarcales contradictorias y, por defecto, cualquier municipio sin cobertura. El informe M01 registra total, coincidencias, faltantes y ratio de cobertura.

## Códigos de sección cambiados (M01 7.3.0, T-666c)
Una sección de la población sin geometría no se descarta ni se rellena: pasa por `deslinde.entradas.reconciliar_codigos` (`ENTRADA_CODIGO_CAMBIADO`). Solo se renombra con una fila 1:1 de la tabla oficial del INE que declare el contrato en `modulo_01_preparar_base_territorial.tabla_equivalencias_secciones` (`json` con fuentes y sha256, `columna_origen`, `columna_destino`); sin tabla, sin fila 1:1, con destino sin geometría o con dos poblaciones en un destino, M01 para con el código. El informe lista los renombrados (`codigos_reconciliados`). Ejemplo: 2523403001 (Tremp, 2023/2024) → 2523401002 (2025/2026).

## Muestra de la población (M01 7.3.1, T-714)
El separador de la población se detecta con una muestra de 4096 bytes decodificada con un decodificador incremental estricto (`ddd_core.lectura_texto.leer_muestra`): un carácter multibyte partido por el límite queda fuera de la muestra (Toledo, «sección» en los bytes 4092-4096); un byte ajeno a la codificación declarada sigue parando.

## Reutilización
M01 pertenece a la preparación M01-M03. En ejecución iterativa no se recalcula si la clave de preparación coincide; la ejecución debe referenciar explícitamente la preparación reutilizada y hacer accesible su producto.
