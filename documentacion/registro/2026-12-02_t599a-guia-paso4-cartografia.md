## 2026-12-02 — T-599a — Corrección del paso 4 de la guía de subida: la cartografía del Censo 2011 ya está en el script

Criterios (D-216). Qué pasa hoy: el paso 4 de `INVENTARIO_Y_GUIA.md` dice que la cartografía del Censo 2011 no está en el script de subida; desde #1214 (`espejo_ine_observatorio_r2.ps1` 1.2.0) el grupo `padron` sube las dos piezas (3 con la tabla 30832) con comprobación de sha256. Por qué: quien siga la guía no la subiría o avisaría sin necesidad. Qué recibe: los pasos 3 y 4 describen el comportamiento real. Qué pasa si no: guía contradictoria con el script. Criterio de aceptación: la guía no dice que falte en el script y cita #1214 y la clave de R2.

Cambio: `docs/ESTUDIOS/T599a_FUENTES_HISTORICO_R2/INVENTARIO_Y_GUIA.md` 1.0.1 (copia 1.0.0 en `legacy/docs/`). Solo documentación; sin riesgos ni efecto en huellas.
