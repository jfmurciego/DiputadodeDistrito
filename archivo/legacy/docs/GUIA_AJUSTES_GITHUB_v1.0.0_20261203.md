# Guía de ajustes del repositorio en GitHub

**Versión:** 1.0.0  
**Fecha:** 2026-12-03  
**Estado:** candidato  
**Anterior:** ninguna (fichero nuevo)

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
2. `produccion`: «Required reviewers» = el propietario, y «Prevent self-review» activado si hay más personas con escritura.
3. Los secretos que solo usan jobs de esos entornos, guardados en el entorno y no en el repositorio.

## 5. Secretos y llaves (Settings → Secrets and variables; Cloudflare R2)
1. Objetivo: ningún secreto con capacidad de escribir o borrar como secreto de repositorio. Un secreto de repositorio
   lo recibe cualquier workflow de cualquier rama; uno de entorno, solo los jobs de ese entorno en las ramas permitidas.
2. Claves de R2, una por uso y con el mínimo permiso en Cloudflare (R2 → Manage API tokens), limitadas a su bucket:
   - lectura (comprobaciones y pruebas);
   - escritura sin borrado (la cadena);
   - borrado (solo la poda, en el entorno `produccion`).
3. El paso de las claves de la cadena a entornos exige cambiar los workflows de la cadena. Es un cambio aparte, con su
   tarea y fuera de una campaña en vuelo.
4. Rotar una clave cuando cambie quién tiene escritura en el repositorio o tras un incidente.
- Comprobación: `git grep -o -E "(secrets|vars)\.[A-Z0-9_]+" -- .github/workflows` dice qué lee cada job. Los secretos
  y variables no se pueden listar desde la sesión cloud (403 del proxy): se revisan en la web.

## 6. Acceso
1. Revisar quién tiene escritura o administración (Settings → Collaborators) y qué apps tienen acceso al repositorio
   (Settings → GitHub Apps). Toda sesión con escritura puede abrir PR y lanzar workflows.
2. Autenticación en dos pasos obligatoria para las personas con escritura.
