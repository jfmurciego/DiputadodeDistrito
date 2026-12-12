## 2026-12-11 — T-543 — Diseño del ejecutor único (solo documento)

- **Causa.** D-307 autoriza solo el documento de diseño; D-288 aprobó el alcance (P11-P30 en sombra) y absorbió T-540. El diseño del 05-12 estaba en `archivo/` con notación M y cifras antiguas.
- **Cambio.** Fichero nuevo `documentacion/ARQUITECTURA/EJECUTOR_UNICO.md` 1.0.0: etapas (P11-P30) con entradas, salida, código y puerta; restricciones heredadas de T-540; migración en sombra en cinco pasos con vuelta atrás; fecha de retirada propuesta; orden de trabajo y riesgos. No toca `.github/`, código ni datos.
- **Pruebas.** `git diff --stat` sin `.github/`; guardián y `GovernanceHeaders` en local.
- **Riesgos.** Ninguno funcional. La fecha de retirada es una propuesta; implementar exige tarea y, en `.github/`, autorización.
