## 2026-12-12 — T-777 — P80 comparativa: el plan de GerryChain se leía mal

- Causa: en el run 48915069457 el estado ya se bajaba, pero GerryChain salía «NO ES PARTICIÓN VÁLIDA» en nac50, nac46 y nac28: `ejecutar_gerrychain` iteraba `assignment` (que recorre los distritos) en vez de los nodos, y el medidor veía un plan que no cubría los nodos. En nac42 (K=1) ReCom no puede arrancar y en nac35 el plan canónico supera la tolerancia (los límites de GerryChain son estrictos): ambos abortaban con traza.
- Cambio: `comparativa_smc_gerrychain.py` 1.1.0 lee el plan por nodo; con K=1, canónico fuera de tolerancia o ReCom sin movimiento la fila sale `NO_DISPONIBLE` con el motivo y no aborta; el informe muestra el motivo de un plan inválido.
- Pruebas: dos casos nuevos en `test_comparativa_smc_gerrychain` (uno con GerryChain real si está instalado).
- Efectos: sin 00; no escribe en R2 ni en main.
