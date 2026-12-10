## 2026-12-10 — T-784 — Medir los trozos sueltos de Alicante en el ensayo en seco de 2011-11 (solo lectura)

**Causa.** El ensayo 48235734066 de nac03 en 2011-11 para en M04 con `ENTRADA_MUNICIPIO_NO_CONEXO` (`03014:[248, 1]`): una sección del municipio de Alicante queda suelta (se supone Tabarca). El seccionado 2012 solo está en R2 y no se había comprobado; la base congelada `nac03_2025.yaml` solo declara el puente de Orihuela, así que el enlace de la isla hay que declararlo con evidencia, como en T-400 (D-299).

**Cambio.** Solo lectura; no toca el contrato, M04, M05, las huellas ni la política:
- `motor/herramientas/medir_trozos_municipio.py` 1.1.0: mide por polígono (una sección multipolígono cuenta por partes), une por borde compartido, avisa de CUSEC duplicados y, de cada trozo suelto, da centroide, área, sección más cercana (distancia y puntos) y si comparte sección con el resto; `--provincia` recorre todos los municipios y solo imprime los que tienen trozos sueltos.
- `.github/workflows/p00-campana.yml` 1.5.7: UN paso nuevo en «Histórico prueba», solo en «Ensayo en seco de la época», con `continue-on-error` (no cambia el rc ni oculta el fallo de la cadena); vuelca la medida al resumen. Sin jobs, entradas, llaves ni workflow nuevos. Copia de la 1.5.6 en `archivo/legacy/workflows` y retirada de una copia no citada (tope de t585).
- Tests: `test_t784_medir_trozos`; `test_t599_ensayo_en_seco` y `test_t782_ensayo_apartadas` pasan a 1.5.7.

**Siguiente.** El Operador lanza el ensayo en seco de nac03 2011-11 y pasa el resumen. Si el trozo es la isla de Tabarca: `topology_bridge` en `puentes_epoca.json` con evidencia (como T-400) y ensayo en seco; LISTA solo con pérdidas < 1.877 votos tras T-780. Si no es isla, se para.

**Riesgos.** Ninguno para huellas ni checkpoints.
