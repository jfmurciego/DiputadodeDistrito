## 2026-12-02 — T-672b — Afinado de la exención de linaje del test T-570

- Causa: la revisión del Coordinador de #1224 dejó dos menores: la exención cubría cualquier error `DURABLE_LINEAGE`, y la pendiente solo comparaba `source.run_id` y el sha256 con `preparation_evidence`.
- Cambio: solo `tests/test_t570_linaje_nac_catalogo.py` (1.2.0). La exención se limita al bloqueo `territorial_source→territorial_product`; cualquier otra contradicción de linaje sigue contando. La pendiente exige además que `run_id` del preflight coincida con `preparation_evidence`.
- Pruebas: `python -m unittest tests.test_t570_linaje_nac_catalogo` (7 OK). Casos nuevos: otro enlace de linaje con pendiente explícita → bloquea; `run_id` de nivel superior distinto (con `source` igual) → no es pendiente.
- Riesgos: ninguno para el motor (solo test).
