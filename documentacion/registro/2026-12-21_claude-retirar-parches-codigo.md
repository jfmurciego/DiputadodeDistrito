## 2026-12-21 — Motor de mapas — Retirar P38 y P39 del M05, que la medición dio como neutros (borrador)

- **Causa.** Con el parche apagado, el mapa tiene la misma huella que el control de su territorio en los 52 nac y en 13-15 aut (P38 en nac y 15 aut; P39 en nac y 13 aut; aut03, aut11, aut13 y aut17 sin medir). Detalle en `documentacion/diagnostico/RESULTADOS_MEDICION_PARCHES.md`.
- **Cambio.** `ddd_core/m05_opt_engine_v741.py` 7.4.8 (copia 7.4.7 en `archivo/legacy/`): P38 (`bounds_move_ok` solo acepta quedar dentro, como en 7.4.3) y P39 (sin disciplina municipal movimiento a movimiento; la regla sigue en el validador). Prueba `test_m05_salida_sobre_techo` 1.1.0 (copia 1.0.0).
- **Pendiente.** Borrador: es criterio del propietario (D-286). No se retira P36 (cambia nac01) ni P33/P34 (nac30). Sin fusionar.
