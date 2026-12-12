## 2026-12-12 — T-531 — Datos abiertos por distrito: paquete reutilizable en el sitio

**Causa.** `paquete_datos_abiertos.py` (T-531) ya generaba `datapackage.json` (licencia y sha256 por GeoJSON y CSV), los votos por partido y el JSON-LD, pero la P40 no lo ejecutaba: el sitio publicaba solo `INDEX.json`, los CSV de ganador y las fichas.

**Cambio.** `p40-publicacion.yml` 1.15.1 → 1.15.2 (**fichero compartido**): tras `--materializar`, `empaquetar` y `validar` sobre `/tmp/site-candidate/datos` (el paso falla si algo no cuadra con `INDEX.json`). Copia 1.15.1 a `archivo/legacy/workflows/`; poda `metricas-proceso_v1.0.1` (sin citas) (límite de T-585).

**Pendiente.** Licencia: la vigente en el paquete es CC BY 4.0; a la espera de la elección del propietario. Sin publicar (solo la P40 con ficha).
