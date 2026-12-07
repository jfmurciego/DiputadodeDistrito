## 2026-12-06 — T-750 — Mudanza de la raíz, fase 1 (D-293)

Causa: la raíz tenía 40 carpetas y ficheros sueltos; D-293 pide 7 carpetas temáticas.

Cambio: `herramientas/mudanza.py` con el mapa `herramientas/mudanza_mapa.json` (`seco`, `aplicar`, `reescribir`, `refijar`, `verificar`) mueve con
`git mv` y reescribe las referencias (workflows, herramientas, tests, CLAUDE.md, `.claude/`, docs). Mudado según el mapa de destino del Planificador:
dashboard, visor y workers a `web/`; infraestructura, scripts, procedimiento.sh, ddd-local.sh, receta_cierre.py, Dockerfile y los 8 `requirements*.lock`
a `operacion/`; evals a `pruebas/`; schemas a `datos/esquemas` y datos_abiertos a `datos/abiertos` (nombres del Planificador; D-293 decía `pruebas/`
para schemas); resultados a `datos/resultados`; documentacion_publica, propiedad_intelectual y AVISOS_LICENCIA.md a `documentacion/` (el README ya enlaza
`documentacion/AVISOS_LICENCIA.md`); g10 y N1-CANDIDATO, SUBSANACION_N1, PR_BODY y LEEME_KIT a `archivo/` (g10 se importa como `archivo.g10`);
CODE_OF_CONDUCT y CONTRIBUTING a `.github/`. Los workflows pasan `file: operacion/Dockerfile`/`-f operacion/Dockerfile`, el Dockerfile usa
`/app/operacion/…` y dependabot (pip) apunta a `/operacion`. `tests/test_mudanza.py` falla si queda una ruta vieja.

No se mueve (huellas M05/N08/motor2 y claves de R2; motivo por carpeta en `se_quedan` del mapa): modulos, ddd_core, ddd_motor2, ddd_ensemble (ni un byte;
`gallery._VENDOR` sigue apuntando a `visor/v2` y los tests lo redirigen a `web/visor/v2`), paquetes, configuracion, datos/composicion y datos/movilidad,
territorios, inputs, herramientas, tests, legacy, docs, orchestracion, fuentes y publicado (homónimos de claves R2). La raíz no llega aún a 7 carpetas:
va a la fase 2 con el ejecutor único.

Sin reescribir (historial/huellas): `legacy/` (salvo `legacy/workflows`), `docs/registro/`, `docs/ESTUDIOS/` (salvo `codigo_sin_cita_motivos.csv`),
`docs/AUDITORIAS/`, `tests/fixtures/` (los fixtures de workflows se refijan y su sha256 se actualiza), `web/visor/v3/` (README con sha fijado),
`configuracion/retirados_del_arbol.tsv` (rutas históricas recuperables con `git show <commit>:<ruta>`). Las URLs del sitio publicado (`rel="dashboard/"`,
`href`, `fetch("/visor/…")`) no se tocan; la vista previa local (`ver_visor_v2_local.py`) conserva `http://localhost:8000/visor/v2/` con un alias a `web/visor/`.
`orchestracion/catalogo_procedencia.json` cambia sus `ruta` internas (las rutas reales de los ficheros movidos); el visor v3 lee `ruta` solo de
`datos/INDEX.json`, que no cambia.

Excepción global de gobernanza (R015): la mudanza cambia el contenido (solo rutas) de unos 400 ficheros versionados (procedimiento.sh, operacion/Dockerfile,
workflows, herramientas…) sin subir su VERSIÓN ni crear copia en `legacy/`; un cambio mecánico de rutas, reversible con el revert del squash.

Pruebas: la suite completa sin fallos nuevos frente a `origin/main`. Se fusiona en un solo squash, revertible entero.
