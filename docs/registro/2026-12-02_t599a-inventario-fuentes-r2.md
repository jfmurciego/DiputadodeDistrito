## 2026-12-02 — T-599a — Inventario de fuentes del histórico que faltan en R2, guía de subida y estado de T-393 y P43 (solo documento)

Causa: T-599 (histórico por época) requiere fuentes que el propietario sube a R2; no había una lista exacta ni una guía, y el índice `fuentes_r2.json` quedó con estados anteriores a la subida del 16-11.
Cambio: `docs/ESTUDIOS/T599a_FUENTES_HISTORICO_R2/INVENTARIO_Y_GUIA.md` 1.0.0: 10 piezas (8 que exigen los contratos de época y 2 sueltas) con URL oficial, sha256 del repositorio y motivo; guía paso a paso en PowerShell; estado de T-393 (ids sin implementar) y P43 (sin modo histórico en P40) y qué decide el propietario. Sin código, workflows ni datos.
Pruebas: ninguna (documento); GovernanceHeaders y guardián. R2 no se pudo leer desde la nube (sin `aws` ni `R2_ACCOUNT_ID`): el inventario es el del repositorio y el documento lo declara.
Riesgos: ninguno en ejecución; no cambia huellas.
