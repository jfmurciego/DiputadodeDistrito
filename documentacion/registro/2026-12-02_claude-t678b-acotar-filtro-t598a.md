## 2026-12-02 — T-678b — acotar la exclusión de pasos R2 en el test de T-598a
- Causa: `pasos_r2` excluía por subcadena `informe-zenodo` en cualquier workflow (revisión de #1231).
- Cambio: `tests/test_t598a_sin_artefactos_r2.py` 1.0.2: la exclusión solo vale en P50, jobs `zenodo` y `registrar_doi`, y con `--nombre informe-zenodo`.
- Pruebas: el propio test y `GovernanceHeaders`. Sin cambios de workflow, motor ni huellas.
