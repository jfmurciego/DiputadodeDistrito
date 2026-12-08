## 2026-12-08 — T-763 — `historico_epoca_r2.py desde-cadena` existía como función pero no como subcomando

**Causa.** El ensayo en seco de la época (run 48036678808) llegaba a M8 OK y caía con «invalid choice: 'desde-cadena'»: `main()` no registraba el subcomando que llama `p00-campana.yml`. Los tests llamaban a `desde_cadena(...)` directo y comprobaban solo el texto del workflow.

**Qué cambia.**
- `motor/herramientas/historico_epoca_r2.py` 1.1.2 (antes 1.1.1, en `legacy/herramientas/`): subcomando `desde-cadena` (`--eleccion --territorio --run --salida --destino [--segundos]`, más `--raiz` solo para pruebas) que despacha a `desde_cadena` e imprime lo mismo que `empaquetar`. Errores: rc 1 por `ErrorProducto`; un fichero de la cadena ausente sigue levantando `FileNotFoundError` (como la función).
- Tests: `DesdeCadena` (CLI real con los argumentos del workflow + control negativo) y `SubcomandosDelWorkflow` (todo `historico_epoca_r2.py <cmd>` de p00-campana.yml existe en el parser; control negativo). `p00-campana.yml`, motor y huellas intactos.
