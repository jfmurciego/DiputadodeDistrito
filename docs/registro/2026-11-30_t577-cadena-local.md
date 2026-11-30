## 2026-11-30 — T-577 — Cadena local de nac42 y nac43 con el exacto a un hilo y el pulido (informe)

- **Causa:** la regeneración se lanzará con el exacto a un hilo (#1061) y el pulido (#1068) sin que nadie haya recorrido la
  cadena completa con ellos fuera de la competición aislada.
- **Cambio:** solo documentación: `docs/ESTUDIOS/T577_CADENA_LOCAL/INFORME.md` (etapas, reloj y puertas por territorio).
- **Pruebas (local, rama de #1068 con `main` fusionado, sin empujar):** nac43 gana `pulido`, composición `15b3f2286b60`
  (= medición de T-562), competición 625,8 s (esperado 8 min), M07 PASS, M08 OK; nac42 K=1: exacto y pulido NO_APLICA,
  ganador canónico, M07 PASS, M08 OK. Sin avisos en los logs.
- **Efectos:** ninguno en motor, contratos ni datos; nada lanzado, publicado ni fusionado. Riesgo anotado: el tiempo de
  nac43 supera el esperado de la ficha de campaña.
