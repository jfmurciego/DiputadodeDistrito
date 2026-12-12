## 2026-12-12 — T-xx — Épocas del histórico autonómico (qué elección rige en cada época)

- Causa: tema «histórico de autonómicas del ciclo anterior»: mismas cinco épocas que las generales (D-125). Faltaba fijar, por comunidad y época, la elección que rige y si tiene voto por sección (D-113).
- Cambio: `motor/herramientas/epocas_autonomicas.py` 1.0.0 y `motor/configuracion/historico_epoca/epocas_autonomicas.csv` (5 × 19 filas, derivadas del calendario y de las fechas de los contratos de época). Aplicables: 7, 11, 11, 11 y 14 comunidades por época; el resto con motivo (previa a 2011, sin voto por sección, o sin parlamento anterior a 2023). Sin tocar M04, M05, huellas, K ni contratos.
- Pruebas: `pruebas/tests/test_epocas_autonomicas.py` (6, sin red).
- Riesgos: ninguno en datos; no se genera ningún mapa ni se publica.
