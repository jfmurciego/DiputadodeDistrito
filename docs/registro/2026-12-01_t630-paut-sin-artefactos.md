## 2026-12-01 — T-630 — PAUT deja de subir artefactos a GitHub

- Causa: `p90-automatico.yml` (PAUT) subía cinco artefactos de Actions (`n08-cinco-provincias-cusec-original`, `ci-unittest-<run>-<intento>-grupo-<n>`,
  `validaciones-contratos-<run>`, `ddd-documentacion-<sha>`, `visor-publico-verificado-<run>`). Los cinco eran diagnósticos solo en fallo
  (`if: failure()`, `continue-on-error`, retención de 1 día). Ningún job ni workflow los descarga (grep de `download-artifact`,
  `descargar_artefacto` y de los nombres en `.github/`, `herramientas/` y `tests/`: solo aparecen en PAUT y en fixtures congeladas), y desde la
  nube los artefactos no se bajan. Frente R2 (D-233, D-242).
- Cambio: `p90-automatico.yml` 1.7.3. Se quitan los cinco pasos de subida; ninguno pasa a R2 porque ninguno tiene consumidor. Lo que enseñaban
  sigue en el log del paso (`tee ci-*.log`, validaciones impresas, salida de `zensical`). No se tocan `if`, `needs`, permisos, secretos ni acciones.
  El paso «Exportar expedientes nominales N08 originales» (solo en la rama `work/n08-nominal-exceptions-20261019`) se queda: queda fuera de esta tarea.
- Tests: `tests/test_t630_paut_sin_artefactos.py` (cero `upload-artifact` y `download-artifact`, también en comentarios; control negativo;
  `tests/_t630.py` repone exactamente cinco). `tests/_t630.py` encadenado en `tests/_t583.py` para las equivalencias con las copias congeladas.
  `tests/test_artefactos_ci_cuota.py`: PAUT sin subidas (antes 5).
- Pruebas: la ejecución de PAUT en esta PR comprueba los jobs; no hay nada que dejar en R2 (ningún artefacto pasó a R2). Copia en
  `legacy/workflows/p90-automatico_v1.7.2_20261201.yml` (límite de 225).
- Riesgos: si falla la batería, ya no queda el ZIP de logs de 1 día; hay que leer el log del paso. Sin efecto en huellas, motor ni publicación.
