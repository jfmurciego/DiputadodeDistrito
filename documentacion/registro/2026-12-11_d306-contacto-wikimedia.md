## 2026-12-11 — D-306 — Contacto de Wikimedia en el User-Agent de imágenes de distritos

- Causa: la política de User-Agent de Wikimedia exige un contacto; `CONTACTO` estaba vacío a la espera de decisión del propietario.
- Cambio: `imagenes_distritos.py` 1.2.2 (copia 1.2.1 en `archivo/legacy/herramientas/`): `CONTACTO` = `https://github.com/jfmurciego/DiputadodeDistrito` (URL del repositorio, sin datos personales). `test_t462_imagenes_distritos` 1.5.2 (copia 1.5.1): comprueba el contacto y que el User-Agent no lleve `@`.
- Pruebas: `test_t462_imagenes_distritos` (45) verde; `catalogo_vivo_modulos.json` retrazado (sha256 del test) y `test_t696_estado_final_catalogo` verde.
- Efectos: solo cambia el User-Agent; no toca huellas de configuración ni resultados; sin 00; no publica.
