## 2026-11-30 — T-573 — Copia durable en R2 del producto territorial completo (herramientas)

- **Causa.** La puerta de validación y la carga de resultados solo leen el producto territorial completo (caché, ejecución,
  fuentes) y su auditoría desde los artefactos de Actions, que caducan a los 14 días. No había copia durable completa (diseño #1078).
- **Cambio (PR-1 de 3, sin workflows).**
  - `herramientas/almacen_m06_r2.py` 1.2.0: subcomando `conservar`. Baja de Actions el producto territorial y la auditoría de
    una ejecución, exige que su SHA-256 sea el `digest` de Actions (si no, falla y no sube), los guarda en
    `arc-p/m06/<artefacto>_<sha12>.zip` (subida idempotente y condicional; clave ocupada con otro sha256 = fallo) y deja un
    manifiesto `arc-p/m06/<producto>_<sha12>.json` que ata producto y auditoría. Sin marcas de tiempo: repetir da lo mismo.
  - `herramientas/localizar_artefacto_durable.py` 1.3.0: con SHA-256 acreditado y R2 configurado, si el artefacto de Actions
    no está vivo prueba esa clave determinista antes de la release (sin índice); bytes distintos salen con 45. Con el
    artefacto vivo, Actions como hoy; si contradice la acreditación, bloquea sin buscar copias. `--estado-sha256` toma el
    SHA-256 de la auditoría del manifiesto del producto: manifiesto que no casa, incompleto o ilegible = 45; error de R2
    distinto de «no existe» = 44; sin manifiesto (404) = como hoy; sin R2 configurado = error.
  - Ficha `docs/autorizaciones/2026-11-29_regeneracion-exacto-un-hilo.md` 1.3.0: condición previa 5, PR-1 y PR-2 de T-573 en `main`.
- **Pruebas.** `tests/test_t573_estado_m06_r2.py` (20, R2 simulado en directorio, Actions simulado, sin red ni claves): con el
  artefacto borrado el localizador sirve la copia de R2 verificada; un byte alterado da 45; sin copia, 44 como hoy;
  `conservar` falla si los bytes no casan con el digest y no resube; objeto sin metadato sha256 (ni se sirve ni se pisa);
  manifiesto incompleto; error de R2 distinto de 404; y la línea de órdenes con `--estado-sha256`, con y sin R2. En verde también `test_localizar_artefacto_durable`,
  `test_t302_permisos_almacen` y `test_t529_mapa_almacenamiento`.
- **Riesgos.** Nada lo llama aún (PR-2: paso de la 00; PR-3: carga de resultados y puerta). El manifiesto no lleva firma:
  quien tenga la llave de escritura de R2 podría alterarlo (aceptado en el diseño). No invalida checkpoints ni huellas.
