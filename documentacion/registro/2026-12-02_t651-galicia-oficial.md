## 2026-12-02 — T-651 — Votos autonómicos de Galicia desde la fuente oficial de la Xunta (D-259)

**Qué pasa hoy.** Los votos por sección de aut12 salían del Observatorio (`secundaria`), aunque la declaración de Galicia fija la fuente oficial: 4 CSV por mesa de abertos.xunta.gal. Cantabria y Cataluña quedan `secundaria` (decisión del Planificador: sus fuentes, r2.dev y gencat.cat, dan 403 desde la nube y la huella del original de Cataluña no está en el repositorio; pasarlas a oficial queda en pendientes del propietario).

**Cambio.**
- `herramientas/reagregacion_autonomicas_oficial.py` 1.0.0 (fichero nuevo): misma reagregación que `reagregacion_autonomicas.py --mapa-vigente` (seccionado 2024 → 2025, peso por población, composición del run M08 vigente, mayor resto) pero con los votos de los CSV oficiales por mesa. Verifica cada CSV contra la huella sha256 de su descarga original (manifest.json de la F10, misma URL que la declaración; si no coincide, `HUELLA_DISTINTA`), agrega mesa → sección, excluye las mesas «Residentes ausentes» (CERA) y cuadra cada provincia con su fila «Total» (exacto).
- `datos/resultados/doble_vuelta_autonomicas/aut12/202402/MANIFEST.json`: `procedencia: "oficial"`, `fuentes.oficial` con URL y sha256 de los 4 CSV, `cuadre.oficial` con el total oficial (1 488 705 con CERA − 22 504 CERA = 1 466 201). Los CSV por distrito salen idénticos a los anteriores (el Observatorio ya coincidía con la Xunta), así que no cambia ningún dato publicado.
- Tabla de T-649: fila aut12 → `oficial` con esta evidencia.

**Criterios D-216.** Hoy: aut12 sale de fuente secundaria. Por qué: la fuente oficial estaba declarada pero no se usaba. Qué recibe el visor: sin aviso de fuente secundaria en Galicia cuando P40 publique. Si no se hace: el aviso suave sigue en Galicia. Aceptación: (1) cuadre con el total oficial: defecto 0,0 ≤ TOPE_D17 0,005, pérdida 0, diferencia máxima por partido 0; (2) procedencia `oficial`, con evidencia en la tabla de T-649; (3) `tests/test_t651_galicia_oficial.py` (lector de mesas, huellas, totales por partido contra literales oficiales, MANIFEST).

**Pruebas.** `test_t651_galicia_oficial` 1.0.0 (nuevo), `test_t646_oficial_aut` 1.2.0 (aut12 `oficial` en la tabla).

**Riesgos.** Sin 00 ni publicación. El CSV oficial se lee del paquete de auditoría de la F10 (`docs/AUDITORIAS/…/paquetes/galicia/`): la copia se verifica por sha256 contra la descarga original, pero regenerar desde la URL de la Xunta exige red hacia abertos.xunta.gal (hoy 403 desde la nube). Regenerar el MANIFEST con `reagregacion_autonomicas.py` volvería a escribir `secundaria`.
