## 2026-12-01 — T-628 — La cadena de P00 Campaña conserva en R2 el producto territorial

- **Causa:** decisión 5 del Planificador en T-591a-3c (T-573, lección T-67: archivar en origen). La 00 antigua
  guardaba en R2 el producto territorial y su auditoría tras la puerta 02 (job `conservar_producto_territorial`,
  T-573 PR-2). Ningún workflow de la P00 lo hacía, así que al borrar la 00 los artefactos M06 volverían a caducar a
  los 14 días sin copia durable. `test_t573_cierre_conserva` no se puede retirar sin su gemelo.
- **Cambio:**
  - `p00-cadena.yml` 1.5.0 añade el job `conservar` («Conservar copia durable del producto territorial»). Es el de la
    00:
    - corre tras P20 y la puerta 02 con decisión VALIDADO, en el entorno `publicacion`, con permisos `contents: read`
      y `actions: read`;
    - valida las claves de R2 y la CLI `aws`;
    - llama a `almacen_m06_r2 conservar` con los nombres que certifica la puerta 02, con el namespace de la cadena.

    Va en serie (§3, `test_t379_3_p00_yaml.test_serie`): `cerrar_p20` lo espera, pero no entra en sus resultados ni
    en OBLIGATORIOS. Si falla, la cadena queda en rojo, como en la 00, sin apartar el territorio. Los secretos de R2 van
    en el `env` de cada paso, no en el del job (regla de la cadena).
  - `herramientas/almacen_m06_r2.py` 1.2.1: `conservar` busca cada artefacto por nombre (`?name=`). Antes miraba la
    primera página de 100, y en la P00 todas las cadenas de la matriz comparten run.
- **Poda (T-585):** con la copia de `p00-cadena` 1.4.0, `legacy/workflows/` pasaba a 226 ficheros (límite 225). Se
  borra `ejecucion-completa-proyecto_v1.8.0_20261111.yml`: no es la última versión de la 00 y solo la citan el registro
  y `legacy/` (sigue en la historia de git).
- **Pruebas:**
  - `test_t573_cierre_conserva` 1.1.0: `CierreConservaP00Tests` repite sobre la cadena las siete comprobaciones de la
    00: dependencias y condición, entorno y permisos, claves, los dos bloques `run` ejecutados con `bash -eo pipefail`,
    una clave vacía y nombres iguales a los de la puerta. Con control negativo sin el job.
  - `ConservarEnUnRunDeCampana`: con 150 artefactos en el run encuentra los suyos. Falla con la 1.2.0 y pasa con la
    1.2.1.
  - `tests/_t628.py` deshace el cambio en la equivalencia congelada de `test_t379_3c_manifiesto`. La lista de jobs
    de `P00NuevaTests` incluye `conservar` (`test_ejecucion_completa` 1.0.11).
  - Plan en seco de nac43 (pasos reales del job con `aws` y `python` simulados), en la PR.
  - Suite completa comparada por nombre con `origin/main`, en la PR. Guardián, `GovernanceHeaders` y
    `test_t220_renombrado`, en verde.
- **Riesgos:** cambia la cadena: la próxima campaña lo estrena. Escribe en R2 (`arc-p/m06/`) con clave determinista e
  idempotente; si la clave existe con otro sha256, falla sin pisar. No toca el motor ni las huellas. Avisado T-591b,
  que también toca `p00-cadena`; su sesión ya no está activa, así que el aviso va al Coordinador.
