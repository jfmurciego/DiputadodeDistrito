## 2026-12-14 — T-xx — Escaños autonómicos por época: las 35 elecciones fijadas

- Causa: la relectura con el lector corregido (run 49258285272) cuadró aut03, aut04 y aut05: Asturias 45, Baleares 59, Canarias 60, 60 y 70 (sube en 2019).
- Cambio: `escanos_autonomicas.csv` completa las 35 elecciones del plan. `escanos_autonomicas.py` 1.0.2 lee las huellas también de la tabla, porque Asturias no tiene MANIFEST de paso B: sus tres huellas (medidas en el run) se fijan en la propia tabla y quedan declaradas así en `procedencia`. Sin tocar K del catálogo, contratos, M04, M05 ni huellas del motor.
- Pruebas: `test_escanos_autonomicas` 1.2.0 (la tabla cubre el plan; Asturias 45, Baleares 59, Canarias 60/70).
