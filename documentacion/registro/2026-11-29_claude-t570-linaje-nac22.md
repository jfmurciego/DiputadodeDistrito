## 2026-11-29 — T-570 — Congreso Huesca (nac22): linaje fuente→producto roto por una P10 posterior

- **Causa:** la P10 del 23-11 (commit 2b0b709b, run 45141456090) re-registró el paquete fuente de nac22 en
  `configuracion/catalogo_preparacion.yaml` (`preparation_evidence`) y `orchestracion/catalogo_procedencia.json`. El producto
  M06 vigente (run 43772965482, `territorios/nac22/evidencia/generaciones_m06/43772965482.json`, `inputs.source_package_artifact`)
  enlaza el paquete 43772965482 (sha256 5eb0cd85…). `resolver_activos_durables.py` (~l. 492-511) compara fuente del catálogo y
  fuente del manifiesto: `DURABLE_LINEAGE_INCOMPATIBLE: territorial_source→territorial_product`, con registro 2023 y con el 2026 simulado.
  El contenido es el mismo (`package_sha256` 25a2511f… idéntico en ambos recibos); solo cambia el artefacto subido.
- **Cambio (solo datos):** `preparation_evidence`, procedencia y `generation_preflight_2025.json` de nac22 vuelven al recibo 43772965482 (que sigue en
  `territorios/nac22/evidencia/fuentes_territoriales/2025/0ec27f25…/43772965482/`). Sin cambios de motor ni workflow.
- **Pruebas:** `tests/test_t570_linaje_nac_catalogo.py` 1.0.0 (falla antes, pasa después): nac22 apunta al paquete literal y las 52
  planifican con `reuse` sin bloqueo de linaje. Barrido 52 con registro 2023 y con 2026 simulado: solo nac22 bloqueaba; ahora
  ninguna, y con 2026 simulado `run_prepare_electoral=true` en las 52.
- **Riesgos:** una nueva P10 sobre un territorio con producto M06 vuelve a romper el linaje; el test lo detecta en CI.
  Si la P10 de nac22 del 23-11 debía cambiar el paquete fuente, hará falta regenerar el M06 (lanzamiento, no incluido).
