## 2026-12-08 — T-762 — Fase 3 de D-293 (4/4): `legacy/` → `archivo/legacy/`

**Causa.** Última carpeta que sobraba en la raíz según D-293 (raíz final: motor, datos, web, operacion, pruebas,
documentacion y archivo, más .claude y .github).

**Qué cambia (rama `claude/t762-archivo-legacy`, `no-automerge`).**
- Los 1.384 ficheros de `legacy/` → `archivo/legacy/` con `git mv`, sin cambiar un byte salvo `archivo/legacy/workflows`
  (≡ main + reescritura, como en T-754: las capas «deshacer» las leen). `INDICE_RETIRADOS.tsv` conserva sus filas: las rutas
  `legacy/…` son el nombre lógico y se recuperan con `git show <commit>:<ruta>`.
- Citas ANTERIOR y demás rutas: reescritura mecánica `legacy/` → `archivo/legacy/` con `mudanza.py` 1.6.0 (excepción D-293, sin
  VERSIÓN). No se reescriben (su `legacy/x` es nombre lógico de `archivo/legacy/x`): ficheros de huella M04/M05/motor2/N08,
  herramientas fijadas o de identidad (`construir_unidades_internas_m04`, `preparar_particiones_fisicas_m04`,
  `preparar_unidades_internas`, `preflight_caceres_n08`, `preflight_topologico_nacional`, `modelo_cuantitativo_nacional`,
  `espejo_*`), contratos y datos de `motor/` (incluida `excepciones_tamano_ficheros.tsv`), guiones del propietario, registro y
  el contenido del sitio. `operacion/infraestructura/ordenes-manuales/legacy/` es el `legacy/` propio de ese paquete: no se
  toca (`nombres_no_en`).
- Lectores del nombre lógico: `test_t545_legacy` (citas vivas e índice de retirados), `test_r015_invariantes` 1.2.4
  (GovernanceHeaders), `test_t544` (lista de tamaños), `test_t365` (ANTERIOR fijado en los contratos de época) y la galería del
  visor resuelven `legacy/x` en `archivo/legacy/x`. `rutas_logicas` 1.3.0: `legacy` → `../archivo/legacy` (verificador N08 sin
  tocar); el montado de Cáceres 1.0.2 monta `archivo/legacy` en `legacy/` del árbol plano. Las raíces temporales de
  `test_t568` y `test_ensayo_carga_resultados_2026` crean `archivo/legacy` vacío y enlazan el resto de `archivo/`.
- `.dockerignore`: mismas exclusiones e inclusiones con `archivo/legacy/`. `.claude/` (reglas y el ANTERIOR del gancho
  `rol_herramientas.py`): solo rutas. CODEOWNERS, RUTAS_PROTEGIDAS y RUTAS_ROBOT: sin cambio.
- Tamaño: la base R015 de esta mudanza (707 ficheros) y las copias nuevas se compensan retirando 16 copias de
  `archivo/legacy/{herramientas,tests}` que ningún fichero fuera de `legacy/` cita (filas T-762 4/4 en el índice).

**Comprobado.** `mudanza.py verificar`, `huellas` y `blobs` = 0; árbol por debajo de main; suite completa en local frente a
main sin rojos nuevos.

**Modo de la 00:** ninguno (ninguna huella cambia).
