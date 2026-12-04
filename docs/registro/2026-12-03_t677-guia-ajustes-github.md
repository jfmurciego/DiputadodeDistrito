## 2026-12-03 — T-677 — Guía de ajustes del repositorio en GitHub (T-551)

- Causa: revisión de seguridad T-677. Los ajustes de GitHub y Cloudflare los aplica el propietario y no estaban recogidos en ninguna guía.
- Cambio: `docs/GUIA_AJUSTES_GITHUB.md` 1.0.0 describe el estado objetivo y cómo comprobarlo: regla de `main` con revisión de code owners, solo squash, token de Actions de solo lectura, entornos limitados a `main`, llaves de R2 por uso y en entornos, y acceso.
- Pruebas: `GovernanceHeaders`, `test_t220_renombrado` y el guardián en local.
- Riesgos: solo documentación; no cambia workflows ni ajustes. No se lanza ni se publica nada.
