## 2026-12-14 — Checkpoints — Huellas M04/M05 con la raíz del motor

- **Causa.** El lote 1 de medición (run 49271123530) cayó en «P24 Formación inicial de distritos»: `FileNotFoundError: No existe componente M05 para huella: modulos/05_optimizar_distritos.py`. P20 invoca `huella_checkpoint_m05.py` y `huella_checkpoint_motor` con `--root-dir .` (raíz del repositorio), pero tras T-754 sus rutas lógicas y el `--params` son relativos a `motor/`.
- **Cambio.** Los dos `main()` resuelven `raiz_motor(args.root_dir)` (idempotente si ya se pasa `motor/`). Sin tocar el workflow.
- **Efecto.** Ninguno en mapas ni huellas; desbloquea la creación del checkpoint en P20.
- **Pruebas.** Ambas herramientas con `--root-dir .` y con la raíz del motor dan la huella sobre aut08 (10 ficheros del motor M05); tests que citan las huellas en local.
