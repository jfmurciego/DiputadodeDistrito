## 2026-12-02 — T-696 — Tests que fijaban el estado vivo de nac22/nac52 (main en rojo tras las P10 de hoy)
- Causa: las P10 de nac12, 17, 18, 20-26 cambian el catálogo y los registros vivos; tres tests afirmaban el estado antiguo de un territorio concreto (main rojo en ee8535d, run 46985143274).
- Cambio (solo tests): `test_t570_linaje_nac_catalogo` 1.4.0 (nac22: ya no fija run/sha del paquete; exige paquete registrado y sin bloqueo de linaje, válido en cualquier estado); `test_t379_campana_estado` 1.1.0 (el estado verde/ámbar del paquete es sintético vía `_paquete`, no el de nac22/nac52 reales).
- Pruebas: ambos módulos en verde (45 tests). Simulación de 52 preparadas y cerradas en curso; resultado en la PR.
- Efectos: sin motor, política, workflows ni contratos. Sin no-automerge.
