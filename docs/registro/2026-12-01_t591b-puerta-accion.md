## 2026-12-01 — T-591b — La cadena de la P00 queda como único paso interno y cubre tres huecos de la 00

- Causa: D-239 y D-241 piden un workflow por número en Actions. La cadena no puede ir dentro de `p00-campana.yml`: la
  serie de cada territorio solo se reparte en matriz si es un reutilizable aparte, y GitHub no deja que un workflow se
  llame a sí mismo (opción A del Planificador, 01-12). D-252 añade tres huecos que la 00 antigua cubría y la cadena no.
- Cambio: `p00-cadena.yml` 1.3.0. Nombre visible «P00 Campaña · paso interno (no se lanza)». (b) Fuente electoral no
  apta (P12 con SKIPPED_ELECTORAL_SOURCE_INVALID): antes la puerta 03 corría sin artefacto y apartaba el territorio;
  ahora el mapa queda sano y la parte electoral pendiente (TERRITORIAL_READY_ELECTORAL_PENDING). (c) Par incompatible
  (el par acredita otra identidad material, `territorial_identity_sha256` o `package_sha256`, que el recibo de P11
  del paquete de la puerta 01; nunca el digest del ZIP): el job `par` no lo materializa y el territorio
  queda igual (TERRITORIAL_READY_PAIR_INCOMPATIBLE), como `select_territorial_for_prepared_pair` en la 00; identidad
  ausente falla cerrado (exit 67). «Cerrar P10» publica `electoral_pendiente`, que salta la puerta 03, P30 y la puerta
  04 y cierra P30 por `cerrar_territorial` con la huella `electoral`. (d) P30 recibe el digest de la puerta 02 (T-573).
- Tests: `tests/test_t591b_cadena_huecos.py` (cada hueco falla con la 1.2.0 de legacy y pasa con la 1.3.0; pasos de
  shell bajo `bash -eo pipefail`; modo normal sin cambios), `tests/_t591b.py` (deshace lo nuevo para las equivalencias),
  nombres en `test_t397` y `test_t585_lista_workflows`, `if` de cierre en `test_t613_funciones_p00`.
- Pruebas: plan en seco de la cadena (paso «Plan del territorio» leído del YAML) para nac43 y aut11, idéntico antes y
  después. Poda de `legacy/workflows/` (225).
- Riesgos: un paquete de la cadena sin recibo de P11 único, o sin identidad comparable, aparta el territorio (exit 67,
  como PAIR_SELECTION_BLOCK en la 00): es un fallo visible, no un electoral pendiente silencioso. Pendiente: la puerta
  como acción compuesta, tras el borrado de la 00.
