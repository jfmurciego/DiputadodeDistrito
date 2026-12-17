## 2026-12-12 — T-522 — La copia nacional verificada se busca también bajo motor/

- **Causa:** tras D-295 los datos viven en `motor/`, pero `_read_snapshot` resolvía `snapshot.path` (`inputs/_nacional/…`) solo bajo la raíz del repositorio. La línea base de P80 (run 48954077607) y `bateria_motor entradas --desde-fuente` fallaban con «No existe la copia oficial declarada» aunque `nacionales` había dejado los ficheros en `motor/inputs/_nacional/`. Reproducido en local con nac06.
- **Cambio:** `motor/herramientas/adquirir_fuentes_oficiales.py` 1.6.1 → 1.6.2 (copia en `archivo/legacy/herramientas/`): si la copia no está bajo la raíz del repositorio, se busca bajo `raiz_motor`. Nombre, sha256 y evidencia, idénticos; sin tocar motor ni huellas.
- **Pruebas:** nac06 M01-M03 en local con las copias de `motor/inputs/partes`: antes FALLO_ADQUISICION, ahora OK (adquisición 14,7 s, M01 1,1 s, M02 1,5 s, M03 0,6 s).
