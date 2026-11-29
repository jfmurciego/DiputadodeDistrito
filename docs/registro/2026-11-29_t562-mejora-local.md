## 2026-11-29 — T-562 — Candidato «pulido» de Deslinde (mejora local exacta, D8)

- **Causa:** tras el exacto no había mejora local; el laboratorio L1 (T-509) mejoró la clave D8 en 6 de 6, pero con
  reloj y 4 hilos. Diseño aprobado (D-221): `docs/ESTUDIOS/T559_DISENO_MEJORA_LOCAL/DISENO.md`.
- **Cambio:** `paquetes/deslinde/src/deslinde/pulido.py` 1.0.0 (nuevo): el submodelo de L1 con 1 hilo, `random_seed`
  0, sin `max_time_in_seconds`; 12 unidades deterministas por etapa, presupuesto 30·K subproblemas y 300 unidades
  acumuladas; freno: ningún distrito por encima del desvío máximo de la semilla. `competicion.py` 1.6.0 → 1.7.0:
  candidato `pulido` tras el exacto (solo D8), bloque `pulido` en `huella_resultado` y `COMPETICION.json`
  (copia en `legacy/ddd_motor2/competicion_v1.6.0_20261126.py`). Deslinde 1.2.0 → 1.3.0 (catálogo de procedencia
  regenerado). `tests/test_t562_pulido.py` nuevo; `tests/test_motor2_aceptacion.py` 1.3.0 con `HUELLAS_FIJAS` (D8)
  regeneradas (NO_APLICA en los tres: el exacto demuestra el óptimo; planes iguales).
- **Pruebas (local, 4 núcleos):** dos competiciones (10 cadenas, D8) de nac50 y nac33: mismo ganador, composición y
  `huella_resultado`. nac50: gana `pulido` (frontera 945,2 → 839,3 km; partidas 8 → 8), 465–504 s. nac33: el exacto
  demuestra el óptimo, pulido NO_APLICA, 52–65 s. Calibrado nac50 (1 hilo): con 60 unidades por etapa se llega al
  resultado de L1 (partidas 3, 631,0 km), pero el pulido tarda 1.534 s; con 12 y 30, no.
- **Efectos:** cambia `huella_resultado` en todos los territorios D8; el mapa donde el pulido mejora. Nada regenerado
  ni publicado. Modo de 00: «Generar desde fuente territorial acreditada» (o «Ejecutar desde el principio»).
