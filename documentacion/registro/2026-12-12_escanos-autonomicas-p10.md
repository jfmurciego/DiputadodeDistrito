## 2026-12-12 — T-xx — Escaños de autonómicas por época: herramienta y tipo de solo lectura en P10

- Causa: opción A del propietario (12-12): K de cada época autonómica = escaños oficiales de la legislatura. El repositorio solo tiene votos y la nube no llega a `nazioenbehatokia.eus`.
- Cambio: `motor/herramientas/escanos_autonomicas.py` 1.0.0 (suma `eserlekuak`, comprueba total = suma por provincia, huella fijada por los MANIFEST) y P10 1.3.0 con el tipo «Escaños de autonómicas (solo lectura)» (job `p16_escanos`: R2 de lectura antes que el sitio; sin escribir en ningún sitio). Ficha `documentacion/autorizaciones/2026-12-12_escanos-autonomicas.md` (PREPARADA). Sin tocar M04, M05, huellas ni K.
- Pruebas: `test_escanos_autonomicas` (3, sin red); capa `_t800` que deshace el tipo nuevo en las equivalencias de P10.
- Riesgos: ninguno en datos; no se lanza nada hasta la frase del propietario.
