## 2026-12-07 — T-750 — La excepción R015 de la mudanza no es un candado

Causa: `tests/test_mudanza.py` (en `main` con #1427) fallaba con «cambiado después de la mudanza» en cualquier PR posterior que tocase uno de los ficheros de `herramientas/mudanza_ficheros_reescritos.txt` (p. ej. el bump de una acción de Dependabot en `p90-automatico.yml`, #1434), aunque cumpliese VERSIÓN + `legacy/`. La excepción debía valer solo para el commit de la mudanza.

Cambio: `herramientas/mudanza.py` 1.0.1 (copia 1.0.0 en `legacy/`): `comprobar_lista` ya no falla por un fichero cambiado o borrado después (deja de estar exento y lo juzga la regla normal: test_r015/t545); solo falla si un fichero sigue registrado con su sha256 y no es reproducible desde su versión base, o si la lista y `mudanza_base.json` son incoherentes. El control de huellas contra el sha fijo pasa a `python herramientas/mudanza.py huellas [--ref origin/main]` (compara el árbol con la rama destino; lo ejecutan las PR de mudanza), porque el sha fijo bloquearía cualquier cambio legítimo posterior del motor (T-754, fase 2); `test_mudanza` 1.0.1 (copia 1.0.0) conserva el control negativo de las huellas y de la lista.

Pruebas: `python -m unittest tests.test_mudanza`; con un cambio simulado en `p90-automatico.yml` y en `herramientas/catalogo_procedencia.py` (ficheros de la lista) el test pasa.
