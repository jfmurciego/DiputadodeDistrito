## 2026-12-03 — T-686 — La puerta de generación de P20 compara la fuente con el paquete del run, no el catálogo consigo mismo

- Causa: sin artefacto de evidencia explícito, «Validar puerta efectiva antes de Formación inicial» (resolver_interfaz) tomaba la fuente de `preparation_evidence` del propio catálogo y la validaba contra el contrato del mismo catálogo. En nac43 (catálogo con evidencia 2023 frente a un paquete 2025) daba verde por comparar algo consigo mismo.
- Cambio: P20 1.0.13 y `herramientas/puerta_paquete_p20.py` 1.0.0 (nuevo; no toca `_resolver_ejecucion_completa_core.py`, así no choca con T-666c). Sin artefacto explícito, la fuente del catálogo se compara con SOURCE_PACKAGE_RUN_ID / _ARTIFACT_NAME / _ARTIFACT_SHA256; sin paquete, o sin coincidencia en run, artefacto o sha256, rojo `GENERATION_CONTRACT_BLOCK: P20_PUERTA_PAQUETE: <motivo>`. Con artefacto explícito no cambia.
- Tabla de caminos de la puerta (el run de campaña siempre pasa el paquete de la puerta 01):
  | Camino | Antes | Ahora |
  |---|---|---|
  | Con artefacto: evidencia ≠ paquete en run / artefacto / sha256 | rojo | rojo (igual) |
  | Con artefacto: coincide | contrato y evidencia | igual |
  | Sin artefacto, sin paquete o incompleto | contra sí mismo | rojo `P20_PUERTA_PAQUETE` |
  | Sin artefacto, run, artefacto o sha256 distintos (nac43: 2023 frente a 2025) | verde/contra sí mismo | rojo `P20_PUERTA_PAQUETE` |
  | Sin artefacto, paquete que casa | contra sí mismo | sigue a contrato y evidencia del catálogo |
  | En campaña sin capturas del territorio (T-698) | rojo 26 | igual |
- Pruebas: `tests/test_t686_puerta_paquete.py` (bloque `run:` real con `bash -eo pipefail`, falla con la 1.0.12 y pasa con la 1.0.13); `tests/_t686.py` (deshacer), encadenado en `tests/_t379_3b.deshacer` y en `_puerta_anterior` de T-698; tests de T-684, T-690 y T-698 en verde; peso en `tests/tiempos_ci.json`.
- Riesgos: el botón de P20 sin paquete explícito y con `require_generation_gate` queda rojo (hoy solo lo activa la P00). No cambia la huella de implementación. Se fusiona después de las 52 y después de T-666c.
