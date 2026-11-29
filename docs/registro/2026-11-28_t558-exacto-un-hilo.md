## 2026-11-29 — T-558 — El exacto de Deslinde con un solo hilo (medición)

- **Causa:** D-219. T-519 vio que con 4 hilos el exacto no se repite cuando una etapa no cierra (nac43 da dos mapas,
  nac12 dos huellas) y propuso, sin medir, `HILOS = 1`.
- **Medición** (`docs/ESTUDIOS/T558_EXACTO_UN_HILO/INFORME.md`, `COMPARACION.csv`; motor real, en local): las 20
  ejecuciones de T-519 con un hilo y 6 más en Valladolid, La Rioja y Burgos. Todo se repite (26 de 26). El ganador no
  cambia; el mapa cambia en nac43 (mejora 14,3 km de frontera) y en nac41 (empeora 1,3 km). Reloj máximo 272 s. Un hilo
  con el doble de tiempo determinista no arregla nac41 y lleva nac43 a casi 10 min.
- **Cambio:** solo el estudio (parches, guion, comparación y resultados). El motor de `main` no cambia; recomendación y
  criterio de aceptación en el informe, no implementados.
- **Pruebas:** `bash docs/ESTUDIOS/T558_EXACTO_UN_HILO/repetir.sh` (unos 46 min). Nada lanzado ni publicado.
- **Segunda parte** (los 12 de T-507 que faltaban, en reposo y con carga, más una referencia con 4 hilos): todo se
  repite (24 de 24; 50 de 50 en los 20). El mapa frente a T-507 cambia en nac18 (Granada: gana el exacto, 1 partida
  menos y −64,3 km); nac06, nac17, nac31 y nac45 siguen sin solución en la primera etapa. Máximo 241 s. `repetir.sh`
  1.2.0 (tope de 10 min) y `comparar.py` 1.1.0 (columna `mapa_T507`).
