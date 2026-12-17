## 2026-12-11 — T-777 — P80: comparativa GerryChain y redist lanzable por el Operador

- Causa: la comparativa (fusionada en #1528) no se podía lanzar: faltaba sacar el caso de un run y un punto de entrada.
- Cambio: `exportar_caso_comparativa.py` 1.0.0 (grafo P23, composición del candidato canónico y tolerancia del contrato → caso JSON), `p80_comparativa.sh` 1.0.0 y alcance nuevo «comparativa GerryChain y redist» en P80 1.6.0, dentro del job de solo lectura `comparar_p30` (pares territorio:run, como «comparar con el publicado»). La copia de P80 1.5.0 va a `archivo/legacy/workflows` y se retira `archivar-artefactos-r2_v1.0.1` (no citada; fila en INDICE_RETIRADOS) por el tope de t585.
- Pruebas: `test_exportar_caso_comparativa` (6) y `test_p80_comparativa` (5).
- Límite: los nodos son secciones, no las unidades `ddd_unit_id`; GerryChain y redist no parten de la disciplina municipal. Redist solo corre si hay R: el runner no lo trae y la fila sale NO_DISPONIBLE.
- Efectos: P80 sube a 1.6.0; los demás alcances, idénticos; sin 00; no escribe en R2 ni en main; no se ha ejecutado contra un run real.
