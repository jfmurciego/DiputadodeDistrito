# T-573 · Estado M06 completo y durable en R2 (solo diseño)

VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ESTADO: diseño para aprobar (D-216), sin implementación · ANTERIOR: ninguna (fichero nuevo)
Nada de esto se ha creado, lanzado, subido ni borrado.

## 1. Qué pasa hoy, qué recibe el propietario, qué pasa si no

- **Hoy.** La puerta 02 (`herramientas/validar_puerta_ejecucion.py:186-206`) exige `cache/`, `run/`, `sources/`, `CHAIN_STATE.json` con
  `completed_stage` ≥ 6 y `production_status.json` de la auditoría. P30 exige lo mismo (`.github/workflows/p30-resultados-electorales.yml:363-368`).
  Ambos lo sacan de `ddd-state-<run>-M06` y `ddd-audit-<run>`, que P20 sube con `retention-days: 14` (`p20-distritos.yml:1296-1302`).
  - P30 solo acepta artefactos vivos (`p30-resultados-electorales.yml:173-174`) y los baja de Actions (`:176`, `:194`, `:335-351`).
    Si no hay ninguno, sale con 44 (`:214-215`), que es el exit 44 del piloto nac04 (`docs/autorizaciones/2026-11-29_regeneracion-exacto-un-hilo.md:19`).
  - P71 (cron diario, `p70-archivo.yml:46-47,112,167`) solo sube el **paquete mínimo** `ddd-minimo-…` (GeoJSON, CSV, CHAIN_STATE,
    manifiestos), sin `cache/` M01-M05 ni `sources/` (`herramientas/archivar_artefactos_r2.py:31-35,179-180,446-460`). Lo anota en
    `orchestracion/archivo_r2.json`, que el localizador no lee: el localizador lee `orchestracion/almacen_m06_r2.json` (`localizar_artefacto_durable.py:40,98-120`).
    Aunque lo leyera, a ese paquete la puerta lo bloquearía con `ESTADO_SIN_CACHE` (`validar_puerta_ejecucion.py:186-188`).
  - `herramientas/almacen_m06_r2.py` solo copia a R2 los assets de las releases `almacen-m06-*` (`:9-12,57`). No lo llama ningún workflow
    (solo aparece en el fixture `tests/fixtures/t369_workflows/bateria-motor_1.3.1.yml:177`).
- **Recibe el propietario.** La aprobación de los cuatro puntos de abajo y el criterio del apartado 6.
- **Si no.** Cada M06 deja de poder reutilizarse a los 14 días. Una 00 «Reutilizar» o una P30 posterior obliga a regenerar M01-M06
  (como pasó el 29-11 con 22 provincias y esa noche con las otras 30). La campaña de regeneración volvería a caducar el 14.º día de cada ola.

## 2. Dónde y cuándo se guarda (punto 1)

- **Cuándo.** En la propia 00, con un job nuevo «Conservar estado M06» al final de la rama territorial. Depende de
  `generar` y de `puerta_02` en éxito con decisión `VALIDADO` (`ejecucion-completa-proyecto.yml:1166-1178`). Solo corre cuando la 00 ha
  generado un M06; en «Reutilizar», la copia ya existe. No depende del cron de P71.
- **Qué.** Los bytes exactos del ZIP `ddd-state-<run>-M06[-ns]` tal como los da la API de Actions, más `ddd-audit-<run>[-ns]` y un
  manifiesto `…_<sha12>.json` con: run, territorio, edición, commit, nombre e id de cada artefacto, sha256 y bytes. El cierre compara el
  sha256 calculado con el `digest` de Actions y **falla si no coinciden**. Sin reempaquetar: el `fetch` actual ya acepta un objeto de R2
  solo si su sha256 coincide (`localizar_artefacto_durable.py:186-207`).
- **Dónde.** En el bucket actual, prefijo `arc-p/m06/`, con clave **determinista**:
  `arc-p/m06/<artefacto>_<sha12>.zip`, que se deduce de (nombre, sha256). Es la forma de `clave()` (`almacen_m06_r2.py:44-46`) sin el id del asset.
  Subida idempotente: si la clave existe con el mismo sha256, no se resube; si existe con otro, falla.
- **Herramienta.** Nuevo subcomando `almacen_m06_r2.py conservar` (baja de Actions, verifica y sube). Secretos R2 solo en ese paso.
- **Tamaño medido** (`tamano_estado_original` del último M06 de cada id en `orchestracion/archivo_r2.json`, runs del 29-30-11):
  71 territorios (nac01-nac52, aut01-aut19), **6,26 GB** en total (nacionales 4,34; autonómicos 1,92). Por territorio, de **74,5 MB**
  (nac51 Ceuta) a **146,5 MB** (aut01 Andalucía); mediana ≈ 82 MB. Auditoría: 7-22 KB (`almacen_m06_r2.json`; `archivo_r2.json`, andalucía).
- **Coste.** El bucket ya pasa de los 10 GB gratuitos: tiene 16,47 GB (`docs/ESTUDIOS/T416_LIMPIEZA_R2/PROPUESTA.md:6`).
  Tarifa: 0,015 USD/GB·mes (T-528, `docs/ESTUDIOS/T528_…:22`, fuente [precios R2](https://developers.cloudflare.com/r2/pricing/)).
  Esa cifra la dio el buscador el 29-11; nadie la ha leído en la página misma (T-528:26), así que no está acreditada.
  Con una generación por territorio: 6,26 × 0,015 ≈ **0,09 USD/mes**. Con dos (la vigente más la anterior, hasta que la nueva pase la
  puerta): ≈ 12,5 GB → **≈ 0,19 USD/mes**. Operaciones: unas 3 escrituras por territorio y campaña; el cupo gratuito de operaciones
  está sin acreditar. Tiempo añadido por 00: sin medir (≈ 100 MB de bajada y subida); se mide en el ensayo.

## 3. Qué cambia para leerlo (punto 2)

- **`localizar_artefacto_durable`.** Tras el índice (`:102-120`) y antes de Actions y la release, si hay sha256 esperado y R2 está
  configurado (`:73-74`), prueba la clave determinista. Así no hace falta un commit al índice tras cada 00. Para la auditoría, que hoy
  se localiza sin sha256 (`_reutilizable-puerta-validacion.yml:174`), se añade `--estado-sha256`: lleva al manifiesto del estado y de
  ahí a la clave y el sha256 de la auditoría. La auditoría queda atada al sha256 acreditado del estado; hoy se adopta el digest
  observado (`localizar_artefacto_durable.py:53-55`). Riesgo restante: alguien con la llave de escritura de R2 podría alterar el manifiesto.
- **Puerta 02.** `validar_puerta_ejecucion.py` no cambia, porque recibe los mismos bytes. En `_reutilizable-puerta-validacion.yml:131-136,172-175`
  solo se pasa `--estado-sha256 "$expected"` al localizar la auditoría. Los secretos R2 llegan por `secrets: inherit`
  (`ejecucion-completa-proyecto.yml:1169`) si son del repositorio; se comprueba en el ensayo.
- **P30.** En `:151-215`, si el artefacto no está vivo y hay digest (input nuevo `territorial_product_artifact_digest`, que la 00 le
  pasa desde `puerta_02.outputs.artifact_digest`), usa el localizador en vez de `continue`. En `:335-351`, `actions/download-artifact` pasa a
  `localizar_artefacto_durable --extract` (con el artefacto vivo, el localizador sigue usando Actions). Secretos R2 en ese job, como ya los
  tiene el de `:656-659`. Fuera de alcance: una P30 suelta sin run ni digest no busca en R2.

## 4. T-528 y T-529 (punto 3)

- **T-528** (`docs/ESTUDIOS/T528_SEGUNDA_COPIA_BLOQUEO_Y_SIMULACRO_2026-11-29.md`). El estado M06 se puede regenerar desde el paquete
  P10 con la 00 «Generar». Por eso **no entra** en la copia B ni en el bloqueo de borrado: `arc-p/m06/` tiene que poder podarse. T-528 no cambia.
- **T-529** (`orchestracion/mapa_almacenamiento.yaml`). La clase `almacen_m06` (`:74-80`) pasa a «estado completo M06 de cada 00 (T-573) +
  histórico T-302», con `regeneracion: "relanzar la 00 «Generar» desde el paquete P10"`. En `actions_estados` (`:148-153`), la copia
  duradera pasa a ser `almacen_m06`, no P71. Las claves nuevas no están en el índice versionado; el test
  (`tests/test_t529_mapa_almacenamiento.py:82`) las cubre por el prefijo `arc-p/m06/`.
- **Poda.** Por territorio se conservan la vigente y la anterior. Lo demás solo se borra con el borrado condicionado de T-529, nunca desde la 00.

## 5. Orden de implementación (punto 4)

1. **PR-1 (`herramientas/`, compartido: turno del Coordinador).** `conservar` y la clave determinista en `almacen_m06_r2.py`; lectura de
   la clave y `--estado-sha256` en `localizar_artefacto_durable.py`. Tests con un R2 simulado en directorio.
2. **PR-2 (workflow de la 00).** Job «Conservar estado M06» y el test estructural del apartado 6.
   **PR-1 y PR-2 deben estar en `main` antes de la ola 1**: desde la 00 que las tenga, cada M06 nuevo queda guardado.
3. **PR-3 (P30 y puerta).** Lectura desde R2. Debe estar en `main` antes del día 14 de la primera 00 de la campaña con PR-2.
4. **PR-4 (mapa).** `mapa_almacenamiento.yaml` (T-529).

Los M06 que ya caducaron no se recuperan: de ellos solo queda el paquete mínimo. Los regenera la campaña.

## 6. Criterio de aceptación

1. **Ensayo local con el artefacto de Actions borrado.** Con un `ddd-state-<run>-M06` real de un territorio (el más pequeño, nac51
   Ceuta, 74,5 MB) y su auditoría, conservados por `conservar` en un R2 simulado, y con la API de Actions simulada sin el artefacto:
   - el plan «Reutilizar» no programa `generar`;
   - el localizador sirve el estado desde `r2`, verifica el sha256 y la puerta 02 da `VALIDADO`;
   - la restauración de P30 (`:395-418`) deja `CHAIN_STATE.json` con `completed_stage` ≥ 6;
   - M07-M08 producen el electoral **sin recalcular M01-M06**: los sha256 de `cache/` M01-M06 quedan iguales antes y después.
   Con un byte alterado en el objeto de R2, sale con 45 y no se acepta.
2. **Test que falla si el cierre no deja la copia.** Lee `ejecucion-completa-proyecto.yml` y exige un job que dependa de `generar` y
   `puerta_02` y ejecute `almacen_m06_r2.py conservar` sobre `ddd-state-${{ github.run_id }}-M06` y `ddd-audit-…`. Falla si el job, su
   `needs` o la llamada desaparecen. Un segundo test con `conservar` simulado falla si el ZIP subido no coincide con el `digest` de Actions.
3. Con el artefacto vivo, la 00 y la P30 se comportan igual que hoy (tests de `tests/test_localizar_artefacto_durable.py` en verde).

**Objeción (D-216).** PR-2 toca el workflow de la 00 justo antes de una campaña autorizada. Si llega con la ola 1 en marcha, mejor
fusionarla entre olas que a mitad: así ningún territorio de una misma ola corre con dos versiones de la 00.
