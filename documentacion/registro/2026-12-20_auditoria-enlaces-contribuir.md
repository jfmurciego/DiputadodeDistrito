## 2026-12-20 — Auditoría — Los enlaces de CONTRIBUTING.md apuntan a ficheros que existen y una prueba vigila los documentos de comunidad (M-A9GOB-14, parte de enlaces)

**Causa.** M-A9GOB-14 de la auditoría del 17-12: `.github/CONTRIBUTING.md` enlazaba `LICENSE` y `.github/CODE_OF_CONDUCT.md` como si el documento estuviera en la raíz, pero los enlaces relativos se cuentan desde su carpeta (`.github/`): las dos rutas no existían y quien quería leer la licencia o el código de conducta desde la guía de contribución llegaba a un 404.

**Cambio.** `.github/CONTRIBUTING.md` (no es un fichero versionado: sin cabecera ni copia en legacy): `[Código de conducta](CODE_OF_CONDUCT.md)` y `[AGPL-3.0-only](../LICENSE)`. Prueba nueva `pruebas/tests/test_enlaces_comunidad.py` (7 pruebas): cada enlace Markdown relativo de `README.md`, `SECURITY.md`, `.github/CONTRIBUTING.md` y `.github/CODE_OF_CONDUCT.md` apunta a un fichero que existe, contando desde la carpeta del propio documento; el comprobador se prueba aparte con textos sintéticos (ruta desde la carpeta del documento, esquemas y anclas que no cuentan, imágenes con título) y, sin el arreglo, la prueba del repositorio falla con las dos rutas rotas.

**Qué queda de M-A9GOB-14, y por qué.** Siguen sin hacerse el CLA o DCO verificado por máquina y el `REUSE.toml`: la tarea los marca como decisión del propietario (CLA o DCO; qué licencia llevan los documentos, ya que CC BY-NC no es libre; titularidad del código generado con ayuda de IA). La tabla de licencias de las dependencias tampoco: no se escribe de memoria y hace falta decidir de dónde se deriva (lock, metadatos instalados o ficheros de licencia).

**Riesgos.** Ninguno de ejecución: solo texto y una prueba. `.github/` es ruta protegida: la PR de CI y gobernanza (sin auto-merge) lleva este cambio junto con el resto de lo protegido para que el Operador fusione una sola vez.

**Huellas.** Ninguna.
