## 2026-12-12 — Promoción de fuente — Ruta del contrato materializado bajo motor/

- **Causa.** Tras #1562 la P00 falló un paso después (run 49032700081, «Registrar fuentes territoriales preparadas»): `FileNotFoundError: territorios/nac36/config/nac36_2025.yaml`. `promote` unía `contract_path` (relativo a `motor/`, como lo devuelve `materializar_contrato_generacion`) con la raíz del repositorio.
- **Cambio.** `promover_catalogo_tras_preparacion.py`: `contract = raiz_motor(root) / contract_rel`.
- **Efecto.** Ninguno en mapas ni huellas; desbloquea la preparación.
- **Pruebas.** Promoción automática, desacoplo de preparación y receipt bajo motor/ en local (verdes). Sin test nuevo: el árbol plano de los tests no distingue la raíz; la comprueba la P00.
