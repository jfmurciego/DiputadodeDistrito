## 2026-11-30 — T-553 — main en rojo: P00 Campaña en PENDIENTES del test

- **Causa:** #1084 (T-379) añadió `p00-cadena.yml` y #1094 (T-553) el test de permisos; se fusionaron en ese orden y el test
  no conocía el workflow nuevo (`test_todos_los_workflows`, `p00-cadena.yml`: jobs sin `permissions`).
- **Cambio:** `p00-cadena.yml` entra en `PENDIENTES` de `tests/test_t553_permisos_workflows.py` («P00 Campaña; T-553 no toca la
  cadena P00/P40»). `p00-campana.yml` ya cumple el test y no se añade. No se toca ningún workflow.
- **Pruebas:** `python -m unittest tests.test_t553_permisos_workflows` falla en `origin/main` (1 fallo) y pasa con el cambio.
- **Efectos:** ninguno en motor, contratos ni datos; nada lanzado, publicado ni fusionado.
