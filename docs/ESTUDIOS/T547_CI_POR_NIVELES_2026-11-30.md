# T-547 · CI por niveles y reparto al día — diseño para aprobar (2026-11-30)

Solo diseño (D-216): no cambia workflows ni código. Criterio de partida: informe T-509, apartado 4, fila T-547
(`docs/AUDITORIAS/INVESTIGACION_2026-11-28/INFORME.md:267` en `origin/investigacion/2026-11-28`) y hallazgos G-5 y D-8
(`HALLAZGOS.json:1143` y `:1398`). Toca D-49 (`docs/PLAN.md:86`), que D-217 deja fuera del «sí a todo» (`docs/PLAN.md:358`).

## 1. Qué pasa hoy (medido)

Fuente: API REST de Actions sobre `p90-automatico.yml` (jobs y pasos con `started_at`/`completed_at`); 60 runs de PR
(26-11 21:00 → 30-11 00:09, 44 PR, 40 fusionadas), 60 de push a `main` (28-11 20:28 → 30-11; 29 cancelados por
superados) y 14 nocturnas (17-11 → 29-11). Tiempos por módulo: marcas de tiempo de los logs de los 5 jobs `suite` de la
nocturna 46253408641 (cb5597b), `gh api repos/<r>/actions/jobs/<id>/logs`. «min-job» = suma de duraciones de jobs;
«facturable» = cada job redondeado al minuto.

| Run (sin cancelados) | n | min-job (mediana / p90) | facturable (mediana) | Espera hasta `pruebas` (mediana / p90) |
|---|---|---|---|---|
| PR solo `docs/` | 11 | 34,6 / 38,3 | 39 | 10,8 / 13,7 min |
| PR solo `.md` fuera de `docs/` (CLAUDE.md, `.claude/rules`, `legacy/docs`) | 7 | 35,5 / 41,4 | 40 | 10,7 / 13,6 min |
| PR con código | 37 | 35,5 / 39,8 | 40 | 10,5 / 14,1 min |
| Push de robot (solo guardián) | 22 | 4,4 / 5,0 | 7 | 1,4 min |
| Push con batería | 9 | 35,6 / 40,0 | 41 | 10,3 / 14,2 min |
| Nocturna | 13 | 34,1 / 40,5 | 40 | 9,8 min |

- Por PR fusionada (todos sus runs de PR + push del commit de fusión, 32 medibles): **media 66,5 min-job** (43,6 + 22,9),
  mediana 67,2, p90 84,6; 1,28 runs de PR por PR. Coincide con la línea base de 70 del informe.
- De las 44 PR: 10 solo `docs/` (23 %), 7 solo `.md` fuera de `docs/` (16 %), 27 con código. Hoy las 17 pagan la batería
  entera en la PR y otra vez en `main`: `RUTAS_ROBOT` solo exime `docs/registro/` y pushes de `[bot]`
  (`.github/workflows/p90-automatico.yml:119`, `:146`).
- Dentro de un job `suite`: checkout 13 s, «Construir entorno reproducible» 56 s (`:233`; 5 veces por run = 4,7 min-job),
  tests 288 s de mediana (máx. 763). Fijos: `cambios` 19 s, `guardian` 46 s, `pruebas_web` 30 s, `pruebas` 4 s.
- Reparto desequilibrado: max/min del paso de tests entre los 5 grupos = **2,8 de mediana** (p90 4,0; 70 runs); en la
  nocturna, 603 s el grupo 2 frente a 203 s el 4. Causa: `tests/tiempos_ci.json` es del 07-11 (run 42387178092): 243 de
  521 ficheros sin tiempo (pesan la mediana, 0,6 s; `herramientas/repartir_tests.py:78-81`) y 8 nombres inexistentes.
  `test_ensayo_03_t332` tarda 316 s y pesa 0,6. Con los tiempos de la nocturna y el mismo LPT: max/min **1,08** (máx.
  316 s, ideal 298 s); no hace falta partir módulos para bajar de 1,5.
- Los cuatro módulos de D-8 suman hoy 331 s (122 + 108 + 66 + 35), no 254: han crecido.
- `docs/` no es inerte: 82 módulos de test leen `docs/`, `CLAUDE.md` o `.claude/` (búsqueda literal en `tests/*.py`)
  más los barridos de todo el árbol (`test_t220_renombrado`, `test_r015_invariantes`); juntos, 146 s en secuencia.

## 2. Qué se propone: cuatro niveles

| Nivel | Cuándo | Qué corre | Espera / min-job estimados |
|---|---|---|---|
| 0 · Integridad | Todo evento | `cambios`, `guardian`, `pruebas` (como hoy) | 1,4 min / 4,4 |
| 1 · Documentación | PR cuyo diff entero casa con una lista cerrada: `^docs/`, `^CLAUDE\.md$`, `^\.claude/(rules\|skills)/.+\.md$`, `^legacy/docs/.+\.md$` | Nivel 0 + los módulos que leen esas rutas (elegidos en el run por búsqueda literal, más los barridos fijos), en 2 grupos | ≈ 2,5–3 / ≈ 6–7 (estimación) |
| 2 · Completa | Cualquier otra ruta (código, tests, workflows, `.claude/hooks/`, configuración), sin base, o error al clasificar | Batería de hoy con `tiempos_ci.json` al día | ≈ 7 / ≈ 35 (hoy 10,5 / 35,5) |
| 3 · Nocturna | 02:23 UTC (`:78`) | Completa + `contratos` + `docs` (documentación pública), como hoy | sin cambio |

Reglas:
- **Falla cerrado**, como la vía web de T-430 (`:150-156`): `grep` con rc > 1, lista de módulos vacía o diff vacío → nivel 2.
- **PR con código: siempre nivel 2** (`.claude/rules/workflows.md:49`, D-49). Nada cambia para el código.
- **Push a `main`** (opción **M**, necesita su sí a D-49): un push cuyo diff es entero de nivel 1 pasa solo el
  guardián, como un push de robot. «`main` en verde» (`.claude/rules/workflows.md:43-49`) no cambia de forma: guardián
  en la cabeza + último run completo de la batería en success; la nocturna cubre lo demás. Sin **M**, ese push sigue
  pasando la batería y el ahorro se queda en la PR.
- **Reparto** (D-8): `tiempos_ci.json` se regenera con las marcas de tiempo del log de la nocturna (herramienta que
  lee el log por REST) y un test falla si más del 5 % de los ficheros de test no tiene tiempo o si hay nombres
  inexistentes. Gana unos 3,5 min de espera en toda PR con código, sin cambiar el min-job.
- **Imagen una vez** (opción **I**, no recomendada ahora): construirla en un job y pasarla a los 5 grupos ahorra
  ≈ 3,7 min-job por run, pero añade ≈ 1 min de espera (construcción en serie) y un artefacto de cientos de MB por run
  (`tests/test_artefactos_ci_cuota.py`). Alternativa más barata: caché de capas de Docker.

## 3. Qué se gana (estimación sobre la media medida de 66,5 min-job por PR fusionada)

| Combinación | min-job por PR fusionada | Cambio | Espera PR de documentación |
|---|---|---|---|
| Hoy | 66,5 | — | 10,8 min |
| Nivel 1 solo en la PR | ≈ 54 | ≈ −19 % | ≈ 3 min |
| Nivel 1 + **M** | ≈ 48 | ≈ −27 % | ≈ 3 min |
| Nivel 1 + **M** + **I** | ≈ 43 | ≈ −35 % | ≈ 3 min |

El −30 % del informe solo se roza con **M**; sin ella no se alcanza. Las cifras de nivel 1 son estimaciones (146 s de
tests en 2 grupos + checkout + imagen); se miden en la PR de implementación.

## 4. Riesgo de dejar de detectar algo

- **Un test lee `docs/` sin el literal** (ruta construida a trozos o barrido del árbol): lo cubren los barridos fijos;
  queda la nocturna (≤ 24 h). Mitigación: la lista de módulos se calcula en cada run, nunca a mano.
- **Choque semántico en `main`** (con **M**): una PR de documentación y otra de código fusionadas seguidas, sin
  batería sobre la suma; lo caza la nocturna y `aviso_nocturna` abre el issue (`:760-762`). Hoy pasa igual con los
  pushes de robot.
- **Clasificador roto**: un error que deje pasar código por nivel 1 es el riesgo grave; por eso falla cerrado y lleva
  controles negativos.
- Sin cambio: el ruleset exige `veredicto`, no `pruebas`; el guardián corre en todo evento; la fusión automática sigue
  mirando `pruebas` sobre el HEAD exacto.

## 5. Criterio de aceptación (verificable con la API y los tests)

1. Una PR que solo toca `docs/` deja `pruebas` en success en **< 3 min** desde que se crea el run y con **< 8 min-job**
   (el informe pedía < 6: con imagen Docker no se llega; ver objeción).
2. Control negativo: una PR que toca `docs/` y un `.py`, otra que toca `.claude/hooks/` y otra sin base comparable
   ejecutan los 5 grupos de `suite`. Un test ejecuta el clasificador con `bash -eo pipefail` (rc 0, rc 1 y rc 2 de `grep`).
3. max/min del paso de tests entre grupos **< 1,5** en tres runs seguidos de `main` (hoy 2,8).
4. Menos del 5 % de los ficheros de test sin tiempo y 0 nombres inexistentes en `tests/tiempos_ci.json`.
5. Con **M**: min-job por PR fusionada (runs de PR + push del commit de fusión, misma consulta que el apartado 1) bajan
   **≥ 25 %** en una semana frente a 66,5. Sin **M**: ≥ 15 %.
6. Las comparaciones congeladas (`test_t366`, `test_ahorro_ci_pruebas`, `test_t379_2a_entorno_registro.Huellas`)
   siguen en verde con su `tests/_tNNN.py` de deshacer.

## 6. Qué decide el propietario

- Sí o no a niveles 0–3 y a la regeneración del reparto (cambio de CI, D-216).
- Sí o no a **M**: revisa D-49 («todo cambio de código sigue exigiendo la batería completa» se mantiene; lo nuevo es
  que un push solo de documentación a `main` se trate como uno de robot).
- **I**: recomiendo no hacerlo ahora.

Objeción (D-216): el criterio del informe «< 6 min de jobs» y «−30 %» no se sostienen con lo medido sin **M** y sin
quitar Docker del nivel 1; propongo < 8 min-job y −25 % (con **M**) como umbrales.
