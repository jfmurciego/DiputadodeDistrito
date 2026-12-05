## 2026-12-05 — T-737 — Productor del snapshot de EleccionesDB en R2 (regresión de T-598b)

**Causa.** La P00 de aut18 y aut19 (run 47507292269) salió del P12 con exit 51: `PRODUCTO_AUSENTE: ddd-eleccionesdb-snapshot no está
en R2 (ci-productos/fijos/ddd-eleccionesdb-snapshot.json)` y «ni en R2 ni en Actions». T-598b (#1205) hizo que el P12 leyera el snapshot
de R2 y, si faltaba, de Actions, pero ningún paso lo escribía en R2 salvo esa autosiembra desde Actions, y el artefacto de Actions ya no
existe (la lista por nombre devuelve 0; el 10993947484 que el registro daba hasta el 27-12 da 404). El workflow que lo producía
(`diagnostico-eleccionesdb-grupo-a`) está retirado en `legacy/`.

**Cambio.**
- `herramientas/regenerar_snapshot_eleccionesdb.py` 1.0.0 (nuevo): `elegir` (el artefacto upstream `eleccionesdb-descargas` registrado en
  `configuracion/procedencia_eleccionesdb_legacy.json` para el pin si sigue vivo; si no, el más reciente; sin ninguno, 61), `construir`
  (reconstruye con `construir_snapshot_eleccionesdb`, compara su sha256 con `ELECCIONESDB_SNAPSHOT_SHA256`; con el mismo deja
  `producto/` con el `retrieved_at` que acredita el registro de procedencia; con otro NO deja nada subible, escribe el resumen de
  diferencias —elecciones, filas por elección, tablas, sqlite upstream y artefacto frente a los registrados— y sale con 60) y
  `verificar` (lo que comprueba el P12: huella 52, `retrieved_at` 54). Con el pin pero sin `retrieved_at` en el registro de procedencia no deja producto (63).
- P10 1.2.0: tipo nuevo del botón «Snapshot de EleccionesDB y subir a R2» (`territorio` = eleccionesdb) y job aislado `p15_snapshot`
  (solo desde main, sin campaña; pasos sin secretos de R2 para listar, bajar y reconstruir, y un paso final con ellos): sube con
  `producto_r2.py subir --fijo ddd-eleccionesdb-snapshot` solo si el sha256 es el del pin y lo vuelve a bajar y verificar. Con otro sha256,
  exit 60 sin tocar R2. Esa ejecución (la lanza el Operador) es la siembra; no hace falta acción manual del propietario. El pin no se toca.
  Copia de la 1.1.0 en `legacy/workflows/`; para no pasar de 225 se retira `_reutilizable-generacion-territorial_v1.5.2_20261115.yml`
  (solo la citan las cabeceras de otras copias de `legacy/` y un fixture; no es la última de su workflow), con su fila en `legacy/INDICE_RETIRADOS.tsv`.
- Llaves de R2 (T-552, D-287): el job nuevo `p15_snapshot` entra en `configuracion/llaves_r2_jobs.tsv` (commit 930fd11 del Coordinador, que cita la
  aprobación del propietario del 05-12 en su chat; no la he verificado yo). Mismas llaves que `p13_espejo` y `p14_imagenes`, solo en el paso de subida.
- Otros productos fijos (`ci-productos/fijos/`): solo hay dos, `ddd-eleccionesdb-snapshot` e `imagenes-distritos-ultimo`. El segundo ya
  lo producía P10 (`p14_imagenes`, paso «Caché para reanudar»); su lectura es opcional (sin él, se empieza de cero). No hay más lecturas
  `--fijo` ni claves `ci-productos/fijos` en workflows ni herramientas.
- Tests: `tests/_t737.py` (capa más reciente de `_t379_3b`) deshace lo de T-737 para las equivalencias de P10; `test_t449` y
  `test_clave_eleccion` incluyen la opción nueva; vistas de P10 regeneradas. La descarga del export upstream va por `descargar_artefacto` (T-721).

**Pruebas.** `tests/test_t737_snapshot_eleccionesdb.py` (17, con los pasos «Elegir» y «Bajar» reales bajo `bash -eo pipefail` y `gh` falso: 61, 62): (a) ensayo del P12 de aut18 con R2 simulado y los `run:` reales: sin
productor sale con 51 (la regresión); tras los pasos reales del productor (reconstruir y subir) el P12 lo encuentra en R2 con la huella
verificada, sin consultar Actions; con otro sha256 sale con 60 y no escribe nada en R2. Productor: elegir (registrado vivo, más reciente,
ninguno ⇒ 61), otro sha256 sin producto y con resumen, `retrieved_at` del registro, `verificar` (52, 54), un export distinto no da el
pin. (b) Tabla literal de productos fijos con sus productores y lectores contra los workflows (sin huecos; control negativo con un
lector sin productor) y sin lectores de `ci-productos/fijos` fuera de `producto_r2.py`.

**Riesgos.** Cambia la huella de implementación de P10 (versión del workflow): no fusionar con una cadena en marcha (D-276). La primera
ejecución real puede dar 60: el export upstream de hoy no tiene por qué reproducir el sha256 del pin (el registrado es del 27-09 y su
artefacto caduca hacia el 26-12); si da 60, el resumen del job trae las diferencias y el pin lo decide el propietario. Sin artefacto
upstream vigente da 61, y 62 si GitHub no lista el repositorio de upstream. Nada se escribe en R2 en la PR.
