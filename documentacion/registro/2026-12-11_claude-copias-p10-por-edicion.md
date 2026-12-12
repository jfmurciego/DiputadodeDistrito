## 2026-12-11 — R2 — Copias de los paquetes P10 por edición preparadas

Causa: la poda de los 142 paquetes P10 de `arc-e/` (11,11 GB) exige antes la copia por edición de los 120 citados (D-198), y hay 0 en R2; los `ddd-source-package` caducan, así que archivar de nuevo no vale.
Cambio: `motor/herramientas/copiar_p10_por_edicion.py` 1.0.0 (copia en el servidor de R2 cada paquete a su ruta por edición con su `manifiesto.json`; no pisa, no baja, no borra; simula por defecto), lista de 120 filas con sha256 en `archivo/docs/ESTUDIOS/T145_PODA_R2/` y ficha PREPARADA `2026-12-12_copias-p10-por-edicion`.
Pruebas: `test_copiar_p10_por_edicion` (6 casos con R2 simulado). No se ha tocado R2 ni se ha lanzado nada.
P70 Archivo 1.7.0: acción «P78 Copiar paquetes P10 a su edición» (job `copiar_p10_por_edicion`, simulación por defecto); copia 1.6.2 en legacy y retirada de `publicar-version-mapa_v1.1.2` (fila en INDICE_RETIRADOS) por el límite de `test_t585`; capa `_t785b` en los tests que comparan P70 con copias congeladas.
Riesgos: toca un workflow compartido (p70); la poda sigue sin autorizar.
