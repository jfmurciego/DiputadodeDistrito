## 2026-12-02 — M04 7.6.9 — Residual encerrado: reintento con pasarela abierta (Madrid 2025, parcial)

- **Causa.** Run 46834486074, job 143337962518 (nac28, P24, 2025, «Desde el principio»): «componente abierto sin
  cardinalidad factible provincia 28: {'units': 1, 'pop': 75363, 'kmin': 1, 'kmax': 0, 'ids': ['28:28074:R']}».
  Reproducido en local con el paquete 2025 (`inputs/partes`): M01 4.518 secciones, M02 12.410 aristas, M03 0 aislados,
  M04 el mismo error. Los núcleos de cada municipio dividido se colocan sin mirar a los vecinos: con 2025 (media
  120.574, suelo 102.488, techo 138.660) el residual de Leganés (75.363) queda rodeado por su U1, el U1 de Alcorcón y
  el U25 de Madrid; en 2023 lindaba con los residuales de Alcorcón, Fuenlabrada y Getafe.
- **Cambio.** `ddd_core/m04_seed_engine.py` 7.6.9: solo tras ese fallo, o si queda una unidad abierta bajo el suelo
  que supera el techo con cualquier vecina, repite la formación forzando que el residual del municipio afectado
  contenga una sección fronteriza hacia la zona abierta (o hacia la unidad encerrada). No cambia suelo, techo, K ni
  atomicidad; lo que hoy pasa no cambia (regresión certificada de M04 en verde).
- **Pendiente (decisión del propietario).** Con 7.6.9, Madrid pasa M04, pero M05 deja Coslada (80.365) sola bajo el
  suelo: el único residual de Madrid se va al oeste para dar servicio a Pozuelo (89.474, encerrado) y deja el este.
- **Pruebas.** `tests/test_m04_residual_encerrado.py` (10); tests de M04, huellas y R015 en verde.
- **Modo de la 00/P00.** Cambia M04: «Desde el principio».
- **D-261 (en curso, sin cerrar).** `m04_seed_engine_v7410.py` 7.4.19 admite una lista de restos (`<prov>:<mun>:R` y
  `<prov>:<mun>:2:R`). La fachada, con `validation.large_capital_min_full_districts` (N) y una unidad abierta
  infactible, convierte en segundo resto el núcleo que más linda con ella. Madrid local (N=20, D-261/D-263, solo Madrid): Pozuelo + segundo
  resto = 138.202 (cabe), pero M05 deja 4 distritos fuera: Tres Cantos 54.506, Majadahonda 73.662, sierra 74.332 y
  sur 219.243. Sin demostrar si es infactible o falta de búsqueda. Faltan validadores R012 (M05, validar_ejecucion,
  verificador independiente, certificador, motor2) con el umbral.
- **Estudio D-261 (2 h, local).** CP-SAT sobre la zona abierta con dos restos (180 unidades en 25 distritos, 426
  aristas, conexidad por flujo, suelo y techo): UNKNOWN a los 7.000 s. Deslinde (canónico + 5 cadenas GerryChain):
  el canónico es inválido (4 distritos duros) y las cadenas no arrancan (BASELINE_INVALID, rc 42). Sin decidir.
