## 2026-12-18 — T-461b — Huella fijada del nomenclátor de partidos judiciales

- **Causa.** La medición (run 50389532564) dio estado 200, `application/pdf`, 1.475.802 B, sha256 5365a717…4640 en la ruta nueva.
- **Cambio.** `espejos_fuentes_oficiales.json` 1.5.2: entrada `nomenclator-partidos-judiciales-fijo` en modo URL directa con esa huella (la de descubrir se conserva). Copia 1.5.1 en `archivo/legacy/`.
- **Pruebas.** Tests del espejo y de gobernanza. La descarga real no se hizo desde la nube.
- **Riesgos.** Si el Ministerio cambia el PDF, el espejo falla cerrado por huella (diseño).
