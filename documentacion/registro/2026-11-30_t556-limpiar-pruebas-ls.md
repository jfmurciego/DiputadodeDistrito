## 2026-11-30 — T-556 — `limpiar_pruebas` de la P90: `aws s3 ls` sin `--only-show-errors`

- **Causa:** `_aws` de `herramientas/pruebas_web_r2.py` añadía `--only-show-errors` a todos los comandos; `aws s3 ls` no lo admite
  («Unknown options», exit 1). No se veía porque faltaba `R2_PRUEBAS_BUCKET`; al definir las variables de R2, `limpiar_pruebas` cayó en rojo.
- **Cambio:** `pruebas_web_r2.py` 1.0.1 (legacy 1.0.0): `ls` ya no recibe la opción; `sync`, `cp` y `rm` la conservan. Revisadas las demás
  llamadas `aws s3` de `herramientas/`: ninguna otra usa `ls`.
- **Pruebas:** `test_ls_sin_only_show_errors_y_el_resto_si` (simula `subprocess`, sin red ni claves) falla si a `ls` le llega la opción.
