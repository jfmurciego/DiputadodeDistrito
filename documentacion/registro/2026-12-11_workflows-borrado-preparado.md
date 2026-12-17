## 2026-12-11 — Workflows: uno por número y PAUT — borrado de ejecuciones preparado

Causa: tema «Workflows» (D-239, D-245). Inventario por REST: `.github/workflows/` ya tiene un workflow por número (P00, P10, P20, P30, P40, P50, P70, P80), PAUT y dos internos reutilizables (cadena de la P00 y puerta de validación); no hay workflow muerto o duplicado que retirar.
Cambio: solo documentación. Ficha `documentacion/autorizaciones/2026-12-12_borrado-ejecuciones-workflows-retirados.md` (7 ejecuciones de `espejo-guiones-so.yml`, el único retirado que aún se ve) para el sábado 12-12 desde las 6:05; no se borra ni se lanza nada. Los dos internos no se tocan (esperan al ejecutor único, T-543/T-549).
Pruebas: ninguna de código; sin cambios en workflows ni en el motor.
Riesgos: ninguno; el borrado exige frase del propietario al Operador.
