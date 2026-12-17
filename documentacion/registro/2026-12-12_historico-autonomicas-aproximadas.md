## 2026-12-12 — T-xx — Histórico autonómico: Asturias aproximada por municipio

- Causa: el propietario decidió (12-12) que Asturias y Castilla-La Mancha se aproximan por municipio en el histórico autonómico, como en la doble vuelta (D-183).
- Cambio: `epocas_autonomicas.py` 1.1.0: `aplicable=aproximado` para aut03 (municipal completa, 5 épocas); aut08 2011 y 2015 siguen fuera por incompleta, 2019 ya era por mesa. Sin tocar M04, M05, huellas ni K.
- Pruebas: `test_epocas_autonomicas` 1.1.0 en verde.
