## 2026-12-01 — T-596 — PAUT Automáticos: P90, fusión automática y revisor de PR en un solo workflow (PR 1 de 2)

- **Causa:** D-239 pide un solo automático visible, «PAUT», en lugar de «P90 Automático» y los dos «_P90 Automático — …».
- **Cambio:** `p90-automatico.yml` 1.7.0 se llama «PAUT Automáticos» (se conserva la ruta, que leen `campana_estado.py`,
  `metricas_proceso.py` y la fusión) y añade: (1) el revisor (`revisor_comprobar`, `revisor`, `veredicto`, copia de
  `revisor-pr.yml` 1.1.4; `pull_request` recibe también `ready_for_review` y `labeled`, y `pruebas_web` sigue limitado a
  opened/synchronize/reopened); (2) la fusión: `aviso_fusion` (en la PR, con `pruebas` y `pruebas_web` en verde) envía un
  `repository_dispatch` «fusionar» con el id del run, y `fusionar` (código de `main`, entorno `registro`) lee ese run por la API,
  exige que sea de este fichero y de una PR y decide como `auto-merge.yml` 1.3.5 (mismo guion). Un workflow no puede
  escucharse a sí mismo con `workflow_run`. El cierre de campañas sigue escuchando a «P00 Campaña». `metricas_proceso.py`
  1.2.1 acepta el nombre nuevo. Poda de dos copias de `legacy/workflows/` con el guion de T-585 (224 de 225).
- **Transición:** `auto-merge.yml` y `revisor-pr.yml` siguen hasta la PR 2; la fusión vieja solo atiende runs que aún se
  llamen «P90 Automático» (referencias de merge anteriores a esta PR), así que no hay dos fusiones sobre el mismo run. Con
  la etiqueta `revisar-ia` el revisor corre dos veces mientras dure la transición.
- **Pruebas:** `tests/test_t596_paut.py` (los dos `run:` nuevos bajo `bash -eo pipefail` con `gh` simulado: fusiona con SHA y
  título; no fusiona un run de otro fichero, de otro evento, de otra suite ni con un aviso mal formado); `tests/_t596.py`
  deshace solo este cambio para las comparaciones con las copias congeladas de P90. Suite completa en local.
- **Pendiente (PR 2):** probar la fusión en una PR real midiendo tiempos (antes: fin de P90 → fusión por `workflow_run`;
  después: fin de `pruebas` → fusión por `repository_dispatch`) y retirar `auto-merge.yml` y `revisor-pr.yml`.
