## 2026-12-11 — T-526 — estudio: distritos fuera de tolerancia con la población de otro año

- **Causa.** T-526 (plan de mejora del 28-11, D-304): estudio con cálculo, tablas de 3 filas en 4 territorios y distritos fuera de tolerancia con población de 4 años antes.
- **Cambio.** Solo ficheros nuevos en `documentacion/ESTUDIOS/T526_POBLACION_4_ANIOS/`: `INFORME.md`, `calcular.py`, `resumen_52.csv`, `distritos_52.csv`. Misma partición de 2023 medida con el INE 65034 de 2025, 2023 y 2021. A ±15 %: 15 (2023), 25 (2025) y 23 (2021) distritos fuera de 399. Sin tocar motor, huellas, catálogo ni política.
- **Pruebas.** Cálculo reproducible en local con `calcular.py`; sin código nuevo en `motor/`.
- **Riesgos.** Lectura propia del criterio (el informe T-509 no está en `main`). Estudio de solo lectura; no lanza ni publica.
