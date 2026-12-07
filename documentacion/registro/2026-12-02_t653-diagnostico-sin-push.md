## 2026-12-02 — T-653 — El diagnóstico automático de una 00 fallida ya no depende de un push sin permiso

- Causa: `p20-distritos.yml` declara `contents: read` (T-379 2b, D-163). Al fallar M04 en la 00 de Madrid (run 46834486074), el paso «Publicar diagnóstico automático» empujaba a `diagnostico/auto` con `github.token` y GitHub lo rechazaba con 403 («denied to github-actions[bot]»): el diagnóstico se perdía.
- Cambio: los dos pasos de diagnóstico del workflow (M04/M05 y certificación) empaquetan con `--dry-run --stage-dir` y suben el paquete como artefacto del job; sin token ni ampliar permisos. La herramienta no cambia.
- Pruebas: `test_publicar_diagnostico_auto` v1.2.0 (copia anterior en legacy): reproduce el 403 del push con token de solo lectura y exige que los pasos no empujen a git y que el artefacto tenga `failure()`, retención y sin `continue-on-error`. `tests/_t653.py` deshace el cambio para las equivalencias (T-377, T-379 2a/2b/3b).
- Mapa de almacenamiento 1.2.0 (copia 1.1.0 en legacy): el prefijo `ddd-diagnostico-auto-` va en `actions_auditorias`, con `ddd-diag-poblacion-`.
- Riesgos: los artefactos no se bajan desde la nube (403): se leen desde un runner o el Mac. No cambia M04/M05, política ni huellas: no hace falta 00 nueva. Debe pasar el ensayo de cadena de T-690 y no fusionarse con una cadena en marcha (D-276). No toca identidad ni HEAD.
