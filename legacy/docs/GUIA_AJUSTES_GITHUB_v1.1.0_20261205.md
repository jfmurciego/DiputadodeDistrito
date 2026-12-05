# Guía de ajustes del repositorio en GitHub

**Versión:** 1.1.0  
**Fecha:** 2026-12-05  
**Estado:** candidato  
**Anterior:** legacy/docs/GUIA_AJUSTES_GITHUB_v1.0.0_20261203.md  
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
   - borrado (solo la poda y, cuando exista, el entorno `irreversible`).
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
   «Require a pull request before merging» y «Require review from Code Owners»; bypass solo para la app de registro (apartado 1).
2. Settings → General → Pull Requests: solo «Allow squash merging»; «Allow auto-merge» desactivado (apartado 2).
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
8. El borrado de R2 (poda de P70) y el paso «Depositar en Zenodo (real)» de P50 pasan al entorno `irreversible`: cada vez
   aparece una aprobación pendiente que solo tú das en la web. Guarda ahí el token de borrado y `ZENODO_TOKEN`.
9. Los jobs con llaves de R2 están listados en `configuracion/llaves_r2_jobs.tsv` (69 hoy; solo puede encoger): un job
   nuevo con llaves falla el test `test_t552_llaves_r2` hasta que lo apruebes.

**Tras el enganche de T-550 en `p90-automatico.yml`**
10. Una PR que toque rutas protegidas (workflows, ganchos y ajustes de agentes, CODEOWNERS, la herramienta de fusión) pasa
    siempre por el revisor independiente, con o sin la etiqueta `revisar-ia`, y la fusionas tú.

**Cómo comprobar** (desde una sesión cloud, solo lectura): `gh api repos/<r>/rulesets`, `gh api repos/<r> --jq '{allow_squash_merge,allow_merge_commit,allow_rebase_merge,allow_auto_merge}'` y `gh api repos/<r>/environments --jq '.environments[].name'` (debe listar `irreversible`).
