## 2026-12-14 — T-xx — Escaños autonómicos por época: lector corregido y 26 elecciones fijadas

- Causa: el run 49252737630 de la lectura de escaños dejó fuera aut03, aut04 y aut05 (total 45, 59 y 60/70 ≠ suma por provincia 5, 1 y 10/20): `escanos_de` sobrescribía la entrada de `barrutiak` cuando una provincia tiene varias circunscripciones (Asturias, islas de Baleares y de Canarias).
- Cambio: `escanos_autonomicas.py` 1.0.1 suma por (circunscripción, provincia) y acumula las repetidas. Nueva tabla `motor/configuracion/historico_epoca/escanos_autonomicas.csv` con las 26 elecciones que cuadraron (K, fichero y sha256 fijado en los MANIFEST; p. ej. Castilla y León 84 → 81 en 2019, Madrid 129 → 132). Faltan las 9 de aut03, aut04 y aut05: se fijan con otra lectura con el lector corregido.
- Pruebas: `test_escanos_autonomicas` 1.1.0 (circunscripciones repetidas, tabla fijada contra el plan y la huella).
- Riesgos: ninguno en datos; el K del catálogo y los contratos no cambian.
