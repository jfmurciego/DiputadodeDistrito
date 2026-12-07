## 2026-12-05 — T-543 — D3: restricciones de diseño de T-540 (absorbida por el ejecutor único)

- **Causa.** D-288 aprueba el diseño de T-543 (ejecutor único en sombra) y el Planificador absorbe T-540 en él: juntar jobs de `p20-distritos.yml` ahora sería trabajo doble y riesgo con cadenas en vuelo. El hallazgo de D3 sobre cómo está construido P20 debe quedar como restricción del diseño.
- **Cambio.** Solo `docs/tareas/T-543.md`: tres restricciones (P24 y `pre_m04_evidence` entre `m03` y `m04`, un job solo admite un entorno; tres timeouts de 240 minutos contra el tope de 360; la ancla `&module_steps`, los consumidores y que los tiempos solo se miden con una 00 real). No toca workflows, código ni el plan.
- **Pruebas.** `generar_tablero.py --comprobar`, `test_t514_fichas`, guardián, `GovernanceHeaders` y `test_t220_renombrado` en local.
- **Riesgos.** Ninguno funcional: solo documentación.
