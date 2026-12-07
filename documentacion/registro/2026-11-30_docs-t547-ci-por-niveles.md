## 2026-11-30 — T-547 — Diseño de la CI por niveles y del reparto de la suite

- **Causa:** cada PR fusionada gasta 66,5 min de jobs de media (medido: 32 PR, 26-11 → 30-11) y las PR solo de
  documentación esperan 10,8 min a `pruebas` y pagan la batería dos veces; el reparto de la suite usa tiempos del 07-11
  (243 de 521 ficheros sin tiempo, max/min entre grupos 2,8). Hallazgos G-5 y D-8 de T-509.
- **Cambio:** solo documentación: `docs/ESTUDIOS/T547_CI_POR_NIVELES_2026-11-30.md` (medición con la API REST de
  Actions y los logs de la nocturna 46253408641; cuatro niveles, opciones M e I, riesgos y criterio de aceptación para
  aprobar). Sin cambios en workflows ni en código.
- **Pruebas:** `tests.test_r015_invariantes.GovernanceHeaders`, `tests.test_t220_renombrado` y
  `herramientas/comprobar_guardian_main.py todo` en local.
- **Efectos:** ninguno hasta que el propietario apruebe el diseño (D-216) y, para la opción M, revise D-49.
