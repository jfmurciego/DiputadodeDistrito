## 2026-12-11 — T-790 — Sevilla: el óptimo de partidas es 9 con la población de 2025

Causa: T-523 (#1540) dio 9 demarcaciones partidas en Sevilla y el test T-502 esperaba el 6 de T-466. Cambia el dato, no el criterio: con el techo del 115 % del contrato, Dos Hermanas cabía en 2023 (138.991 ≤ 140.831, indivisible, distrito forzado al +13,497 %) y no cabe en 2025 (142.463 > 142.145, divisible, 112 átomos). El exceso sobre el 8 % baja a 0 antes que las partidas en D8 y eso cuesta 3 partidas. No interviene la escalera D-268.
Cambio: `pruebas/tests/test_t502_sevilla_exacto.py` 1.2.0 espera 9 con entradas de 2025 y 6 con las de 2023; el año sale del contrato en ENTRADAS.json o de DDD_T502_ANIO. Pendiente: el 9 no tiene certificado de un segundo resolutor (HiGHS no cerró en T-523).
Pruebas: el test se salta sin entradas de la batería (como antes); los dos casos nuevos del año pasan en local.
Riesgos: ninguno; no toca el motor ni las huellas.
