## 2026-11-30 — T-553 — Seguridad 4: permisos explícitos por job y test de gobernanza

**Causa.** Los 15 workflows declaran `permissions:` arriba y fijan por sha todas las acciones de terceros, pero
unos 110 jobs heredan el bloque de arriba sin declarar el suyo; nada impedía que un workflow nuevo llegara sin permisos
o con una acción por etiqueta.

**Cambio.**
- Bloque `permissions:` por job, mínimo y sin ganar permisos, en `activacion-por-eleccion.yml` 1.1.4, `auto-merge.yml`
  1.3.5, `p80-verificacion-motor.yml` 1.0.1, `p90-automatico.yml` 1.5.5 y `revisor-pr.yml` 1.1.4 (copias en
  `legacy/workflows/`). Solo `revisor-pr:comprobar` baja (de `contents: read` a `{}`); el resto conserva los permisos efectivos.
- `tests/test_t553_permisos_workflows.py` 1.0.0: falla si un workflow no declara permisos arriba, si un job no declara
  los suyos, si aparece `write-all`/`read-all` o si una acción externa no va por sha de 40 caracteres. Control negativo
  con un YAML sintético.
- Sin tocar (pueden romper la P00 o la P40), en la lista `PENDIENTES` del test, que obliga a quitar cada fichero cuando
  quede completo: `ejecucion-completa-proyecto`, `gestor-campanas`, `preparacion-legislatura-vigente`, `p10-fuentes`,
  `p20-distritos`, `p30-resultados-electorales`, `p40-publicacion`, `p70-archivo` y `_reutilizable-puerta-validacion`.
- `tests/test_t366_p90_equivalencia.py`: el control negativo de permisos cambia el del job además del de arriba (con
  bloque propio, el de arriba ya no le llega).
- `tests/_t553.py` (nuevo) y `tests/test_t379_2a_entorno_registro.py`: para comparar con las copias congeladas de la 2a
  se quitan los bloques por job de T-553, como ya se hacía con T-505.

**Pruebas.** `test_t553_permisos_workflows`, `test_t366_p90_equivalencia`, `test_t369_p80_equivalencia`,
`test_t379_2a_entorno_registro`, `test_ahorro_ci_pruebas`, `test_pruebas_escritores_main`, `test_t220_renombrado`, `GovernanceHeaders` en verde; los
demás tests que leen estos workflows, iguales que en `origin/main`.

**Riesgos.** Ninguno en la P00 ni en la P40 (no se tocan). Sin efecto en huellas ni checkpoints.
