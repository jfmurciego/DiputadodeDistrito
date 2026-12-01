## 2026-12-01 — T-612 — La preparación deja de escribir el catálogo territorial maestro y el 56 ya no tapa un registro fallido

- **Causa del código 3.** Cuarto intento de Tarragona (run 46637207433, job 142638296571): «Capturar el registro (campaña)» rechazó
  `configuracion/catalogo_territorios_espana_2025.yaml` con CAPTURA_RUTA_NO_ROBOT (D-147). El fichero existe en `main` y no le falta
  nada: la fila de nac43 (K=7, fuente y motivación) coincide con su contrato. Lo que cambiaba era solo su `status`: al registrar,
  `materializar_contrato_generacion.update_master_entry` lo pasaba de `generation_ready` a `source_prepared_pending_pre_m04`; después,
  la puerta pre-M04 (`materializar_evidencia_pre_m04`) lo volvía a poner en `generation_ready` o lo dejaba pendiente. Es un efecto
  colateral: ese `status` repite, sin edición, el estado que ya vive por edición en `configuracion/catalogo_preparacion.yaml`
  (`generation_enabled`, evidencia) y en el contrato (`generation_state`, `meta.status`). Nada fuera de esas dos herramientas y de
  la comprobación de registro durable lo lee. Los 120 contratos con fila en el maestro coinciden con él en K, `k_source` y `k_rationale`.
- **Causa del código 56.** Es una cascada del 3. Con `p11_registrar` en failure, `p11_generation_pending` sale skipped (su `if` exige el
  registro en success), y «Verificar resultado durable de preparación» comprobaba el PENDING antes que el registro. Por eso el mensaje
  decía «no quedó persistido su estado PENDING: skipped» en lugar de nombrar el registro fallido.
- **Segunda capa del código 3, sin resolver aquí (decisión del propietario).** La cadena local de nac43, con el maestro ya arreglado,
  la rechaza en la misma captura por `territorios/nac43/config/nac43_2025.yaml` (el contrato pasa del paquete de 2023 al de 2025: años,
  `package_sha256`, sha256 de las fuentes, `status`, `generation_enabled` y la retirada de `pre_m04_*`) y por
  `territorios/nac43/evidencia/fuentes_territoriales/2025/<identidad>/<run>/fuentes_oficiales.yaml`. RUTAS_ROBOT solo admite `.json`
  bajo `evidencia/` y nada bajo `config/`. No hay un dato de referencia que se pueda versionar antes: el paquete no es reproducible
  entre runner y local (`a006b00b…` en el run frente a `a7e28240…` en local, con la misma declaración), el contrato lleva campos de
  ciclo de vida, y P20 lo vuelve a escribir al acreditar pre-M04 (capturas `pre_m04_evidence` y `registrar`). Hay dos salidas, y las
  dos piden decisión: ampliar RUTAS_ROBOT (D-147), o preparar y acreditar nac43 fuera de campaña (P10 y P20 con registro directo en
  `main`) antes de la campaña.
- **Cambio.** `materializar_contrato_generacion.py` (h): `update_master_entry` nunca escribe el `status`. Con la fila ya en producción solo
  comprueba K, `k_source`, `k_rationale`, `contract_level` y `production_authorization`; si algo difiere, falla con
  MASTER_DESALINEADO, porque el maestro se corrige por PR. Solo el alta de un territorio nuevo (fila bootstrap, sin K) recibe esos datos. `materializar_evidencia_pre_m04.py` 1.0.3: registrar PENDING, BLOCKED o ENABLED ya no toca el maestro.
  `persistir_evidencia_pre_m04_operacional.py` 1.0.1: el registro durable ya no exige el `status` del maestro. `p10-fuentes.yml` 1.0.10:
  el 56 solo aplica con el registro en success; si el registro falla, el paso lo dice (::error::) y sale con REGISTRATION_FAILURE.
  No cambia `RUTAS_ROBOT` ni la política del robot.
- **Pruebas.** `tests/test_t612_catalogo_maestro.py` (nuevo, en directorios temporales). En `main` fallan 4 casos y en la rama pasan
  todos: registrar PENDING o BLOCKED deja el maestro intacto; `update_master_entry` no escribe y falla cerrado ante una K o una
  motivación distintas; registro en failure con PENDING en skipped no da 56 y nombra el registro; registro en success con PENDING en
  skipped sigue dando 56. `tests/_t612.py` deshace el cambio del paso para las comparaciones congeladas (`_t379_3b`, `test_t375`).
  Cadena local de nac43 con las órdenes del workflow (preparar, registrar con captura de campaña, PENDING con captura, resultado y
  siguientes): log en la PR.
- **Riesgos.** El `status` del maestro queda fijo en `generation_ready` para las 119 filas. Para saber si un territorio puede generar
  en una edición hay que mirar `catalogo_preparacion.yaml` o el contrato, que ya eran la fuente de verdad. Si una política futura
  cambia K, la preparación falla con MASTER_DESALINEADO hasta que una PR actualice el maestro con su fuente.
