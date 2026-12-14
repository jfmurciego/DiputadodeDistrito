## 2026-12-14 — T-461b — Medir el nomenclátor de partidos judiciales del Ministerio de Justicia

**Causa.** Los portales autonómicos no dieron las leyes de capitalidad (runs 49158312744 y 49158556527). El Ministerio publica un nomenclátor único de sedes y municipios (30-12-2025, sede en color).

**Cambio.** `espejo_fuente_oficial.py` 1.3.3 (`descubrir.tope_pagina`, `truncada`); `espejos_fuentes_oficiales.json` 1.5.0 con la entrada de descubrimiento `nomenclator-partidos-judiciales` (solo mide sha256 y bytes; no sube nada). Copias anteriores en `archivo/legacy/`.

**Pruebas.** `tests.test_t461b_medir_nomenclator`, `test_t448`, `test_t461b_espejo_capitalidad`, `GovernanceHeaders`.
