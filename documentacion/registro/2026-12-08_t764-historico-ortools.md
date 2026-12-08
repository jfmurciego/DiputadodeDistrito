## 2026-12-08 — T-764 — los jobs «Histórico» de P00 no instalaban OR-Tools

**Causa.** Run 48045495281 (ensayo de época, generales 2019-11): nac22 y nac08 OK; nac28 (Madrid) cayó con `FORMACION_SIN_ORTOOLS` (`formacion.formar` exige `ortools`). Los jobs `historico_prueba`, `historico` e `historico_2` de `p00-campana.yml` solo instalaban `operacion/requirements.lock` (sin OR-Tools); `p20-distritos.yml` instala además `requirements-exacto.lock`. Por qué solo nac28 llegó a esa llamada no se ha verificado en el motor (solo lectura): lo más probable es que las otras dos provincias no necesiten la formación exacta.

**Qué cambia.**
- `p00-campana.yml` 1.5.4 (antes 1.5.3, en `legacy/workflows/`): tras el lock normal, los tres jobs ejecutan `pip install --no-deps --require-hashes --requirement operacion/requirements-exacto.lock` (mismas flags que P20). Sin cambio de pins ni de locks; sin pasos nuevos de otro tipo.
- Test `pruebas/tests/test_t764_historico_ortools.py`: todo job con `contrato_historico_epoca.py cadena` instala el lock exacto después del normal; control negativo (sin el paso, o antes del normal).
- Poda: `legacy/workflows/_reutilizable-incorporacion-electoral_v1.2.1_20261107.yml` (solo citada en cabeceras de legacy, ningún fichero vivo) retirada con fila en `legacy/INDICE_RETIRADOS.tsv`.
- Motor, huellas M04/M05/motor2/N08 y claves de R2 intactos.
