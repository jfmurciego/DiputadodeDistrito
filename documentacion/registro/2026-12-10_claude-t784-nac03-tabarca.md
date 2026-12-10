## 2026-12-10 — T-784 — Medir los trozos sueltos de Alicante en 2011-11 (paso de solo lectura)

**Causa.** El ensayo 48235734066 de nac03 en 2011-11 para en M04 con `ENTRADA_MUNICIPIO_NO_CONEXO` (`03014:[248, 1]`): una sección del municipio de Alicante queda suelta. Se supone que es la isla de Tabarca, pero el seccionado 2012 solo está en R2 y no se había comprobado. La base congelada `nac03_2025.yaml` solo declara un `topology_bridge` (Orihuela), así que el enlace de la isla hay que construirlo con evidencia, como en T-400 (D-299).

**Cambio.** Solo un paso de lectura, sin tocar el contrato, M04, M05, las huellas ni la política:
- `motor/herramientas/medir_trozos_municipio.py` 1.0.1: mide por polígono (una sección multipolígono cuenta por partes), une los que comparten borde, avisa de CUSEC duplicados y, de cada trozo suelto, da su centroide, la sección más cercana (distancia y puntos) y si comparte sección con el resto.
- `.github/workflows/p77-medir-trozos.yml` 1.0.0 (botón manual «P77 Medir trozos»): baja de R2 el seccionado de la época con el sha256 del contrato, ejecuta la herramienta y vuelca el resultado en el log y el resumen. No escribe en R2 ni en `main`.
- `pruebas/tests/test_t784_medir_trozos.py` y las dos listas de workflows manuales.

**Pendiente (segundo paso, otra entrega en la misma PR cuando haya medida).** Si la sección suelta es la isla de Tabarca: `topology_bridge` en `puentes_epoca.json` con evidencia; nac03 pasa a LISTA solo si el ensayo en seco, tras el reparto de T-780, da pérdidas por debajo del tope D-70 (1.877 votos).

**Pruebas.** `test_t784_medir_trozos`, `test_design_a_matriz_sintetica`, `test_codauto_preparation_contract`, `GovernanceHeaders` y `test_t220_renombrado` (con `PYTHONPATH=motor`).

**Riesgos.** Ninguno para huellas ni checkpoints (no toca M04/M05/política/fuente). Workflow nuevo, solo manual.
