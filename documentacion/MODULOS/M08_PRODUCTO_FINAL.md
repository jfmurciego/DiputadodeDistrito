# M08 — Integrar producto electoral territorial

**Versión:** 1.1.0 (código M08 7.3.1; M-A5-10)
**Estado:** vigente — R039
**Anterior:** `archivo/legacy/docs/M08_PRODUCTO_FINAL_v1.0.0.md`

## Propósito
M08 une la entidad territorial consolidada de M06 con el resultado electoral agregado de M07. No recalcula ni fronteras ni votos. Sirve para cualquier territorio: nada de este documento es propio de un territorio concreto; los nombres de fichero y el número de distritos salen del contrato del territorio.

## Entradas
GeoJSON distrital M06 y resumen electoral M07 (rutas `in_district_geojson` e `in_district_summary_csv` del contrato, o las salidas de M06 y de M07), más el informe de reconciliación de M07 (`reconciliacion.json`). M08 solo consume una reconciliación aprobada (`PASS`, `PASS_WITH_DECLARED_EXCEPTIONS` o `PASS_WITH_UNDECLARED_LOSS`); no comprueba la conservación de votos, que es de M07.

## Productos
El GeoJSON final (un `.geojson.zip` con un único `.geojson`), con una feature por distrito, su geometría y sus atributos electorales; su ruta es `out_districts_with_results_geojson` del contrato (el nombre lo fija el territorio, no el módulo). Cada distrito lleva `electoral_data_status`: `AVAILABLE` o `NO_MATCHING_ELECTION_SECTIONS`. El contenido (el GeoJSON) sale igual con las mismas entradas y el mismo nombre de salida, pero el archivo ZIP completo no es reproducible byte a byte mientras M08 no fije las fechas de sus entradas: se escribe con `archive.write` y conserva la hora de modificación del fichero temporal, así que dos ZIP con el mismo contenido escritos con segundos de diferencia tienen sha256 distinto; para comparar dos productos hay que comparar el GeoJSON de dentro, no el sha256 del ZIP. `M08/distritos_resultados.csv`: todos los atributos no geométricos del producto final para inspección tabular (lo escribe `motor/herramientas/generar_outputs_auditables.py`).

## Auditoría
`district_id` es la clave de unión: se normaliza la forma entera equivalente (`7.0` pasa a `7`) y un identificador nulo, vacío o duplicado falla. Los distritos del resumen electoral deben ser exactamente los de M06, sin uno más ni uno menos: el número de entidades es el de distritos del territorio (K del contrato), nunca una cifra fija. La única excepción es un distrito sin resultados cuando todas sus secciones están declaradas solo-mapa (`map_only`) en la reconciliación de M07; queda marcado `NO_MATCHING_ELECTION_SECTIONS`, y una excepción declarada que ya no se necesita también falla. La geometría debe ser idéntica a M06; M08 solo añade atributos electorales. La validación final se conserva separadamente en `VALIDACION.json`.

## Uso
Es el producto consumible por GIS, cartografía web, análisis electoral y publicación. La separación permite distinguir con precisión qué parte procede de la distritación y qué parte del escrutinio.
