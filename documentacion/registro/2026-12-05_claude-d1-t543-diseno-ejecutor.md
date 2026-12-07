## 2026-12-05 — T-543 — D1: diseño del ejecutor único (solo diseño)

- **Causa.** Criterio de T-543 (informe de la investigación del 28-11, B-2): documento de diseño con etapas, migración en sombra y fecha de retirada de la ruta vieja. Hoy el orden de las etapas vive en 12.048 líneas de YAML repartidas en 11 workflows y solo M01–M08 corren fuera de Actions. Orden del Planificador del 05-12.
- **Cambio.** Solo `docs/ESTUDIOS/T543_EJECUTOR_UNICO/DISENO.md` 1.0.0: las etapas con entradas, salida, código y puerta, y qué se reutiliza (`procedimiento.sh`, `reanudacion.py`, `producto_r2.py`, `bateria_motor`); la migración en sombra en cinco pasos con vuelta atrás; la fecha de retirada propuesta (no antes de las 52, de Deslinde nuevo y del 31-01-2027, y tras tres campañas sin diferencias); riesgos y tres preguntas al propietario. No toca `.github/`.
- **Pruebas.** `git diff --stat` sin `.github/`; guardián, `GovernanceHeaders` y `test_t220_renombrado` en local.
- **Riesgos.** Reabre D-143 (y roza D-129, D-130, D-145): el diseño no autoriza implementar. La fecha de retirada es una propuesta. Sin efecto en motor, workflows ni huellas.
