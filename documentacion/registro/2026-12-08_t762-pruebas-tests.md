## 2026-12-08 — T-762 — Fase 3 de D-293 (1/4): `tests/` → `pruebas/tests/`

**Causa.** La raíz final de D-293 es motor, datos, web, operacion, pruebas, documentacion y archivo (más .claude y .github);
`tests/` sobraba en la raíz. Esta PR es la primera de cuatro (tests, visor, docs residual, legacy), una carpeta por PR.

**Qué cambia (rama `claude/t762-pruebas-tests`, `no-automerge`).**
- Los 3.386 ficheros de `tests/` pasan a `pruebas/tests/` con `git mv` (incluidas las 2.591 fixtures, `tests/legacy`,
  `tiempos_ci.json` y `catalogo_vivo_modulos.json`). Las fixtures conservan su blob salvo las copias congeladas de workflows
  (`jobs:`), que se refijan como en T-754.
- El paquete Python sigue llamándose `tests`: `pruebas/` entra en el PYTHONPATH de los workflows, de los `docker run` y del
  Dockerfile. `python -m unittest tests.x`, `from tests import …` y las claves de `tiempos_ci.json` no cambian. La suite se
  descubre con `-s pruebas/tests -t pruebas` (`repartir_tests` 1.2.0, `verificar_descubrimiento_tests`).
- `motor/herramientas/mudanza.py` 1.4.0: entrada `tests → pruebas/tests` en el mapa; `profundidad_raiz` (solo sube una carpeta
  lo que llega a la raíz desde el propio fichero: `__file__…parents[k]`, `Path(__file__)….parent.parent`, `__dirname, "../`);
  `sin_profundidad` (fixtures y la huella N08 de Cáceres, sin un byte cambiado); `reescribir --solo GLOB`; marca
  `mudanza:vieja`; `refijar` solo toca copias de workflows y los sha256 que refija cuentan como mecánicos (`shas_refijados`);
  `reescribir` no añade `motor/` en `relativas_al_motor`.
- Reescritura mecánica (excepción D-293, sin VERSIÓN): rutas `tests/…` → `pruebas/tests/…` en workflows, `legacy/workflows`
  (solo el prefijo), herramientas, `.claude/`, documentación viva y los ficheros vivos de
  `operacion/infraestructura/ordenes-manuales/` (`ENTREGA.json`, `auto-policy.json`, `evidencias/*.json`). No se reescriben: fixtures, registro, ficheros de huella,
  el plan, `documentacion/autorizaciones/`, las copias archivadas de `operacion/infraestructura/ordenes-manuales/legacy/`, `visor/v2/` (sitio publicado) y dos herramientas del motor con citas solo en
  comentarios (`_resolver_ejecucion_completa_core.py`, `anios_evidencia_generacion.py`): quedan citas viejas en prosa (declarado).
- No mecánicos (VERSIÓN + legacy): `decidir_auto_merge.py` 1.2.3 (RUTAS_PROTEGIDAS con la ruta nueva y la vieja),
  `repartir_tests.py` 1.2.0, `rutas_logicas.py` 1.2.0 (nombre lógico `tests` → `../pruebas/tests`; no entra en ninguna
  huella), `test_t754_caceres_montado.py` 1.0.1 (el árbol plano une también `pruebas/`, así el test envuelto vuelve a
  `tests/`), `_t696_fragmentos.py` 1.0.2 (la copia en estado final lleva `pruebas/` en PYTHONPATH), `test_mudanza.py` 1.0.3.
  Sin cabecera de versión: `verificar_descubrimiento_tests.py` (raíz de nombres `pruebas`), `test_ahorro_ci_pruebas.py`
  (módulo → `pruebas/tests/…`), `test_skills_coherencia.py` (tope de `workflows.md` +192 B y `contratos.md` +7 B, solo rutas,
  como hizo T-754). `.github/CODEOWNERS`: `/pruebas/tests/test_controles_obligatorios.py` con el mismo dueño; la vieja se conserva.
- Tamaño: las rutas crecen; se retiran 5 copias de `legacy/herramientas` y `legacy/tests` que ningún fichero fuera de `legacy/`
  cita (solo el ANTERIOR de otra copia archivada, como en T-754; `test_t545` salta `legacy/`) y no son la última de su fichero (filas T-762 en `INDICE_RETIRADOS`).

**Comprobado (local, Python 3.13 con `operacion/requirements.lock`).** `mudanza.py verificar` = 0, `huellas` = 0, `blobs` = 0;
suite por módulos frente a un worktree de `origin/main`: sin rojos nuevos.

**Objeciones (D-216).** La PR 4 (legacy → archivo/legacy) obligará a tocar otra vez el montado N08 (lee `legacy/n08_caceres_*`).

**Modo de la 00:** ninguno (ninguna huella cambia).
