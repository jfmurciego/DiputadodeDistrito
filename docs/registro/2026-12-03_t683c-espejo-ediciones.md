## 2026-12-03 — T-683c — Espejo del INE para todas las ediciones de seccionado

**Causa.** El espejo del INE (T-683) solo cubría la edición 2025. En `orchestracion/catalogo_procedencia.json` 17 de los 71 territorios usan seccionado 2023 (14: aut03, aut04, aut05, aut06, entre otros) o 2024 (3: Cataluña, Galicia y País Vasco); las 54 restantes usan 2025. Desde la nube y los runners el INE corta la conexión, así que esas ediciones no se podían adquirir.

**Cambio.**
- `herramientas/espejo_ine_ogc.py` 1.3.0: el índice (schema 1.3) declara `ediciones_adicionales` (un release `fuente-ine-ogc-secciones-<edición>`, 52 provincias, sin padrón; 2023 y 2024 declaradas con huellas `null` = pendientes). Nuevos `añadir-edicion`, `cobertura` (tabla territorio → edición → provincias → presente, sin huecos; `--exigir-subido` falla mientras haya piezas sin huella) y `--edicion` en `indexar`/`traer` (por defecto, la del MANIFIESTO). Tabla generada en `docs/ESTUDIOS/T683_ESPEJO_INE/TABLA_TERRITORIO_EDICION.md`.
- `herramientas/adquirir_fuentes_oficiales.py` 1.5.2: lee el release de la edición de cada pieza (`release_tag` por pieza); sin cambio para 2025.
- Guiones: `espejo_windows.ps1` 1.1.0 (`-Edicion`) y `espejo_mac.sh` 1.1.0 (`EDICION=…`): release, colección y assets por edición; el padrón solo con 2025. El Mac pasa a aceptar que dos descargas difieran solo en el valor del `timeStamp` de primer nivel (comprobado con `cmp`, como Windows) y compara con un MANIFIESTO escrito por Windows (dos espacios de `ConvertTo-Json`).
- Tests: tabla sin huecos con literales independientes, ediciones de los guiones = ediciones de la tabla, `añadir-edicion`, `indexar`/`traer` por edición, el Mac con `EDICION`, `timeStamp` y manifiesto de Windows, `for x in $VAR` (zsh), variables de PowerShell que solo difieren en mayúsculas.

**Efectos.** Ninguna 00 ni huella cambia: sin las ediciones subidas, la adquisición sigue yendo al INE como hasta ahora (`sha256: null` = pendiente). No se ha lanzado ni publicado nada; la subida la hace el propietario con los guiones fijados a un commit (tras la revisión independiente que lanza el Coordinador) y después se rellena el índice con `indexar`.
