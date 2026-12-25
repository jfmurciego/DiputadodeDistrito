## 2026-12-18 — T-461b — Nueva ruta del PDF del nomenclátor de partidos judiciales

- **Causa.** La medición del run 50379499146 recibió un 302 a `/error` (sha256 de la página de error); el Ministerio de Justicia movió el PDF.
- **Cambio.** `espejos_fuentes_oficiales.json` 1.5.1: la ruta nueva (`/documents/d/asset-library-280377/nomenclator-partidos-judiciales`, enlazada desde la zona de descargas, pie 30-12-2025) va delante de la antigua. Copia 1.5.0 en `archivo/legacy/`.
- **Pruebas.** Tests del espejo y de gobernanza. No se ha descargado el PDF desde la nube (host no permitido): lo comprobará la medición.
- **Riesgos.** Ninguno; solo lectura. Falta tratar un redirect a `/error` como fallo explícito en `espejo_fuente_oficial.py`.
