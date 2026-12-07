# T-581 — Año de población y seccionado de los distritos del Congreso de 2026 (diseño)

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ANTERIOR: ninguna (fichero nuevo)
ESTADO: diseño para aprobación del propietario. No cambia configuración, código ni datos.
DECISIÓN DE PARTIDA: D-231 — el año de población es «el mismo de los datos oficiales».

## Qué pasa hoy
Los mapas de distritos de las 52 provincias (nac01…nac52) se trazan con la población por sección y el seccionado
INE de 2023 (p. ej. `motor/territorios/nac42/config/fuentes_oficiales.yaml`: `population_year: 2023`, `section_year: 2023`,
`motor/inputs/seccionado_2023.zip`). Las 52 filas nacNN de `motor/configuracion/preparacion_legislatura_vigente.yaml` declaran
2023/2023. Con la elección de 2026 registrada, la ejecución completa «desde el principio» da
`TEMPORAL_CONTRACT_BLOCK` (T-570, plan en seco del 30-11): `validate_matrix` de
`motor/herramientas/resolver_preparacion_legislatura.py` (l. 795-796) exige que los años requeridos de población y
seccionado sean el año electoral, y las filas siguen en 2023. La herramienta de T-568 (`vigente_congreso_2026.py`)
cambia la identidad electoral de esas filas, pero no lo territorial (lo dice su «NO HACE»).

## 1. Cifras oficiales que usa el reparto de 2026 (acreditado)
- El RD 806/2026 (BOE-A-2026-20742; XML descargado el 30-11, sha256 `5e1ae58f…cb565e`, igual al de
  `elecciones_generales_2026.yaml`) solo dice, en su art. 3.1, que el número de diputados se fija «en aplicación del
  artículo 162» de la LOREG y lo detalla en el anexo. **No cita ninguna cifra ni fecha de población.**
- La población es la de las cifras oficiales vigentes al convocar: **RD 1117/2025, de 3 de diciembre
  (BOE-A-2025-25362), referidas al 1 de enero de 2025**. Están transcritas en
  `motor/configuracion/poblacion_oficial_provincias_2025-01-01.csv` (sha256 del XML `c557f393…ae3d69`, total 49.114.494).
- Prueba independiente (T-129, `archivo/docs/NOTA_T129_CENSO_Y_REPARTO_2026.md`, `tests/test_reparto_art162.py`): con esas
  cifras, el reparto del art. 162 reproduce el anexo en 52/52 circunscripciones (Madrid 38, Cádiz 8…).
- Conclusión con D-231: **año de población = 2025 (referencia 1-1-2025).**

## 2. Qué hay de 2025 en el repositorio y en R2
| Dato | Repositorio | R2 (`datos/abiertos/INDEX.json`) | Fuente oficial y acceso desde la nube (comprobado 30-11) |
|---|---|---|---|
| Cifras oficiales por provincia 1-1-2025 | Sí, CSV con sha256 del BOE | No aplica | boe.es, accesible |
| Población por sección 2025 (INE 65034, «Censo anual de población») | No para las nacNN (sus paquetes son 2023). Solo recortes autonómicos en `archivo/docs/AUDITORIAS/F04_F10_20261009/*/65034.csv.zip` | No: solo distritos y resultados de 2023 | `https://www.ine.es/jaxiT3/files/t/csv_bdsc/65034.csv`, HTTP 200 (más de 632 MB). Trae los periodos 2025 **y ya también 2026** (total 2025: 49.128.297; 2026: 49.618.622). La preparación la descarga en vivo y guarda la huella en el recibo |
| Seccionado 2025 | No para las nacNN | No | `https://www.ine.es/prodyser/cartografia/seccionado_2025.zip`: 60.298.555 bytes, sha256 `55c9da7e34d3bb3cb725400c35b58e72f4db2ea8321ef91237a89e708d2dbcc4`, capa `SECC_CE_20250101`. Colección OGC `Secciones_2025`, publicada |
| Seccionado 2026 | Solo su huella, en `motor/configuracion/equivalencia_seccionado_ine_2026_a_2023.json` (sha256 `3132a7ea…5ed2`) | No | `seccionado_2026.zip`, HTTP 200 (última modificación 23-03-2026). Sin colección OGC `Secciones_2026` |

**Hallazgo que condiciona el criterio de aceptación.** La población por sección del INE (65034) no es la cifra
oficial del padrón (RD 1117/2025): son operaciones distintas. Comparación de 2025 por provincia (descarga parcial del
30-11, 14 provincias completas):

| Prov. | RD 1117/2025 | 65034 (provincia) | Diferencia |
|---|---|---|---|
| 01 Álava | 342.161 | 341.961 | −200 |
| 03 Alicante | 2.030.037 | 2.033.566 | +3.529 |
| 04 Almería | 773.577 | 770.554 | −3.023 |
| 07 Baleares | 1.237.480 | 1.249.844 | +12.364 (1,0 %) |
| 08 Barcelona | 5.983.325 | 5.959.941 | −23.384 (0,39 %) |
| 11 Cádiz | 1.257.041 | 1.261.420 | +4.379 |

Coinciden 0 de 14. En las 14, la suma de las secciones sí es exactamente el total provincial de 65034. España:
+13.803 (T-129). Por tanto, la suma de las secciones **nunca** coincidirá con la cifra del decreto sin retocar los
datos (ver duda B).

## 3. Cambios de configuración y contratos (para la tarea de implementación)
1. `motor/configuracion/preparacion_legislatura_vigente.yaml`, 52 filas nacNN (`territorial`): año requerido 2026 para
   población y seccionado; año seleccionado 2025; desfase 1; `population_reference_date: '2025-01-01'`;
   `section_reference_label: 'Secciones_2025'`; razón que cite D-231 y el RD 1117/2025. **Va en la misma entrega que
   las 104 filas de T-568**: si la elección pasa a 2026 y lo territorial no, la matriz no valida (es el bloqueo actual).
2. Regla del motor que choca con D-231: `validate_matrix` obliga a elegir el año requerido si figura como disponible en
   la evidencia temporal (`evidencia_disponibilidad_fuentes_territoriales_2026-09-30.json` dice que 2026 no existe). Hoy
   el INE ya publica 2026 por sección: si se refresca esa evidencia, el motor exigirá 2026. Para que la regla sea
   D-231 y no la fecha de la evidencia, la decisión se registra como excepción territorial, igual que la pareja F10
   2025/2025 de Andalucía, Aragón y Castilla y León (`motor/configuracion/decisiones/f10_referencia_territorial_2025_2026.json`,
   que el motor ya valida: exige 2026→2025 en población y seccionado, `Secciones_2025` y estado de correspondencia
   electoral). Añadir las nacNN a esa decisión, o a una D-231 equivalente, es un cambio de configuración. Si el
   motor lee los territorios de esa lista desde el JSON, no hace falta tocar código; si no, es un cambio de motor y
   necesita su propio criterio.
3. `motor/territorios/nacNN/config/fuentes_oficiales.yaml` (52): `population_year`, `section_year` y `source_year` 2025;
   `motor/inputs/seccionado_2025.zip`. Los recibos y el catálogo de preparación los escribe la preparación al ejecutarse.
4. Correspondencia de secciones para los resultados de 2026: los votos por mesa de 2026 vienen con las secciones
   electorales de 2026. Hoy solo existe la equivalencia 2026→2023 (D-65). Hace falta otra, 2026→2025, generada con
   el mismo método a partir de los dos ZIP oficiales (los dos se pueden descargar desde la nube) y con su huella.
5. Sin cambios: K de los distritos (N06 ya usa 65034 de 2025: 407, Cádiz 11, opción A del 09-11), suelo, techo,
   atomicidad, escaños 2026 y los gemelos `congreso350_*`. Hay que volver a comprobar las exenciones de suelo
   municipales y las particiones por islas con la población de 2025: un caso estructural puede aparecer o dejar de serlo.
6. Huellas: cambiar la fuente territorial invalida los puntos de control y las huellas de las 52 provincias
   (`.claude/rules/huellas.md`). Modo necesario: «Generar desde fuente» o «desde el principio», no «Reutilizar».

## 4. Textos de la web
Los cuatro sitios dicen hoy: «Los distritos de las generales de 2026 están trazados con el padrón y el seccionado de
2023; se actualizarán con el padrón de 2025.»
- `web/visor/nacional/nacional.js:18` (`NOTAS_ELECCION`)
- `visor/v2/v2.js:88` (`NOTAS_ELECCION`)
- `web/visor/v3/index.html:68` (`#padron-note`)
- `web/visor/v4/mapa/index.html:82` (`#padron-note`)

`tests/test_t206_texto_padron_2026.py` fija ese literal: cambia en la misma PR. Texto propuesto (decide el
propietario): «Los distritos de las generales de 2026 están trazados con la población por sección del INE a 1 de enero
de 2025 y el seccionado de 2025, el año de las cifras oficiales con que se repartieron los escaños.» El texto nuevo se
publica a la vez que los mapas nuevos, no antes.

## 5. Efecto en los mapas
Cambian los 52 mapas de distritos: otra población y otras secciones. Con ellos cambian los nombres y comunidades de
interés de cada provincia, los resultados por distrito, los GeoJSON de `datos/abiertos/` y el visor. Todo entra en
la **misma regeneración** que los resultados de 2026: una campaña de 52 ejecuciones completas desde fuente, con su
ficha D-52. La ficha `2026-11-29_noche-generales.md` usa «Reutilizar» sobre los mapas de 2023 y no cubre esto.

## 6. Dudas que solo decide el propietario
- **A. Año del seccionado.** (a) 2025, el mismo año que la población: la población 65034 de 2025 está dada sobre las
  secciones de 1-1-2025, se cruza sin estimar y los resultados de 2026 pasan por la equivalencia 2026→2025.
  (b) 2026, el seccionado de la elección: no hay población de 2025 sobre esas secciones, así que habría que
  repartirla con una estimación propia. Mi criterio técnico: (a). Población y seccionado de años distintos solo es
  posible si la población se reparte de unas secciones a otras, y eso es un dato estimado, no oficial.
- **B. Qué significa «coincide con la cifra oficial».** La suma por secciones (INE 65034) nunca es igual a la del
  RD 1117/2025 (hasta un 1 % en las 14 provincias comprobadas). Opciones: (1) exacta frente al total provincial de 65034 de 2025, con la
  diferencia frente al RD registrada y acotada por una tolerancia que fije el propietario; (2) reescalar las
  secciones hasta la cifra del RD (cuadra exacto, pero altera el dato oficial; no lo recomiendo).
- **C. Cómo se fija 2025.** Como decisión registrada (D-231, igual que la pareja F10), no congelando la evidencia
  temporal del 30-09. Si no, cuando se refresque la evidencia, el motor pasará solo a 2026.
- **D. Resultados de 2026 sobre secciones de 2025.** ¿Se acepta que la parte sin correspondencia cuente como pérdida
  acotada en la conciliación de resultados (`ACCEPTED_M07_RECONCILIATION`, como Aragón, Andalucía y Castilla y León)
  o se bloquea hasta tener la equivalencia acreditada?
- **E. Orden.** ¿Se publican antes los resultados de 2026 sobre los mapas de 2023 (ficha actual) y se regenera
  después, o se espera a la regeneración con 2025?

## Criterio de aceptación de la implementación
1. Con la configuración nueva y el registro electoral de 2026 (receta de `tests/test_t568_vigente_2026.py`), el plan
   de la ejecución completa «desde el principio» de una provincia (piloto nac42, Soria) no se bloquea: ni
   `TEMPORAL_CONTRACT_BLOCK` ni error de matriz, `population_year_selected = 2025`, `section_year_selected` = el año que
   decida A, y acción de adquisición. Las 52 filas nacNN validan con `validate_matrix`.
2. Población: la suma de la población por sección de cada provincia coincide con la cifra oficial según la variante que
   elija el propietario en B. Los valores esperados son los literales de
   `motor/configuracion/poblacion_oficial_provincias_2025-01-01.csv` (sha256 del XML `c557f393…`) y, en la variante 1, el
   total provincial de 65034 de 2025 con la huella de su recibo. Nunca se recalculan con el código que se prueba.
3. Los cuatro textos de la web y `tests/test_t206_texto_padron_2026.py` llevan el texto aprobado.
4. Sin lanzar nada: la comprobación es el plan en seco y los tests.
