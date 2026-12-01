## 2026-12-01 — T-591b — La cadena de la P00 queda como único paso interno y la puerta pasa a acción compuesta

- Causa: D-239 y D-241 piden que en Actions solo se vea un workflow por número. La cadena no puede ir dentro de
  `p00-campana.yml`: la serie de cada territorio solo se reparte en matriz si es un reutilizable aparte, y GitHub no deja
  que un workflow se llame a sí mismo. El Planificador eligió la opción A (01-12).
- Cambio: `p00-cadena.yml` 1.2.0, solo el nombre visible, «P00 Campaña · paso interno (no se lanza)»; tests de nombres
  (`test_t397`, `test_t585_lista_workflows`) y `tests/_t591b.py`, que deshace el nombre para la equivalencia de la 3c.
  Poda de `legacy/workflows/`: sale `p00-cadena_v1.0.0_20261120.yml`, que ya nadie cita como ANTERIOR.
- Pruebas: plan en seco de la cadena (paso «Plan del territorio» leído del YAML) para nac43 y aut11, idéntico antes y
  después; tests de los workflows de la P00.
- Riesgos: ninguno en ejecución (no cambian jobs, permisos ni entradas).
