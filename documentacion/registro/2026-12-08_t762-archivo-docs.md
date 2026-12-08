## 2026-12-08 — T-762 — Fase 3 de D-293 (3/4): `docs/` residual → `archivo/docs/`

**Causa.** En `docs/ESTUDIOS/` quedaban diez entradas que T-750b2 dejó en la raíz: los guiones del propietario (T599, T683,
T691, T711, con sha256 fijados entre ellos y en `espejo_unico.py`), T399 (su CSV lo cita el contrato 2011-11, fijado) y
cinco evidencias N08 (`N08_M05_TOPOLOGIA`, `N08_PILOTO_PROVINCIAL`, `N08_POLITICA_INSTITUCIONAL`, `N08_PREFLIGHT_CAMPANA`,
`N08_PUERTAS_INDEPENDIENTES`). La raíz final de D-293 no tiene `docs/`.

**Qué cambia (rama `claude/t762-archivo-docs`, `no-automerge`).**
- Los 44 ficheros → `archivo/docs/ESTUDIOS/` con `git mv`, todos R100: los guiones del propietario no cambian un byte (el
  sha256 es del contenido; solo descargan `motor/herramientas/espejo_unico.py` por ruta, que no se mueve ni cambia) y el
  propietario no tiene que hacer nada. Las evidencias N08 conservan su contenido (huellas por nombre lógico: `huellas` = 0).
- Mapa de la mudanza: una entrada por carpeta (no `docs` genérico, que reescribiría los nombres lógicos `docs/ESTUDIOS/N08_*`
  del motor). Exentos: los guiones movidos, `espejo_unico.py`, `espejo_ine_ogc.py` y `subir_fuentes_r2.py` (sha256 fijados
  por los guiones; citan esas carpetas solo en comentarios), los contratos de `motor/territorios` y `motor/configuracion`
  (citan las evidencias como historia).
- `contrato_historico_epoca.py` 1.6.2: lee el CSV de T399 en `archivo/docs/` (`VOTOS_FUERA_FICHERO`) y sigue escribiendo la
  `fuente` de siempre (`VOTOS_FUERA_CSV`): el contrato 2011-11 regenerado no cambia (`test_t762_archivo_docs` lo compara campo
  a campo con el fijado; `test_t399_sin_poblacion` 1.3.2 mide el sha256 de la fuente donde vive el fichero).
- Reescritura mecánica: P40 (candidatos del piloto N08), P90 (`sparse-checkout` de los jobs del espejo y el filtro
  `espejo_so`, que pasa a `^(archivo/docs/ESTUDIOS/(.+/)?espejo_mac\.sh|…)`), `legacy/workflows` (≡ main + reescritura), el
  deshacer de T-724c y sus tests, 5 copias de workflows en fixtures, tests del espejo y del piloto N08. `.claude/rules/
  fuentes-oficiales.md`: `paths:` a `archivo/docs/ESTUDIOS/T683_*/**` y `T691_*/**` (solo ruta).
- Tamaño: la copia de `contrato_historico_epoca` 1.6.1 (92 KB) se compensan (junto con la de `test_t399` 1.3.1) retirando 6 copias de `legacy/herramientas` y
  `legacy/tests` que ningún fichero fuera de `legacy/` cita (filas T-762 3/4 en `INDICE_RETIRADOS`).

**Comprobado.** `mudanza.py verificar`, `huellas` y `blobs` = 0; árbol por debajo de main; tests del espejo, del piloto N08,
de equivalencia de P40/P90 y del contrato en verde.

**Modo de la 00:** ninguno (ninguna huella cambia).
