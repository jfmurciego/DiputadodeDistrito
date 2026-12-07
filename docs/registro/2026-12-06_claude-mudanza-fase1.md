## 2026-12-06 — T-750 — Mudanza de la raíz, fase 1 (D-293)

Causa: la raíz tenía 40 carpetas y ficheros sueltos; D-293 pide 7 carpetas temáticas.

Cambio: `herramientas/mudanza.py` con el mapa `herramientas/mudanza_mapa.json` (`seco`, `aplicar`, `verificar`) mueve con `git mv`
y reescribe las referencias (workflows, herramientas, tests, CLAUDE.md, `.claude/`, docs). Mudado: dashboard, visor y workers a
`web/`; infraestructura, scripts, procedimiento.sh, ddd-local.sh, receta_cierre.py, Dockerfile y los 8 `requirements*.lock` a
`operacion/`; schemas y evals a `pruebas/`; documentacion_publica y propiedad_intelectual a `documentacion/`; datos_abiertos y
resultados a `datos/`; g10 y los cinco .md sueltos a `archivo/` (g10 se importa como `archivo.g10`); CODE_OF_CONDUCT y
CONTRIBUTING a `.github/`. Los workflows pasan `file: operacion/Dockerfile` / `-f operacion/Dockerfile`; dependabot pip apunta a
`/operacion`. `tests/test_mudanza.py` falla si queda una ruta vieja.

No se mueve (huellas M05/N08/motor2 y claves de R2; motivo por carpeta en `se_quedan` del mapa): modulos, ddd_core, ddd_motor2,
ddd_ensemble, paquetes, configuracion, datos (composicion, movilidad), territorios, inputs, herramientas, tests, legacy, docs,
orchestracion, fuentes y publicado (homónimos de claves R2). Por eso la raíz no llega aún a 7 carpetas: va a la fase 2 con el
ejecutor único. Sin reescribir (historial/huellas): `legacy/`, `docs/registro/`, `docs/ESTUDIOS/`, `docs/AUDITORIAS/`, `tests/fixtures/`.

Pruebas: ver la PR. Un solo commit de mudanza, revertible entero.
