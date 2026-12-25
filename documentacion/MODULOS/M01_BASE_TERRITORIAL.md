# M01 — Preparar base territorial y población

**Código activo:** M01 v7.4.1

## Propósito
M01 convierte dos fuentes oficiales heterogéneas —cartografía censal y población— en la **unidad territorial canónica del procedimiento**. Su producto no es un contador de secciones: son las entidades censales individualizadas de cada territorio, con identificador CUSEC normalizado, atributos administrativos, población y geometría.

## Por qué existe
Todo lo posterior opera sobre secciones. Si una sección falta, se duplica, tiene población incorrecta o CUSEC ambiguo, el error se propaga a adyacencias, grafo, distritos y resultados electorales. M01 aísla la ingestión pesada del algoritmo iterativo y permite reutilizar una base estable.

## Entradas
Cartografía, población y, opcionalmente, una tabla de comunidades de interés. El adaptador comarcal usa exclusivamente `Municipio código` normalizado a cinco dígitos, equivalente al prefijo municipal de `CUSEC_KEY`; nunca une por nombre.

## Transformaciones
Filtra las provincias declaradas en el contrato (`province_codes`) antes de cargar innecesariamente toda España; normaliza CUSEC a 10 dígitos; filtra población por año/sexo total/edad total; asocia población por CUSEC; conserva atributos administrativos y geometría.

## Producto canónico
`<territorio>_<año>_m01_secciones_poblacion.geojson.zip` (por ejemplo, `nac22_2025_m01_secciones_poblacion.geojson.zip`): una feature por sección, con geometría y atributos. La capa auditable añade `M01/secciones.csv`, que expone todas las filas y atributos no geométricos. `PRODUCTOS.json` identifica el GeoJSON por ruta, bytes y SHA-256.

## Validaciones mínimas
CUSEC no nulo y único; población asociada; provincias declaradas; hash de fuentes conocido. Si `io.input.comarcas.enabled` está activo, se rechazan códigos municipales inválidos, asignaciones comarcales contradictorias y, por defecto, cualquier municipio sin cobertura. El informe M01 registra total, coincidencias, faltantes y ratio de cobertura.

## Códigos de sección cambiados (M01 7.3.0, T-666c)
Una sección de la población sin geometría no se descarta ni se rellena: pasa por `deslinde.entradas.reconciliar_codigos` (`ENTRADA_CODIGO_CAMBIADO`). Solo se renombra con una fila 1:1 de la tabla oficial del INE que declare el contrato en `modulo_01_preparar_base_territorial.tabla_equivalencias_secciones` (`json` con fuentes y sha256, `columna_origen`, `columna_destino`); sin tabla, sin fila 1:1, con destino sin geometría o con dos poblaciones en un destino, M01 para con el código. El informe lista los renombrados (`codigos_reconciliados`). Ejemplo: 2523403001 (Tremp, 2023/2024) → 2523401002 (2025/2026).

## Muestra de la población (M01 7.3.1, T-714)
El separador de la población se detecta con una muestra de 4096 bytes decodificada con un decodificador incremental estricto (`ddd_core.lectura_texto.leer_muestra`): un carácter multibyte partido por el límite queda fuera de la muestra (Toledo, «sección» en los bytes 4092-4096); un byte ajeno a la codificación declarada sigue parando.

## Contenedor determinista del GeoJSON (M01 7.4.0, auditoría P12)
El ZIP del GeoJSON lleva un solo miembro con fecha 1980-01-01 00:00:00, sistema de origen Unix, permisos 0644 y DEFLATE de nivel 6: dos ejecuciones con las mismas entradas dan los mismos bytes, también separadas en el tiempo. Se escribe a `<salida>.tmp` y se mueve con `os.replace` (un fallo a mitad no pisa el ZIP anterior). El informe registra `geojson_member` y `geojson_sha256`: el sha256 del GeoJSON interno es la identidad del contenido (los bytes del ZIP dependen además de la versión de zlib).

## Comprobación de `source_baseline` (M01 7.4.0)
Tras unir la población, M01 compara el nº de secciones y la suma de población con `validation.source_baseline.target_section_count` y `validation.source_baseline.population_total`. Si difieren, o si el valor declarado no es un entero positivo, para con `BASELINE_MISMATCH` y no escribe salida. Si una clave no está declarada no falla: avisa y deja `baseline no declarado` en `source_baseline_check` del informe, que lleva siempre lo contratado y lo observado.

## Clave de sección estricta (M01 7.4.0)
La clave de sección son 10 dígitos (provincia 2, municipio 5, distrito 2, sección 3) tomados del texto, también del formato del padrón («4200101001 Abejar sección 01001»). Con otra longitud no hay clave y M01 para con `SECTION_ID_INVALID`: ya no se recorta (`'04001010011'`) ni se rellena con ceros (`'040010100'`). El relleno de ceros solo vale en una columna numérica del seccionado, donde el cero inicial se pierde al guardarla como entero. `normalize_section_key(x, strict=False)` devuelve el comportamiento anterior para herramientas ajenas a producción.

## Año del campo de población
`population_field` conserva su nombre. En 52 contratos del Congreso guarda la población de 2025 en `POP_2023`; el informe añade `population_field_year` (el año de `meta.source_population_year`) para que el nombre no se lea como el año del dato.

## Escritura atómica (M01 7.4.1, auditoría P33)
El informe se escribe, igual que el ZIP, a `<salida>.tmp` y se mueve con `os.replace` (`ddd_core.escritura_atomica`): una excepción a mitad de la escritura no deja un fichero parcial, no pisa el anterior y no deja un `.tmp` huérfano. Los bytes son los de 7.4.0 salvo `version`.

## Reutilización
M01 pertenece a la preparación M01-M03. En ejecución iterativa no se recalcula si la clave de preparación coincide; la ejecución debe referenciar explícitamente la preparación reutilizada y hacer accesible su producto.
