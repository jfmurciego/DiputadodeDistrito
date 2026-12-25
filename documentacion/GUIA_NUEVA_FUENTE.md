<!--
PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0
NOMBRE DE VERSIÓN: Guía para añadir una fuente electoral o un país de prueba
FECHA: 2026-12-20
ESTADO: candidato
CAMBIOS: 1.1.0 — M-A1-06: la licencia de una fuente nueva incluye clasificar su proveedor en `PROVEEDORES` de `licencias_fuentes.py` y, si el paquete de datos abiertos parte de ella, nombrarla en `_licencias_fuentes` de `paquete_datos_abiertos.py`. 1.0.0 — fichero nuevo.
MOTIVO: M-A1-17 (auditoría del 18-12-2026, C10 generalidad y C4 pruebas): cada fuente nueva copiaba la plantilla de otra sin saber qué ficheros tocar ni qué se le exige; esta guía lo deja escrito y medido.
ANTERIOR: archivo/legacy/docs/GUIA_NUEVA_FUENTE_v1.0.0_20261220.md
-->
# Añadir una fuente electoral o un país de prueba

Esta guía dice qué ficheros se tocan, en qué orden y qué hace falta para que la CI lo acepte. Describe **lo que existe hoy**; donde un paso aún
obliga a tocar código específico de España lo dice con el hallazgo que lo documenta (P17-xx, `pruebas/tests/test_pais_sintetico_m01_m06.py`).
No cambia ningún criterio del motor (suelo, techo, K, atomicidad, tolerancias, exenciones).

## 1. Una fuente electoral nueva (un adaptador): 6 ficheros

Un **adaptador** convierte un fichero de un origen (SQLite, ZIP de ancho fijo, CSV…) en el paquete electoral común. El inventario de los que se conocen
(19 hoy) es `motor/herramientas/registro_adaptadores.py` (`python motor/herramientas/registro_adaptadores.py` lo imprime). Plantillas: el adaptador de
`motor/herramientas/adaptador_infoelectoral_generales.py` (ZIP, con `sha256` obligatorio y errores `GEN_*`) y `motor/herramientas/adaptador_eleccionesdb.py` (SQLite, errores `EDB_*`).

| # | Fichero | Qué se hace |
|---|---|---|
| 1 | `motor/herramientas/adaptador_<id>.py` (nuevo) | Cabecera `VERSIÓN: 1.0.0` y `ANTERIOR: ninguna (fichero nuevo)`. Una función de entrada; una clase de excepción con `codigo` estable (`<PREFIJO>_*`) y dónde (`fichero:línea`); sha256 del origen **obligatorio**; valida todo antes de escribir la salida. |
| 2 | `pruebas/tests/test_adaptador_<id>.py` (nuevo) | Entrada válida pequeña con la salida esperada en bytes (valor literal, no recalculado con el código) y una función `casos_bateria(tmp)` que devuelve la lista de `Caso` (`from test_bateria_mutacion_adaptadores import Caso`). |
| 3 | `motor/herramientas/registro_adaptadores.py` | Una entrada `Adaptador(...)`: módulo, función de entrada, excepción, `codigos` y `prefijo`, mutaciones que aplican, `no_aplica` con el motivo de las demás y `caso="test_adaptador_<id>:casos_bateria"`. |
| 4 | `pruebas/tests/tiempos_ci.json` | Peso en segundos del módulo nuevo (clave `"modulos"`) y una nota en `_fuente`. |
| 5 | `pruebas/tests/catalogo_vivo_modulos.json` | Se regenera: `python motor/herramientas/modulos_catalogo_vivo.py --nuevos` (después de la última edición del test). |
| 6 | `documentacion/registro/AAAA-MM-DD_<rama>.md` | Entrada del registro: primera línea `## AAAA-MM-DD — <tarea> — <título>`; causa, cambio, pruebas, riesgos y huellas. |

Se suma un 7.º fichero solo si el test usa `skip*` o `expectedFailure` (`pruebas/tests/skips_declarados.json`, con motivo legible y `n`).

**Qué hace solo la CI con ese registro** (`pruebas/tests/test_bateria_mutacion_adaptadores.py`):

- un módulo de `motor/herramientas/` que lea una fuente y no esté registrado falla. Se descubre por el nombre (`adaptador*.py`, `fuente_*.py`, `resultados_oficiales_*.py`), por una lista
  cerrada de lectores cuyo nombre no encaja (`LECTORES_FUERA_DE_PATRON`) y por contenido: una función de nivel superior `parse_votes`, `read_results`… (`FUNCIONES_LECTORAS`). Si no es un lector
  va a `EXCEPCIONES_SIN_REGISTRO` con el motivo (lista que solo encoge). Es una red, no una garantía: un lector con otro nombre y sin esas funciones no se descubre, y se añade a mano al encontrarlo;
- cada mutación genérica del adaptador se aplica a su entrada válida y debe fallar con su código, o con su excepción y mensaje si el adaptador aún no tiene códigos:

| Mutación | Qué se hace a la entrada válida |
|---|---|
| `vacio` | fichero o tabla sin filas, o de 0 bytes |
| `truncado` | fichero o línea cortados |
| `no_numerico` | letras en un campo de votos o de sección |
| `negativo` | votos negativos (también compensados en un total) |
| `duplicado` | fila, mesa o candidatura repetidas |
| `huerfano` | voto de una mesa, territorio o candidatura que no existe |
| `codificacion` | bytes en una codificación distinta de la que declara el formato |
| `provincia_invalida` | provincia fuera de la lista INE 01-52 |
| `sha_ausente`, `sha_incorrecto` | sha256 vacío o que no coincide |
| `especifica` | rechazos propios del formato (línea ajena, suma que no cuadra…) |

- lo que un adaptador acepta hoy y no debería (hallazgos de la auditoría) se fija con `acepta="…"`: si alguien lo cierra, la prueba avisa para pasarlo a exigir el fallo.

**Lo que esos 6 ficheros no hacen.** Conectar la fuente a la producción necesita, además: su contrato de elección (`motor/configuracion/contratos_infoelectoral.yaml` u otro),
la huella del origen (`SHA256SUMS` junto a `datos/fuentes/…`), el catálogo de procedencia (`motor/orchestracion/catalogo_procedencia.json`), la entrada y la licencia de la fuente (`motor/orchestracion/fuentes_r2.json`, `motor/herramientas/licencias_fuentes.py`; su proveedor y su clase, oficial o secundaria, van en `PROVEEDORES` de ese fichero: `test_licencias_informe` falla hasta que se clasifica y `python motor/herramientas/licencias_fuentes.py informe` dice de qué productos depende, con su licencia; si el paquete de datos abiertos parte de ella, `_licencias_fuentes` de `motor/herramientas/paquete_datos_abiertos.py` debe nombrarla en el `sources` de `datapackage.json`: la misma prueba compara ese `sources` con el informe) y el
selector de adaptador de `.github/workflows/p10-fuentes.yml` (bash en línea, ruta protegida; H-A1-12 y M-A1-19). Eso es producción, no una fuente de prueba, y cambiar qué fuente vale para
un territorio es decisión del propietario. Tampoco sustituye los totales oficiales independientes (H-A1-06): la batería solo prueba que el adaptador no acepta lo grosero.

**Comprobado el 18-12** añadiendo en una copia una fuente de prueba («votos por celda» de «Cuadrícula», unas 55 líneas de adaptador y 9 casos): 6 ficheros tocados
(los de la tabla; 3 nuevos y 3 editados), la batería la recogió sin tocar `test_bateria_mutacion_adaptadores.py` y los guardianes de CI (`test_t696`, `test_t706`, `test_t728`,
`test_mudanza`, `test_t220`, `test_skills_coherencia`…) pasaron.

## 2. Un país de prueba

Qué existe hoy:

- **Paquete de país** (`documentacion/PAQUETE_DE_PAIS.md`): `paises/<iso>/pack.yaml` (plantilla: `paises/es/pack.yaml`), esquema `motor/configuracion/esquemas/country_pack.schema.json`
  y validación `motor/ddd_core/country_pack.py` (`cargar_pack`). **Describe y valida; el motor no lo lee** (M-A9GOB-19).
- **País inventado «Cuadrícula»** (`pruebas/tests/fixtures/pais_sintetico/`, DATOS INVENTADOS): `generador.py` escribe, con los mismos bytes cada vez, geometría, población, contrato, catálogo y manifiesto
  de un país con clave de 7 caracteres 1+2+4 y otros nombres de columna; `pruebas/tests/test_pais_sintetico_m01_m06.py` lo pasa por M01-M06 y `validar_ejecucion.py`.
- **Qué recorre hoy M01→M06 entero**: solo la variante `clave_espanola` (las mismas celdas con clave de 10 cifras 2+3+5). Con la clave nativa, M01 aborta. No hay datos electorales sintéticos.

Receta mínima de un segundo país de prueba (6 ficheros, deducida de lo anterior, no medida): `paises/<iso>/pack.yaml`; un generador en `pruebas/tests/fixtures/<país>/` (datos inventados y marcados
como tales); su prueba `pruebas/tests/test_<país>.py`; `tiempos_ci.json`; `catalogo_vivo_modulos.json`; la entrada de registro. Con eso el país se describe, se valida y se prueba **solo si adopta la clave española de 10 cifras**.

**Lo que sigue exigiendo tocar código específico de España** (cada fila es un fallo ejecutable con fichero y línea en `test_pais_sintetico_m01_m06.py`):

| Hallazgo | Dónde | Qué ata a España | Lo cierra |
|---|---|---|---|
| P17-01 | M01 `normalize_section_key` | clave de sección de 10 cifras fijas | M-A2-18 |
| P17-02 | M01 | región = `clave[:2]` y `zfill(2)` | M-A2-18 |
| P17-03 | M03 | región y distrito rellenados a 2 y 5 con `zfill` | M-A2-18 |
| P17-04 | M04 `m04_formacion_global.py` | región rellenada a 2 | M-A9GOB-19 |
| P17-05 | M06 | salida con la región rellenada a 2 | M-A9GOB-19 |
| P17-06 | admisión `territory_contract.py` | catálogo fijo `catalogo_territorios_espana_2025.yaml` | M-A9GOB-07 |
| P17-07 | M01 | filtro temprano del ZIP con el campo literal `CPRO` | M-A9GOB-19 |
| P17-08 | `territorio_ids.py` | solo ids `nacNN`/`autNN` de España | M-A9GOB-07 |
| P17-09 | admisión `territory_contract.py` | lista cerrada de CRS métricos de España | M-A9GOB-07 |

**Parte electoral de otro país: no hay nada hecho.** No existe perfil de país electoral (M-A5-19) ni datos electorales sintéticos. Los adaptadores existentes producen la clave `CUSEC_KEY` de 10 cifras
(provincia 2 + municipio 3 + distrito 2 + sección 3) y la lista de provincias INE 01-52 (`PROVINCIAS_INE` en `adaptador_eleccionesdb.py` y `adaptador_infoelectoral_generales.py`), aunque
`documentacion/CONTRATO_TERRITORIO.md` §10 dice que el contrato no presupone CUSEC (H-A1-10). Un adaptador electoral de otro país tendría que traducir a esa clave o esperar a M-A5-19.

## 3. Comprobar antes de abrir la PR

```
export PYTHONPATH=$PWD/motor:$PWD/pruebas:$PWD/pruebas/tests DDD_EN_PR=1
python motor/herramientas/registro_adaptadores.py --verificar
python -m unittest tests.test_bateria_mutacion_adaptadores tests.test_adaptador_<id>
python -m unittest tests.test_t696_estado_final_catalogo tests.test_t706_pesos_ci tests.test_t707_skips_declarados tests.test_t728_guardian_tests_vivos tests.test_mudanza
```

Los guardianes de gobernanza (`GovernanceHeaders`, `test_t545_legacy`) piden versión y copia en `archivo/legacy/` solo si **editas** un fichero versionado; un fichero nuevo lleva 1.0.0.
