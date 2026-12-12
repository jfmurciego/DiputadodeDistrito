## 2026-12-12 — T-785 — Andalucía 2026-05: vía oficial SIEL en la P77

**Causa.** Los votos por sección de aut01 (Andalucía 2026) salen del Observatorio (`secundaria`) aunque el adaptador SIEL ya valida el snapshot oficial (reconciliado con BOJA y con los controles provinciales de la Junta). Faltaba llevarlo a la P77.

**Cambio.**
- `herramientas/siel_a_secciones.py` 1.0.0 (nuevo): valida el snapshot con `adaptador_siel_andalucia_2026.build` y lo traduce a `secciones.csv` + MANIFEST (`ddd-oficial-autonomicas/1.0`), con el CERA fuera y declarado.
- `herramientas/reagregacion_autonomicas_secciones.py` 1.0.0 → 1.0.1: suma aut01 y `--seccionado-historico` (aut01 usa el seccionado 2024 que declara el Observatorio).
- `herramientas/reagregar_votos_aut.py` 1.0.9 (**fichero compartido**, misma PR): `SECCIONES` suma aut01, con el release `fuente-siel-andalucia-202605` (tres ficheros: `manifest.json`, `andalucia_2026_siel_secciones.csv`, `andalucia_2026_siel_cera_provincias.csv`).
- Tests: `test_t785_siel_a_secciones` 1.0.0, `test_t747i_reagregacion_secciones` 1.0.1, `test_t747a_reagregar_votos_aut` 1.0.3.

**Riesgos.** Sin ese release la P77 de aut01 sigue por el Observatorio, igual que hoy. El snapshot no está en ningún sitio del repo ni de R2: lo genera `adquirir_siel_andalucia_2026.py` desde la red de la Junta (no alcanzable desde la nube) y lo sube el Operador. No probado con datos reales.
