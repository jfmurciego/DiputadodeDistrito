# Guía de ajustes del repositorio en GitHub

**Versión:** 1.3.0  
**Fecha:** 2026-12-05  
**Estado:** candidato  
**Anterior:** archivo/legacy/docs/GUIA_AJUSTES_GITHUB_v1.2.0_20261205.md  
**Cambios 1.3.0:** T-554 implementado (D-287, con el alcance de D-290: solo la poda de R2 y el Zenodo real): el entorno `irreversible` es una puerta sin secretos (un job vacío que pide tu aprobación); los tokens de borrado y de Zenodo se quedan donde están. El paso 8 se reescribe y el apartado «Compatibilidad» (entorno `irreversible`) ya no dice que ningún workflow lo nombra.  
**Cambios 1.2.0:** el apartado 7 se contrasta con el modelo autónomo (D-286): qué paso es seguro y cuál puede parar fusiones; «Allow auto-merge» no se desactiva todavía y el bypass de la app queda en «Always».  
**Cambios 1.1.0:** D-287 (propietario 05-12, chat del Coordinador): excepción a D-127, revisor humano solo en lo irreversible (borrado de R2 y Zenodo real) en un entorno propio `irreversible`; `produccion` sigue sin revisor. Apartado 7 con la lista corta de pasos.

Tarea T-677 (T-551). Solo documentación: los ajustes los aplica el propietario en GitHub y en Cloudflare. No cambia
workflows, catálogo ni contratos. Describe el estado objetivo, no el actual. Cada punto lleva su comprobación.

## 1. Ramas: regla de `main` (Settings → Rules → Rulesets)
1. Una sola regla activa sobre la rama por defecto, con: bloquear borrado, bloquear push forzado y checks obligatorios
   (`veredicto` y, cuando el propietario lo decida, `pruebas`).
2. Añadir «Require a pull request before merging» con «Require review from Code Owners». Así `.github/CODEOWNERS`
   se aplica de verdad.
3. Excepciones (bypass): solo la app de registro, que necesita empujar a `main` (catálogo, registro, métricas). El rol
   administrador, en modo «For pull requests only» y no «Always».
4. Borrar o activar las reglas que estén desactivadas o sin ramas objetivo: una regla inactiva confunde al leer los ajustes.
- Comprobación: `gh api repos/<r>/rulesets` lista una sola regla activa sobre `~DEFAULT_BRANCH`.
  `gh api repos/<r>/rulesets/<id>` muestra `pull_request` con `require_code_owner_review: true` y el bypass anterior.

## 2. Fusiones (Settings → General → Pull Requests)
1. Permitir solo «squash merge», que es el que usa la fusión automática. Desactivar «merge commit» y «rebase merge».
2. «Allow auto-merge» de GitHub desactivado: la fusión automática del proyecto es el job `fusionar` de PAUT, no la nativa.
3. «Automatically delete head branches» a elección del propietario; no afecta a la seguridad.
- Comprobación: `gh api repos/<r> --jq '{allow_auto_merge,allow_merge_commit,allow_rebase_merge,allow_squash_merge}'`
  devuelve `false, false, false, true`.

## 3. Actions (Settings → Actions → General)
1. «Workflow permissions»: «Read repository contents and packages permissions» (el token por defecto, de solo lectura).
   Cada workflow declara lo que necesita.
2. «Allow GitHub Actions to create and approve pull requests»: desactivado.
3. «Fork pull request workflows»: exigir aprobación para colaboradores externos.

## 4. Entornos (Settings → Environments)
Para `registro`, `publicacion`, `produccion` y `github-pages`:
1. «Deployment branches and tags»: solo `main`.
2. `produccion`: sin «Required reviewers» (D-127: aprobar a mano cientos de jobs de campaña es inviable). El revisor humano va solo en el entorno `irreversible` (apartado 7).
3. Los secretos que solo usan jobs de esos entornos, guardados en el entorno y no en el repositorio.

## 5. Secretos y llaves (Settings → Secrets and variables; Cloudflare R2)
1. Objetivo: ningún secreto con capacidad de escribir o borrar como secreto de repositorio. Un secreto de repositorio
   lo recibe cualquier workflow de cualquier rama; uno de entorno, solo los jobs de ese entorno en las ramas permitidas.
2. Claves de R2, una por uso y con el mínimo permiso en Cloudflare (R2 → Manage API tokens), limitadas a su bucket:
   - lectura (comprobaciones y pruebas);
   - escritura sin borrado (la cadena);
   - borrado (solo la poda, tras la puerta del entorno `irreversible`).
3. El paso de las claves de la cadena a entornos exige cambiar los workflows de la cadena. Es un cambio aparte, con su
   tarea y fuera de una campaña en vuelo.
4. Rotar una clave cuando cambie quién tiene escritura en el repositorio o tras un incidente.
- Comprobación: `git grep -o -E "(secrets|vars)\.[A-Z0-9_]+" -- .github/workflows` dice qué lee cada job. Los secretos
  y variables no se pueden listar desde la sesión cloud (403 del proxy): se revisan en la web.

## 6. Acceso
1. Revisar quién tiene escritura o administración (Settings → Collaborators) y qué apps tienen acceso al repositorio
   (Settings → GitHub Apps). Toda sesión con escritura puede abrir PR y lanzar workflows.
2. Autenticación en dos pasos obligatoria para las personas con escritura.

## 7. Lista corta de pasos para el propietario (T-550, T-552, T-554; aprobada el 05-12, D-287)
Todo se hace en la web de GitHub y Cloudflare. «Ahora» no necesita código; «tras T-554» necesita que antes se fusione esa PR.

**Ahora**
1. Settings → Rules → Rulesets: una regla activa sobre la rama por defecto con bloquear borrado, bloquear push forzado,
   «Require a pull request before merging» y «Require review from Code Owners». Bypass: la app de registro en «Always» (empuja a `main` y fusiona para PAUT) y el rol de administrador en «Always» hasta probar el apartado «Compatibilidad» con una PR solo de documentación; entonces, «For pull requests only» (apartado 1).
2. Settings → General → Pull Requests: solo «Allow squash merging». **No desactives «Allow auto-merge» todavía**: la fusión nativa de las sesiones en la nube (`pulls/<n>/ccr/auto_merge`) la necesita; la fusión automática del proyecto (PAUT) no (apartado 2).
3. Settings → Actions → General: permisos de workflow en solo lectura, sin «create and approve pull requests», aprobación
   para colaboradores externos (apartado 3).
4. Settings → Environments: en `registro`, `publicacion`, `produccion` y `github-pages`, «Deployment branches» = solo `main`.
   No pongas revisor en `produccion` (D-127).
5. Settings → Environments → New environment: `irreversible`, «Deployment branches» = solo `main` y «Required reviewers» = tú.
   Sin secretos todavía.
6. Cloudflare → R2 → Manage API tokens: tres tokens, uno por uso y limitados a su bucket: lectura, escritura sin borrado y
   borrado. Todavía no se sustituyen los actuales (hacerlo exige cambiar workflows, fuera de una campaña en vuelo).
7. Settings → Collaborators y GitHub Apps: revisar quién escribe y qué apps entran; autenticación en dos pasos obligatoria.

**Tras T-554 (código)**
8. Borrar de R2 y depositar en Zenodo de verdad esperan una aprobación tuya en el entorno `irreversible` (D-290), que debe
   existir con «Required reviewers» antes de fusionar T-554 (si no existe, GitHub lo crea sin revisor y la puerta no frena
   nada). Salen en la web con el job «Confirmar…» en espera: P70 «P73 Podar» sin simular (`confirmar_poda`) y P50 con destino
   `Zenodo` (`confirmar`: Release, Sigstore y depósito). Simular y el destino `prueba` no esperan nada. La P40 suelta NO pasa
   por esta puerta: va con la ficha D-52, como la de campaña (D-290; D-127). **No guardes secretos en `irreversible`**:
   el job es una puerta vacía; los tokens se quedan en `registro`, `publicacion` y `produccion`.
9. Los jobs con llaves de R2 están listados en `motor/configuracion/llaves_r2_jobs.tsv` (69 hoy; solo puede encoger): un job
   nuevo con llaves falla el test `test_t552_llaves_r2` hasta que lo apruebes.

**Tras el enganche de T-550 en `p90-automatico.yml`**
10. Una PR que toque rutas protegidas (workflows, ganchos y ajustes de agentes, CODEOWNERS, la herramienta de fusión) pasa
    siempre por el revisor independiente, con o sin la etiqueta `revisar-ia`, y la fusionas tú.

**Cómo comprobar** (desde una sesión cloud, solo lectura): `gh api repos/<r>/rulesets`, `gh api repos/<r> --jq '{allow_squash_merge,allow_merge_commit,allow_rebase_merge,allow_auto_merge}'` y `gh api repos/<r>/environments --jq '.environments[].name'` (debe listar `irreversible`).

## 8. Compatibilidad del apartado 7 con el modelo autónomo (05-12, D-286)
Contrastado con `main` y la regla activa `proteger-main` (hoy: borrado, push no rápido y check `veredicto`; bypass del rol de administrador y de la app de registro en «Always»; ninguna regla exige PR ni code owners). «Seguro» = no para ninguna fusión; «rompe X» = qué deja de funcionar.
1. **Regla de `main` con PR y Code Owners** — seguro para PAUT: `fusionar` fusiona con el token de la app de registro (p90, job `fusionar`), que es bypass «Always». Seguro para las fusiones del Coordinador solo mientras su cuenta (administrador) siga en el bypass: sin él, nadie con aprobación humana las desbloquea (el autor es el propietario y no puede aprobar su propia PR). Rompe los empujes directos a `main` que no usen el token de la app (los de registro, cierre de P00, P40, P50 y P70 lo usan: 8 de los 11 workflows leen `DDD_REGISTRO_APP_ID`); un empuje con `github.token` falla. Comprobar con una PR solo de documentación fusionada por el Coordinador.
2. **Solo squash** — seguro: PAUT y las sesiones fusionan con `merge_method=squash`. **«Allow auto-merge» desactivado** — rompe la fusión nativa `pulls/<n>/ccr/auto_merge` de las sesiones; PAUT no la usa. Por eso no se desactiva todavía.
3. **Token por defecto de solo lectura** — seguro: los 11 workflows declaran `permissions:` a nivel de workflow y los jobs que escriben lo repiten. **«Create and approve pull requests» desactivado** — seguro: ningún workflow crea ni aprueba PR. **Aprobación a colaboradores externos de forks** — seguro: las PR salen del propio repositorio.
4. **Entornos solo `main`** — seguro si se lanza desde `main` (norma del proyecto) y `registro` ya lo exige. Rompe lanzar a mano un workflow con jobs de entorno (`registro`, `publicacion`, `produccion`) desde una rama.
5. **Entorno `irreversible`** — con T-554 (PR #1391) dos workflows lo nombran (P50 `confirmar`, P70 `confirmar_poda`; la P40 no, D-290), así que debe existir con «Required reviewers» y solo `main` antes de fusionarla: un job que nombra un entorno inexistente lo crea GitHub sin revisor y no frena nada. Sin secretos en él.
6. **Tokens de R2 por uso** — seguro mientras no se sustituyan los actuales (esa sustitución sí exige cambiar workflows).
7. **Colaboradores y dos pasos** — seguro; revisa antes que ninguna app o robot dependa de una cuenta personal.
8. **Revisión independiente en rutas protegidas (T-550)** — pendiente de enganche en p90; hasta entonces no cambia nada.
