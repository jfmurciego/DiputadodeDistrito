## 2026-12-02 — T-683 (i) — Reintentos con espera creciente en la adquisición del INE

Causa: en la regeneración de los 52 mapas, P10 cae en `secciones_censales` (API OGC del geoserver del INE) con «Remote end closed connection without response» (nac22, run 46885089168; también nac12, 18, 21, 23 y 24). `live_fetch` daba 4 intentos con 1, 2 y 4 s de espera: no cubre un corte de varios segundos.
Cambio: `herramientas/adquirir_fuentes_oficiales.py` 1.4.4 (copia 1.4.3 en `legacy/herramientas/`): 6 intentos con espera 5, 10, 20, 40 y 60 s (hasta 135 s por petición). Mismas URL, mismos bytes, misma huella; el parámetro `sleep` permite probarlo sin esperar.
Pruebas: `tests/test_t683_reintentos_ine.py` 1.0.0 (4 casos, servidor local que cierra la conexión sin responder: sin cortes no espera; 5 cortes y recupera con 5/10/20/40/60; agota los intentos y dice la causa; esperas crecientes).
Riesgos: solo herramienta, sin workflow ni motor; no cambia huellas ni exige modo de 00. Si el geoserver sigue cortando tras 135 s por petición, queda el espejo de la T-683 (ii). Esperas de hasta ~2 min por provincia con el servicio caído (el job tiene 120 min).
