# M06 — Consolidar y describir distritos

## Versión vigente
**7.2.7 — Lector de geodatos único con registro del lector usado**.

**7.2.7 (auditoría 2026-12-18; M-A8-18).** M06 lee el GeoJSON de M05 con `ddd_core.lector_geodatos.leer_geodatos`, la misma función que usan M02 y M03 (antes cada uno llevaba su copia de `_gpd_read_file`): pyogrio y, si falla, geopandas con su motor por defecto. Cada lectura deja una línea en el registro de la ejecución (la salida de errores) con el lector que abrió el fichero y, si pyogrio cae, por qué; con `DDD_LECTOR_GEODATOS_CRUZADO=1` se leen los dos lectores y la ejecución para si difieren (apagado por defecto). Los productos son los mismos bytes que con 7.2.6 salvo `version` del diagnóstico.

**7.2.6 — ZIP determinista · estado estructural honesto (`checks_run`) · aviso de tolerancia**.

**7.2.6 (auditoría 2026-12-18; M-A4CERT-06, -16, -15).** (1) El ZIP de GeoJSON es determinista: fecha fija 1980-01-01, un miembro, atributos fijos y escritura atómica (`.tmp` + `os.replace`); con las mismas entradas salen los mismos bytes y el diagnóstico registra en `geojson_sha256` el sha256 del GeoJSON interno (`sections`, `districts`), que un tercero puede comprobar sin depender del contenedor. Los ZIP ya publicados no cambian. (2) `structural_status` deja de ser el literal «PASS» y pasa a «MATERIALIZED»: los productos se escribieron y pasaron las comprobaciones listadas en `checks_run` (ver «Qué comprueba M06»). `estado_produccion` acepta «PASS» (diagnósticos de M06 ≤ 7.2.5) y «MATERIALIZED» (que exige `checks_run` no vacía). (3) `tolerance_conformance` mide cuántos distritos quedan fuera de la tolerancia objetivo del contrato y cuáles (con su desviación relativa); no cambia ningún veredicto. (4) El `print` final toma la versión del diagnóstico.

**7.2.5 (T-687, D-268).** Con el certificado de la escalera que M04 deja junto a su salida (`motor/ddd_core/escalera_d268.py`), el distrito que contiene el municipio del peldaño ② queda sin techo (`population_cap_exempt=True`); el diagnóstico lleva `escalera_d268`. Sin certificado nada cambia; uno mal formado o ligado a otro plan para M06.

## Propósito
M06 transforma la asignación interna producida por M05 en **entidades distritales auditables**. No optimiza, no mueve secciones y no cambia `district_id`. Su responsabilidad es materializar, medir, describir y validar una solución ya cerrada antes de incorporar resultados electorales u otros atributos posteriores.

Esta separación es obligatoria: si M06 pudiera corregir población o contigüidad, se perdería la trazabilidad entre optimización y publicación.

## Entradas
La entrada canónica es el GeoJSON de secciones generado por M05. Debe contener al menos identificador de sección, distrito y población; puede conservar además provincia, municipio, CUDIS y metadatos de unidades M04.

## Productos
M06 genera cuatro familias de producto:

1. **Resumen poblacional por distrito**: población, target, diferencia absoluta y relativa, ratio población/target, suelo, techo, cumplimiento duro y cumplimiento de tolerancia.
2. **Catálogo distrital auditable**: una fila por distrito con población, secciones, municipios, provincias y métricas geométricas.
3. **Composición territorial exacta**: una fila por sección con su distrito y atributos administrativos suficientes para reconstruir la asignación sin abrir GIS.
4. **Productos GIS**: GeoJSON de secciones con asignación final y GeoJSON disuelto con una geometría por distrito.

## Catálogo distrital
El catálogo incluye, cuando los campos existen en la fuente:
- `district_id`;
- `district_pop`;
- `target`;
- diferencia y desviación relativa;
- `population_target_ratio`;
- suelo y techo poblacionales;
- cumplimiento de límites duros y tolerancia;
- número de secciones;
- número/códigos/nombres de municipios;
- número/códigos/nombres de provincias;
- número/códigos/nombres de comunidades de interés, cuando existen;
- superficie en km²;
- perímetro en km;
- compacidad Polsby–Popper;
- centroide en CRS métrico;
- bounding box;
- CRS métrico utilizado.

El CRS para métricas es configurable. Castilla y León CYL-05 utiliza `EPSG:3035`, evitando que el módulo dependa de una zona UTM concreta y permitiendo su reutilización europea.

## Composición territorial
El CSV de composición conserva una fila por sección y permite responder exactamente a la pregunta «¿qué secciones forman este distrito?». Incluye `CUSEC_KEY`, `district_id`, población y, cuando están disponibles, provincia, municipio, comarca, CUDIS, `ddd_unit_id` y `ddd_closed_urban`.

## Invariantes duras
M06 debe abortar si incumple cualquiera de estas condiciones configuradas:
- identificadores de sección únicos;
- K esperado;
- conservación exacta de filas;
- conservación exacta de población;
- ausencia de violaciones poblacionales duras heredadas;
- provincia única por distrito cuando el contrato territorial lo exige;
- catálogo con una fila por distrito;
- composición con una fila por sección.

La puerta territorial CYL-05 añade además una comparación externa M05↔M06: el mapa `CUSEC_KEY → district_id` debe ser idéntico antes y después de consolidar.

## Qué comprueba M06
El diagnóstico (`ddd.m06-population-diagnostic/1.0`) lista en `checks_run`, en orden, lo que ESA ejecución comprobó y dio por bueno; una comprobación que el contrato no activa no consta:
`input_geometries_valid` (CRS definido; geometrías no nulas, no vacías y válidas), `required_columns_present`, `section_population_valid` (enteros no negativos), `section_ids_unique`, `expected_districts` (solo con `expected_districts` y `strict_expected_k`), `single_province_per_district` (solo con `require_single_province_per_district` y columna de provincia), `composition_conserves_rows_and_population` y `catalog_conserves_population_and_k`.

M06 **no** comprueba contigüidad, disciplina municipal ni que el universo y la población de las secciones coincidan con el grafo M03: eso lo hacen `validar_ejecucion` y el verificador independiente. Por eso `structural_status` es «MATERIALIZED» y no «PASS». Los límites de población (suelo y techo) y la tolerancia objetivo se miden y se registran (`population_conformance`, `tolerance_conformance`); no abortan M06.

## Por qué estas métricas
Población mide equilibrio; composición proporciona trazabilidad; municipio y provincia describen coherencia administrativa; área, perímetro y compacidad ayudan a detectar formas territorialmente aberrantes; centroide y bounding box facilitan inspección GIS y automatización posterior.

## Denominación humana
La denominación del distrito no pertenece todavía a M06. Se incorporará únicamente cuando exista una capa fiable de barrios/toponimia y reglas explícitas de denominación. No se inventarán nombres mediante «ejes» urbanos ni heurísticas no auditadas.

## Evolución
M06 puede incorporar densidad, población por municipio, continuidad municipal, comarca, cabecera y métricas geométricas adicionales sin alterar la identidad básica del distrito ni asumir responsabilidades de M05.
