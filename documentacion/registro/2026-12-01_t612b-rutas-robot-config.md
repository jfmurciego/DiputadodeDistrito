## 2026-12-01 — T-612b — RUTAS_ROBOT admite las tres rutas YAML de la preparación territorial de 2025

- **Causa.** Tras T-612 (#1158), la captura de campaña de Tarragona (nac43) seguía saliendo con CAPTURA_RUTA_NO_ROBOT (código 3):
  la preparación de 2025 reescribe `territorios/nac43/config/nac43_2025.yaml` y escribe
  `territorios/nac43/evidencia/fuentes_territoriales/2025/<identidad sha256>/<run>/fuentes_oficiales.yaml`. RUTAS_ROBOT no admitía
  nada bajo `config/` y, bajo `evidencia/`, solo `.json`. `config/fuentes_oficiales.yaml` está en el mismo caso.
- **Decisión.** D-249, opción A. El propietario dio la orden en el chat de la tarea el 01-12: «Autorizo ampliar RUTAS_ROBOT con las
  rutas 1, 2 y 3 (T-612b)».
- **Cambio.** `p90-automatico.yml` 1.7.1 (copia en `legacy/workflows/p90-automatico_v1.7.0_20261201.yml`). RUTAS_ROBOT añade
  `territorios/nac(NN)/config/(nac\3_2025|fuentes_oficiales)\.yaml` (la retrorreferencia ata el NN del nombre al de la carpeta) y
  `territorios/nacNN/evidencia/fuentes_territoriales/2025/[0-9a-f]{64}/[0-9]+/fuentes_oficiales\.yaml`, solo para nac01..nac52.
  La captura y el cierre de «P00 Campaña» leen la misma lista (`campana_estado.rutas_robot`). `configuracion/catalogo_preparacion.yaml`
  sigue siendo la única excepción. `tests/_t612b.py` deshace el cambio para las comparaciones congeladas, y lo aplica `tests/_t583.deshacer`.
- **Pruebas.** `tests/test_t612b_rutas_robot.py` (nuevo) cubre seis rutas admitidas y dieciocho vecinas rechazadas: aut, nac53, nac00,
  `nac43_2023.yaml`, otro fichero de `config/`, `.yaml` en otra carpeta de evidencia, otro año, sha corto o en mayúsculas, run no
  numérico, otro nombre, NN del nombre distinto del de la carpeta y salidas con «..». Comprueba con Python y con el `grep -vE` del job `cambios`. En `main` fallan 7 casos y en la rama pasan
  todos. Los 36 módulos que leen P90 o la captura pasan (524 tests). Cadena local de nac43 con las órdenes de `p10-fuentes.yml`:
  declaración, adquisición, ensayo, registro y captura de campaña con rc 0, que antes daba rc 3. Log en la PR.
- **Riesgos.** Un push de robot que solo toque esas rutas pasa el guardián y la nocturna, no la batería completa. Esto incluye el
  contrato de 2025 de una provincia, que antes disparaba la batería de contratos. Un contrato roto por un robot aparecería en la
  nocturna, no en el push.
