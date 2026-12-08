## 2026-12-08 — T-766 — El job de documentación no carga el test del árbol plano

**Causa.** PR #1463 (job `documentacion (2)`, id 147660028098): el snippet de `cambios` en `p90-automatico.yml` elegía los tests «lectores» sin aplicar `EXCLUIDOS_DESCUBRIMIENTO` de `repartir_tests.py`; cargaba `test_preflight_caceres_n08` (lee la disposición plana) y fallaba con FileNotFoundError. Toda PR de solo documentación que lo citara quedaba en rojo.

**Qué cambia.**
- `motor/herramientas/repartir_tests.py` 1.3.0 (antes 1.2.0, copia en `archivo/legacy/herramientas/`): función `grupos_documentacion` con la selección de lectores y el reparto, sin los módulos excluidos (los sigue ejecutando `test_t754_caceres_montado`).
- `.github/workflows/p90-automatico.yml` 1.12.0 (antes 1.11.0, copia en `archivo/legacy/workflows/`): el snippet llama a esa función; el YAML se acorta.
- Capa «deshacer» `pruebas/tests/_t766.py` (restaura el snippet antiguo en memoria), aplicada primero por `_t583.deshacer`: sin ella `test_t366`, `test_t556` y `test_t379_2a` no casan con las copias congeladas.
- Test `pruebas/tests/test_t766_documentacion_excluidos.py` (directo, vía ayudante y control negativo sin la exclusión) y su peso en `tiempos_ci.json`; catálogo vivo regenerado.
- Poda de `archivo/legacy/workflows/podar-r2_v1.0.1_20261116.yml` (sin citas, workflow retirado; límite 225 de t585) con línea en `INDICE_RETIRADOS.tsv`.
- Motor intacto.
