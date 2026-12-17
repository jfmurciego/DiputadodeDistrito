## 2026-12-13 — Legacy de workflows — vuelve a caber en el límite de test_t585

Causa: dos PR fusionadas a la vez (P70 1.7.1 y P40 de datos abiertos) añadieron cada una una copia a `archivo/legacy/workflows/` y el total pasó a 205, con el límite en 204; `test_t585` quedó en rojo en `main`.
Cambio: retirada la copia no citada `numerar-registro_v1.0.1_20261110.yml` (fila en `INDICE_RETIRADOS.tsv`, recuperable con `git show`).
Pruebas: `test_t585` y `test_t545_legacy` en verde. No toca ningún workflow.
