# Guía de ajustes de GitHub (para el propietario)

**Versión:** 2.0.0  
**Fecha:** 2026-12-11  
**Estado:** candidato  
**Anterior:** archivo/legacy/docs/GUIA_AJUSTES_GITHUB_v1.3.0_20261205.md  
**Cambios 2.0.0:** T-551: reescrita como lista corta de pasos numerados con enlaces directos; el detalle de compatibilidad (antiguo apartado 8) se reduce a avisos junto a cada paso.  
**Motivo:** que el propietario la siga solo, sin ayuda, en unos 30 minutos.

Todo se hace en github.com con tu cuenta (administrador). Ningún paso toca código. Orden recomendado: de arriba abajo.
Repositorio: https://github.com/jfmurciego/DiputadodeDistrito

## A. Antes de nada: el entorno `irreversible` (obligatorio antes de fusionar T-554)
1. Abre [Settings → Environments → New environment](https://github.com/jfmurciego/DiputadodeDistrito/settings/environments/new).
2. Nombre exacto: `irreversible`. Pulsa «Configure environment».
3. Marca «Required reviewers», escribe `jfmurciego` y pulsa «Save protection rules».
4. En «Deployment branches and tags» elige «Selected branches and tags» → «Add deployment branch or tag rule» → `main`.
5. **No añadas secretos.** Es solo una puerta: borrar de R2 y el Zenodo real esperarán tu aprobación.

## B. Entornos existentes
6. Abre [Settings → Environments](https://github.com/jfmurciego/DiputadodeDistrito/settings/environments).
7. Para cada uno de `registro`, `publicacion`, `produccion` y `github-pages`: clic en el nombre → «Deployment branches and tags» → «Selected branches and tags» → regla `main`.
8. En `produccion` **no pongas revisor** (D-127). Aviso: tras esto, un workflow con jobs de entorno solo se lanza desde `main`.

## C. Actions
9. Abre [Settings → Actions → General](https://github.com/jfmurciego/DiputadodeDistrito/settings/actions).
10. «Workflow permissions» → «Read repository contents and packages permissions». Deja **desmarcado** «Allow GitHub Actions to create and approve pull requests». Guarda.
11. «Fork pull request workflows from outside collaborators» → «Require approval for all outside collaborators». Guarda.

## D. Fusiones
12. Abre [Settings → General](https://github.com/jfmurciego/DiputadodeDistrito/settings#pull-requests-heading) y baja a «Pull Requests».
13. Deja marcado solo «Allow squash merging»; desmarca «Allow merge commits» y «Allow rebase merging».
14. **No desmarques «Allow auto-merge» todavía**: la fusión nativa de las sesiones en la nube la necesita.

## E. Regla de `main`
15. Abre [Settings → Rules → Rulesets](https://github.com/jfmurciego/DiputadodeDistrito/settings/rules) y entra en la regla activa `proteger-main` (si hay otras inactivas o sin ramas, bórralas).
16. Debe tener: «Restrict deletions», «Block force pushes», «Require status checks to pass» con `veredicto` y, nuevo, «Require a pull request before merging» con «Require review from Code Owners».
17. «Bypass list»: la app de registro en «Always» y el rol de administrador en «Always». Guarda con «Save changes».
18. Prueba: abre una PR solo de documentación y comprueba que el Coordinador la fusiona. Si falla, vuelve a esta regla y quita solo «Require a pull request…». Solo si la prueba pasa, cambia el bypass de administrador a «For pull requests only».

## F. Cloudflare (R2)
19. Abre [Cloudflare → R2 → Manage API tokens](https://dash.cloudflare.com/?to=/:account/r2/api-tokens) y crea tres tokens limitados a su bucket: **lectura**, **escritura sin borrado** y **borrado**.
20. No sustituyas todavía los tokens actuales en GitHub: eso exige cambiar workflows y va aparte.

## G. Acceso
21. Abre [Settings → Collaborators](https://github.com/jfmurciego/DiputadodeDistrito/settings/access) y quita a quien no deba escribir.
22. Abre [Installed GitHub Apps](https://github.com/jfmurciego/DiputadodeDistrito/settings/installations) y revisa qué apps entran. No quites la app de registro.
23. Activa la autenticación en dos pasos: [github.com/settings/security](https://github.com/settings/security).

## Cómo saber que quedó bien
Pega esto en una sesión cloud (solo lectura) y compara:
- `gh api repos/jfmurciego/DiputadodeDistrito/rulesets`: una sola regla activa sobre `~DEFAULT_BRANCH`.
- `gh api repos/jfmurciego/DiputadodeDistrito --jq '{allow_squash_merge,allow_merge_commit,allow_rebase_merge,allow_auto_merge}'`: `true, false, false, true`.
- `gh api repos/jfmurciego/DiputadodeDistrito/environments --jq '.environments[].name'`: debe incluir `irreversible`.

Los secretos no se pueden listar desde la nube (403): se revisan en la web, en [Settings → Secrets and variables](https://github.com/jfmurciego/DiputadodeDistrito/settings/secrets/actions).
