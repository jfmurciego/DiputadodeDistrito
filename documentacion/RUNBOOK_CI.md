# Runbook de CI y campañas

**Versión:** 1.0.0  
**Fecha:** 2026-12-18  
**Estado:** candidato  
**Anterior:** ninguna (fichero nuevo)  
**Motivo:** auditoría del 18-12-2026 (M-A7-15, H-A7-19): no había un lugar único con «qué hacer si»; solo lecciones dispersas en `.claude/rules/workflows.md`.

Una página. Solo recoge lo que los workflows y las reglas ya hacen (cada punto cita su fuente) y dice «pendiente» lo que no está escrito. Roles (`CLAUDE.md`):
propietario (permisos y decisiones) → planificador (qué) → Coordinador (PR/CI, tablero `documentacion/ESTADO.md`, lecciones) → Operador (único que lanza y
publica) → implementadores. En los comandos, `R=jfmurciego/DiputadodeDistrito`; en la nube todo va por `gh api` REST (`gh workflow run` falla; `--paginate` tampoco: `&page=N`).

## 1. `main` en rojo
- Comprueba si el fallo es tuyo: ejecuta los tests en `origin/main` antes de tocar nada (`CLAUDE.md`). «`pruebas` verde» no es «main verde» (los runs superados salen `cancelled`):
  `gh api "repos/$R/actions/workflows/p90-automatico.yml/runs?branch=main&event=push&status=completed&per_page=20" --jq '.workflow_runs[] | select(.conclusion != "cancelled") | [.id, .conclusion, .head_sha[0:8]] | @tsv' | head -1`
- Causa sin bajar logs: `gh api repos/$R/check-runs/<job_id>/annotations`; con log: `gh run view <id> --log-failed | grep -E "::error|Traceback|Error"` (con `tail` solo sale la limpieza).
- Arreglo: una PR que corrige o `git revert` (tras un rebase, el force push se deniega). Si lo dejó una campaña: `git revert --no-commit` commit a commit filtrando por autor, sin humanos en el rango, y `git diff`
  contra la base (`.claude/rules/workflows.md`, «Campañas y `main` (11-14)»). Un rojo de `test_catalogo_procedencia` sobre un commit de registro es una carrera: se cura con el siguiente run (misma regla, «Fusión en campaña (11-15/16)»).
- Mientras dure no se fusiona ninguna PR (`CLAUDE.md`) y las campañas se paran solas con `CI_MAIN_ROJO` (`motor/herramientas/campana_estado.py ci-main`; paso «CI de main (T-638)» de `p00-campana.yml`).
- Avisa: Coordinador (PR/CI); si lo dejó una campaña, también el Operador.

## 2. Campaña atascada
- Una campaña a la vez (D-147): el paso «Una campaña a la vez» de `.github/workflows/p00-campana.yml` lista los runs vivos y rechaza la segunda con el run que bloquea. Verlos:
  `for e in in_progress queued waiting requested pending; do gh api "repos/$R/actions/workflows/p00-campana.yml/runs?status=$e&per_page=100" --jq '.workflow_runs[] | [.id, .status, .display_title] | @tsv'; done`
- Causa: skill `diagnosticar-run` (cinco líneas, con el catálogo de causas) y `gh api repos/$R/actions/runs/<id>/jobs` → job fallido → anotaciones (§1).
- No relanzar «para ver qué pasa»: un solo chat Operador lanza (`CLAUDE.md`, skill `operador` puntos 5 y 6). Si el dispatch no deja run visible (`DESCONOCIDO`), reconcilia con `gh api` antes de reintentar: un segundo lanzamiento duplica el efecto.
- Reintento: solo dentro de la ficha vigente de `documentacion/autorizaciones/` (3 intentos por territorio y familia, tope de coste, caducidad; D-286). Fuera de ella o caducada: parar e informar.
  Lanza el Operador: `gh api -X POST repos/$R/actions/workflows/p00-campana.yml/dispatches -f ref=main -f "inputs[k]=v"`.
- Avisa: Operador (lo anota en la ficha) y línea de cierre al Coordinador; al propietario solo si hay que ampliar o renovar la ficha.

## 3. Robot caído
- Los robots de `.github/workflows/p90-automatico.yml` (jobs `catalogo`, `resultados`, `numeracion`, `estado_vivo`; `metricas`, los lunes 05:17 UTC) empujan a `main` con la app `ddd-registro`; un push suyo que solo toca las rutas de `RUTAS_ROBOT` corre el guardián y no la batería completa.
  Los cuatro primeros llevan `continue-on-error: true`: si fallan, el run sale verde y solo queda el `::error` y el resumen del job. Míralo a mano:
  `gh api repos/$R/actions/runs/<id>/jobs --jq '.jobs[] | [.name, .conclusion] | @tsv'`
- Estado: registro pendiente de numerar `python motor/herramientas/numerar_registro.py --comprobar`; guardián del registro `python motor/herramientas/comprobar_guardian_main.py registro`;
  catálogo `python motor/herramientas/catalogo_procedencia.py --comprobar` (compruébalo en la cabeza antes de abrir una tarea: `.claude/rules/workflows.md`, «Fusión en campaña (11-15/16)»).
- La nocturna (cron `23 2 * * *`) abre o comenta el issue «Batería nocturna de main en rojo» si `pruebas` falla (job `aviso_nocturna`).
- Avisa: Coordinador.

## 4. Tope de gasto
- Tope de 15.000 min/semana, aviso al 70 % y al 100 %, sin corte automático (D-46; `motor/herramientas/metricas_proceso.py`, `documentacion/autorizaciones/README.md`). Semana en curso:
  `jq '.minutos_actions.gasto_semanal.por_semana[-1]' web/dashboard/metricas_proceso.json` (lo regenera P90 los lunes 05:17 UTC) o `python motor/herramientas/metricas_proceso.py` (necesita `GH_TOKEN`; imprime «Gasto <semana> … AVISO»).
- Al llegar al tope, el Operador para y informa (skill `operador`, punto 1); seguir es decisión del propietario: `corte_automatico` sigue en `false` (D-46). Antes de lanzar o abrir chats, skill `presupuesto`.
- Avisa: Operador → Coordinador; decide el propietario.

## 5. Rotación de secretos
- Pendiente: no hay un procedimiento de rotación escrito. Lo que sí está escrito: qué lee cada job, `git grep -o -E "(secrets|vars)\.[A-Z0-9_]+" -- .github/workflows`; la nube no puede listar secretos ni variables (403 del proxy);
  uno de entorno tapa al de repositorio del mismo nombre y un job sin entorno solo ve los de repositorio (`CLAUDE.md`). Los de la app de registro (`DDD_REGISTRO_APP_*`) solo viven en entornos limitados a `main` (`.claude/rules/workflows.md`, «Secretos de la app de registro»);
  el reparto de las llaves de R2 está en `documentacion/SEGURIDAD_T550_T552_T554_Y_LISTA_GITHUB.md`.
- Avisa: propietario (los secretos están en los ajustes del repositorio, que la nube no ve).

## 6. Dependabot fallido
- `.github/dependabot.yml`: acciones (agrupadas, semanal) y pip de `operacion/` (semanal, máximo 5 PR); solo parches, se ignoran las menores y mayores.
  Sus PR pasan la misma `pruebas`; la versión de una acción de terceros la ignoran los tests de equivalencia con legacy (`pruebas/tests/_uses_sin_version.py`; `.claude/rules/workflows.md`, «T-392»).
- Ver las abiertas: `gh api "repos/$R/pulls?state=open&per_page=100" --jq '.[] | select(.user.login == "dependabot[bot]") | [.number, .title, .head.sha[0:8]] | @tsv'`; causa con las anotaciones (§1).
  Probar un bump: worktree + merge sobre `main` (su rama puede no compartir historia con `main`).
- Una PR que toca `.github/` no la fusiona el auto-merge (`RUTAS_PROTEGIDAS` de `motor/herramientas/decidir_auto_merge.py`): la fusiona el propietario o el Operador con su permiso explícito (skill `operador`).
- Avisa: Coordinador; propietario si la PR toca `.github/`.
