## 2026-12-01 — T-609 — La P80 no valida un paquete de fuentes de otra referencia temporal

- **Causa**: la P80 de nac42, «motor vigente» (run 46622745179, job 142556694547), terminó en BATERIA_PAQUETE_P10_CORRUPTO: la
  batería bajó el paquete P10 del contrato (2023) y lo validó contra la referencia de `fuentes_oficiales.yaml` (2025, D-236).
  Los 52 territorios del Congreso están así: contrato y paquete de 2023, referencia 2025. El aviso remitía a P71, que no lo arregla.
- **Cambio** (`herramientas/bateria_motor.py` 1.6.0): antes de bajar nada, `entradas` compara los años del contrato con la referencia
  y pregunta al comprobador de T-600 (`campana_estado.causa_paquete_territorial`, sin duplicarlo) por el paquete registrado.
  Contrato de otra referencia: para con BATERIA_CONTRATO_OTRA_REFERENCIA (no baja, no valida, no calcula). Contrato de la referencia
  y paquete registrado de otra: prepara las fuentes de la referencia desde las copias nacionales verificadas (solo sus ediciones;
  2025 sale de `inputs/partes`). Otra causa del comprobador: BATERIA_PAQUETE_P10_SIN_REFERENCIA. Las autonómicas no cambian.
- **Pruebas**: `tests/test_t609_p80_referencia.py` (el caso nac42 falla en `main` y pasa aquí); `tests/test_t298_espejo_ine.py`
  ajustado al nuevo paso previo. `bateria_motor.py entradas nac42` en local para al instante sin escribir nada.
- **Riesgos**: ninguna P80 del Congreso pasa hasta que su contrato se genere con 2025 (P00 del territorio) y su paquete esté en R2.
