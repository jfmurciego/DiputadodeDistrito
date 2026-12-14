## 2026-12-14 — Checkpoints — `--params` con y sin `motor/` en las huellas M04/M05

- **Causa.** Tras #1583, P24 cayó en `huella_checkpoint_motor` (run 49295648121): `FileNotFoundError: …/motor/motor/territorios/aut14/config/aut14_2025.yaml`. P20 pasa `PARAMS=motor/territorios/…` (relativo al repositorio) y `--root-dir .`; `raiz_motor()` ya añade `motor/` y el `--params` volvía a llevarlo.
- **Cambio.** Los dos `main()`: si el `--params` relativo no existe bajo la raíz del motor pero sí desde el directorio actual, se usa este. Acepta las dos formas (`territorios/…` y `motor/territorios/…`).
- **Pruebas.** Test nuevo `test_huella_checkpoint_raiz_y_params` (las dos herramientas, las dos formas de ruta, `cwd` = raíz del repositorio, mismo valor) y su registro en el catálogo y los pesos de CI. No se reprodujo P24 completo: necesita imagen, geopandas y R2.
- **Efecto.** Ninguno en mapas ni huellas.
