## 2026-12-06 — T-750 — Mudanza de la raíz, fase 1 (D-293)

Causa: la raíz tenía 40 carpetas y ficheros sueltos; D-293 pide 7 carpetas temáticas.

Cambio: `herramientas/mudanza.py` con el mapa `herramientas/mudanza_mapa.json` (`seco`, `aplicar`, `reescribir`, `refijar`, `verificar`) mueve con
`git mv` y reescribe las referencias (workflows, herramientas, tests, CLAUDE.md, `.claude/`, docs). Mudado según el mapa de destino del Planificador:
dashboard, visor (salvo `visor/v2/`, ver abajo) y workers a `web/`; infraestructura, scripts, procedimiento.sh, ddd-local.sh, receta_cierre.py, Dockerfile y los 8 `requirements*.lock`
a `operacion/`; evals a `pruebas/`; schemas a `datos/esquemas` y datos_abiertos a `datos/abiertos` (nombres del Planificador; D-293 decía `pruebas/`
para schemas); resultados a `datos/resultados`; documentacion_publica, propiedad_intelectual y AVISOS_LICENCIA.md a `documentacion/` (el README ya enlaza
`documentacion/AVISOS_LICENCIA.md`); g10 y N1-CANDIDATO, SUBSANACION_N1, PR_BODY y LEEME_KIT a `archivo/` (g10 se importa como `archivo.g10`);
CODE_OF_CONDUCT y CONTRIBUTING a `.github/`. Los workflows pasan `file: operacion/Dockerfile`/`-f operacion/Dockerfile`, el Dockerfile usa
`/app/operacion/…` y dependabot (pip) apunta a `/operacion`. `tests/test_mudanza.py` falla si queda una ruta vieja.

Huellas: ningún fichero que entre en las huellas M04, M05, motor2 o N08 cambia de contenido ni de ruta (el paquete `paquetes/deslinde/` queda exactamente como en `main`; los mensajes de error del motor citan aún `requirements-exacto.lock` hasta la fase 2). `herramientas/mudanza_base.json` fija el sha256 de cada uno desde el commit base (245 ficheros: `modulos`, `ddd_core`, `ddd_motor2`, `ddd_ensemble`, `paquetes/deslinde`, las entradas de configuración de las huellas, las herramientas de huella y el verificador N08, `docs/ESTUDIOS/N08_*`) y `tests/test_mudanza.py` falla si alguno cambia (control negativo incluido); `datos/composicion` y `datos/movilidad` no se reescriben. `@entorno` de la reanudación es el sha256 del CONTENIDO de `operacion/requirements.lock` (idéntico), no su ruta.

No se mueve (huellas M05/N08/motor2 y claves de R2; motivo por carpeta en `se_quedan` del mapa): modulos, ddd_core, ddd_motor2, ddd_ensemble (ni un byte; `gallery._VENDOR` sigue apuntando a `visor/v2`, que por eso no se mueve), paquetes, configuracion, datos/composicion y datos/movilidad,
`visor/v2/` (vendor, galería y datos que usan `ddd_ensemble/gallery.py` y P40; decisión del Planificador: se agrupa en `web/` en la fase 2), territorios, inputs, herramientas, tests, legacy, docs, orchestracion, fuentes y publicado (homónimos de claves R2). La raíz no llega aún a 7 carpetas:
va a la fase 2 con el ejecutor único.

Sin reescribir (historial/huellas): `legacy/` (salvo `legacy/workflows`), `docs/registro/`, `docs/ESTUDIOS/` (salvo `codigo_sin_cita_motivos.csv`),
`docs/AUDITORIAS/`, `tests/fixtures/` (los fixtures de workflows se refijan y su sha256 se actualiza), `web/visor/v3/` (README con sha fijado),
`configuracion/retirados_del_arbol.tsv` (rutas históricas recuperables con `git show <commit>:<ruta>`). Las URLs del sitio publicado (`rel="dashboard/"`,
`href`, `fetch("/visor/…")`) no se tocan; la vista previa local (`ver_visor_v2_local.py`) conserva `http://localhost:8000/visor/v2/` con un alias a `web/visor/`.
`orchestracion/catalogo_procedencia.json` cambia sus `ruta` internas (las rutas reales de los ficheros movidos); el visor v3 lee `ruta` solo de
`datos/INDEX.json`, que no cambia.

Excepción de gobernanza R015, ACOTADA a esta mudanza (decisión del Planificador, 09:57Z): solo los ficheros con cambio mecánico de ruta no suben VERSIÓN ni
llevan copia en `legacy/`. La lista exacta (435 ficheros) está en `herramientas/mudanza_ficheros_reescritos.txt` y `herramientas/mudanza_base.json` guarda, por
fichero, su ruta y contenido base y el sha256 resultante (commit base `origin/main` del momento). `mudanza.py base` la genera: solo entra un fichero cuyo contenido es
EXACTAMENTE lo que `mudanza.py` reproduce desde su versión base (reescritura de rutas, `parents[]` y, en fixtures de workflows, `refijar`). `tests/test_mudanza.py` la
hace cumplir: con `.git` y el commit base recalcula cada fichero y lo compara; sin ellos (imagen de CI) solo se comprueba el sha256 registrado en esta PR (un cambio posterior falla, pero no se recalcula la reescritura; los 37
`no_mecanicos` no se comprueban por máquina), y un control negativo prueba que un eximido con cambio no mecánico, uno cambiado después o uno no registrado hacen fallar. Las SALIDAS REGENERADAS por jobs y robots (`generados` del mapa: `orchestracion/*.json` —incluido `catalogo_procedencia.json`, que cambia con el estado de las 52—, `datos/**`, `publicado/**`, `tests/catalogo_vivo_modulos.json`, `tests/tiempos_ci.json`) no se fijan por sha256 ni entran en la lista: su reescritura de rutas se regenera con su propia herramienta. Todo lo demás sigue la regla normal
y sube VERSIÓN con copia en `legacy/` y ANTERIOR: `operacion/Dockerfile` 1.3.1, `operacion/procedimiento.sh` 2.9.5, `operacion/ddd-local.sh` 1.0.2,
`.github/dependabot.yml` 1.1.1, `visor/v2/README.md` 1.0.1, `docs/ORQUESTACION/CRITICAL_PATH_EJECUTABLES.md` 1.0.1 y los 13 tests con cabecera versionada tocados
a mano o con sha256 refijados (datos_abiertos, preparar_portada_v2, t113, t297, t369, t370, t372, t375, t376, t377, t510, t541a, t556). Sin cabecera versionada
(no llevan VERSIÓN): los otros tests tocados, `tests/catalogo_vivo_modulos.json`, `tests/tiempos_ci.json`, el fixture de `catalogo_procedencia` y los datos reescritos.

Pruebas: la suite completa sin fallos nuevos frente a `origin/main`. Se fusiona en un solo squash, revertible entero.
