## 2026-11-29 — T-561 — Exacto de Deslinde con un solo hilo

- **Causa:** con 4 hilos el exacto no se repite cuando una etapa no cierra (T-558: Tarragona, Castellón, Badajoz,
  Cantabria); con uno, 50 de 50 ejecuciones iguales en 20 territorios. Diseño aprobado (D-223):
  `docs/ESTUDIOS/T561_DISENO_HILOS1/DISENO.md`.
- **Cambio:** `paquetes/deslinde/src/deslinde/exacto.py` 1.1.0 → 1.2.0: `HILOS = 1`, `MODELO` 1.0.0 → 1.1.0,
  `TIEMPO_DETERMINISTA` sigue en 60; cabecera corregida (copia en `legacy/ddd_motor2/exacto_v1.1.0_20261126.py`).
  Test nuevo `tests/test_t561_exacto_modelo.py`: tabla `MODELO → (HILOS, TIEMPO_DETERMINISTA)`; falla si cambian sin
  subir `MODELO`. `tests/test_t503_exacto_tamano.py` 1.2.0 espera `version` 1.1.0. Deslinde sigue en 1.2.0 (catálogo
  de procedencia sin cambios).
  `tests/test_motor2_aceptacion.py` 1.2.0: `HUELLAS_FIJAS` (D8) de soria, alava y aut19 regeneradas (solo cambia
  `MODELO` en la huella); copia 1.1.0 en `legacy/tests/`.
- **Pruebas (local):** guion de T-558 sin parche, dos ejecuciones simultáneas por territorio: nac43 y nac12 dan el
  mismo ganador (exacto), clave D8, composición, `huella_resultado` y cotas; composición nac43 `9d20d1f3b3cd`, nac12
  `ed1d920c3e48`, iguales a T-558 con un hilo; 194–202 s; 13 candidatos válidos, sin `ModuleNotFoundError`.
  Con `HILOS = 4` y `MODELO` 1.1.0 el test nuevo falla.
- **Efectos:** cambia `huella_resultado` en todos los territorios D8 (el bloque `exacto` entra siempre); el mapa solo
  donde el exacto aplica. Nada regenerado ni publicado.
