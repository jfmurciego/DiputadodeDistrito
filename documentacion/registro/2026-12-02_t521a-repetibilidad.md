## 2026-12-02 — T-521a — Línea base de repetibilidad de M04-M05 con datos de 2025 (46 provincias)

- **Causa.** T-666 acepta el motor nuevo si da «la misma huella» que el actual, y esa huella no estaba en el repositorio.
- **Cambio.** Solo documentación: `docs/ESTUDIOS/T521A_REPETIBILIDAD/INFORME.md` y `HUELLAS.csv`. Con el motor de `main` (f7249e67), 5 ejecuciones de M04+M05 en 46 de las 49 provincias en alcance (sin nac28, nac29, nac43): las 46 dan la misma huella en las 5. No medibles: nac25 (M02, pasarela), nac35 (M04, población atómica) y nac47 (M04, vínculo de componente administrativo).
- **Avisos.** Paquete de fuentes local (población real, seccionado sintético) y CSV 65034 normalizado a mano; detalle en el informe.
- **Pruebas.** Sin código ni workflows: no cambia la huella M05. Medición en local, repo sin tocar.
