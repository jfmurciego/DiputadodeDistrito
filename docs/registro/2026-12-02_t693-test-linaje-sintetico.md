## 2026-12-02 — T-693 — El test de linaje de nac08 no depende del estado vivo del catálogo
- Causa: tras el cierre de nac08 (57d95a62, run 46955066801, job 143727223771) `GeneracionPendiente.test_nac08_de_hoy_es_pendiente…` exigía `generacion_pendiente` sobre la fila real de nac08; Barcelona ya se regeneró y dejó de estar pendiente. main en rojo.
- Cambio: `tests/test_t570_linaje_nac_catalogo.py` 1.3.0: la aserción «pendiente» (nac01-11, incluida nac08) se hace sobre catálogo temporal sintético; se mantiene que el catálogo real no bloquea nac08. Resto del fichero auditado: sin más aserciones sobre estado vivo de nac concretas (las demás usan nac22 sintética).
- Pruebas: pasa con el catálogo de main; con `generacion_pendiente` roto en una copia el módulo falla.
- Efectos: solo test; sin motor, política ni huellas.
