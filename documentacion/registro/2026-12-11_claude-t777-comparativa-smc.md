## 2026-12-11 — T-777 — Comparativa del plan canónico con GerryChain y redist

- Causa: D-73 y D-86 piden comparar con GerryChain (ReCom) y redist (SMC) en los mismos territorios y reglas; no había herramienta.
- Cambio: `motor/herramientas/comparativa_smc_gerrychain.py` 1.0.0 y `redist_smc.R` 1.0.0. Un medidor común (distritos, contigüidad, desvío máximo, fuera de tolerancia, municipios partidos) juzga el plan canónico, una cadena ReCom desde él y el SMC de redist. Prueba `test_comparativa_smc_gerrychain` (17 casos, con un Rscript falso y la cadena inyectada).
- Pruebas: la cadena ReCom se probó a mano con GerryChain 1.0.0 en una rejilla de 36 nodos; el script de R no se ha ejecutado (sin R en la sesión de desarrollo).
- Pendiente: el exportador del «caso» JSON de Soria, Zaragoza, Valencia, Madrid y Las Palmas desde los estados de un run (grafo y composición); necesita datos que no están en el repositorio. Sin ejecuciones.
- Efectos: no toca motor, huellas ni workflows; sin 00; no publica.
