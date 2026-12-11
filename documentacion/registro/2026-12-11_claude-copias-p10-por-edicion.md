## 2026-12-11 — R2 — Copias de los paquetes P10 por edición preparadas

Causa: la poda de los 142 paquetes P10 de `arc-e/` (11,11 GB) exige antes la copia por edición de los 120 citados (D-198), y hay 0 en R2; los `ddd-source-package` caducan, así que archivar de nuevo no vale.
Cambio: `motor/herramientas/copiar_p10_por_edicion.py` 1.0.0 (copia en el servidor de R2 cada paquete a su ruta por edición con su `manifiesto.json`; no pisa, no baja, no borra; simula por defecto), lista de 120 filas con sha256 en `archivo/docs/ESTUDIOS/T145_PODA_R2/` y ficha PREPARADA `2026-12-12_copias-p10-por-edicion`.
Pruebas: `test_copiar_p10_por_edicion` (6 casos con R2 simulado). No se ha tocado R2 ni se ha lanzado nada.
Riesgos: falta el cableado en P70 (workflow compartido); la poda sigue sin autorizar.
