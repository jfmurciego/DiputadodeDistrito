## 2026-12-02 — T-649 — Procedencia en tres niveles (oficial · secundaria · archivo) y aviso suave (D-259)

**Causa.** Criterio del propietario (D-259): «oficial» = organismo electoral o autonómico directo, o espejo con la misma huella sha256 que el original; «secundaria» = fuente con `rol: secundaria` en el catálogo (Observatorio Electoral de las Naciones); «archivo» = copia de archivo no oficial. T-646 solo distinguía `oficial=false` en aut08 y, sin el campo, no avisaba. Hallazgo: los votos por sección de 13 comunidades salen del Observatorio, no de un organismo oficial. La cadena «sin fuente oficial local: AVISO» de `cuadre.oficial` habla del cuadre de totales (no hubo fichero oficial local con que contrastar), no de la fuente de los votos.

**Cambio.**
- Los 16 MANIFEST de `datos/resultados/doble_vuelta_autonomicas/` llevan `procedencia` (tabla abajo).
- `herramientas/publicar_doble_vuelta.py` 1.5.0 → 1.6.0: cada entrada AUT del INDEX lleva `procedencia` (sustituye al `oficial` bool); si falta o no es válida, la publicación PARA con `PROCEDENCIA_AUSENTE`.
- `herramientas/reagregacion_autonomicas.py` 1.2.0 → 1.3.0: su MANIFEST escribe `procedencia: "secundaria"` (no se pudo regenerar: descarga del Observatorio; los 13 MANIFEST se editaron con una sola línea).
- Visor: `explorar.js` 1.14.0, `explorar.css` 1.6.0. `archivo` → «Fuente no oficial: copia de archivo» (fuerte); `secundaria` → «Datos por sección de fuente secundaria (Observatorio Electoral de las Naciones)» (suave); `oficial` o sin campo → nada.

**Pruebas.** `test_t646_oficial_aut` 1.1.0 (tres niveles, sin MANIFEST, sin campo, valor inválido y bool paran; los 16 MANIFEST reales contra la tabla y sin comunidades fuera de ella), `test_t427_publicar_aut` 1.1.0 (montaje con MANIFEST), `test_visor_v4_fuente_no_oficial` 1.1.0 (Playwright, job `web`: aviso fuerte en Castilla-La Mancha, suave en Castilla y León, ninguno en Andalucía `oficial` ni en Canarias sin campo; 1366 y 390 px).

**Riesgos.** Sin 00. Con los datos de hoy el aviso suave sale en 13 comunidades y el fuerte en 1, cuando P40 publique (permiso del propietario). aut03 y aut14 como `oficial` por organismo autonómico directo (SADEI, CREM): criterio a confirmar. Una regeneración de MANIFEST con una versión anterior de las herramientas perdería el campo y P40 pararía (fallo cerrado, a propósito).

### Tabla comunidad → procedencia → evidencia

| Comunidad | procedencia | Evidencia (ruta:línea) |
|---|---|---|
| aut01 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut01/202605/MANIFEST.json:37` (`fuentes.observatorio`: hauteskundea/sekzioa de nazioenbehatokia.eus); generador `herramientas/reagregacion_autonomicas.py:19`; `orchestracion/fuente_nazioenbehatokia.json:6` (`rol: secundaria`) |
| aut02 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut02/202602/MANIFEST.json:37` (`fuentes.observatorio`: hauteskundea/sekzioa de nazioenbehatokia.eus); generador `herramientas/reagregacion_autonomicas.py:19`; `orchestracion/fuente_nazioenbehatokia.json:6` (`rol: secundaria`) |
| aut03 | oficial | `datos/resultados/doble_vuelta_autonomicas/aut03/202305/MANIFEST.json:35` (`fuentes.fuente.url` = www.sadei.es · SADEI, instituto estadístico del Principado) |
| aut04 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut04/202305/MANIFEST.json:35` (`fuentes.observatorio`: hauteskundea/sekzioa de nazioenbehatokia.eus); generador `herramientas/reagregacion_autonomicas.py:19`; `orchestracion/fuente_nazioenbehatokia.json:6` (`rol: secundaria`) |
| aut05 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut05/202305/MANIFEST.json:35` (`fuentes.observatorio`: hauteskundea/sekzioa de nazioenbehatokia.eus); generador `herramientas/reagregacion_autonomicas.py:19`; `orchestracion/fuente_nazioenbehatokia.json:6` (`rol: secundaria`) |
| aut06 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut06/202305/MANIFEST.json:35` (`fuentes.observatorio`: hauteskundea/sekzioa de nazioenbehatokia.eus); generador `herramientas/reagregacion_autonomicas.py:19`; `orchestracion/fuente_nazioenbehatokia.json:6` (`rol: secundaria`) |
| aut07 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut07/202603/MANIFEST.json:37` (`fuentes.observatorio`: hauteskundea/sekzioa de nazioenbehatokia.eus); generador `herramientas/reagregacion_autonomicas.py:19`; `orchestracion/fuente_nazioenbehatokia.json:6` (`rol: secundaria`) |
| aut08 | archivo | `datos/resultados/doble_vuelta_autonomicas/aut08/202305/MANIFEST.json:69` (`tipo: copia_archivada`, `oficial: false`, Wayback 20261023040608, decisión del propietario 24-11, nota en `:61`) |
| aut09 | oficial (T-651) | `datos/resultados/doble_vuelta_autonomicas/aut09/202405/MANIFEST.json`: `fuentes.oficial` = `epc_2024.csv` de la Generalitat (https://www.gencat.cat/eleccions/resultatsparlament2024/descarregues/epc_2024.csv) con sha256 `511ed5cf4f7afa31063355614a7982e95943fe8fe67f707a3b4dbb810357a96a`, igual (byte a byte) al espejo declarado y a `expected_sha256` de la declaración; generador `herramientas/reagregacion_autonomicas_gencat.py`; cuadre exacto con el total oficial sin CERA (3 100 013), `tests/test_t651_cataluna_oficial.py` |
| aut10 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut10/202305/MANIFEST.json:37` (`fuentes.observatorio`: hauteskundea/sekzioa de nazioenbehatokia.eus); generador `herramientas/reagregacion_autonomicas.py:19`; `orchestracion/fuente_nazioenbehatokia.json:6` (`rol: secundaria`) |
| aut12 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut12/202402/MANIFEST.json:35` (`fuentes.observatorio`: hauteskundea/sekzioa de nazioenbehatokia.eus); generador `herramientas/reagregacion_autonomicas.py:19`; `orchestracion/fuente_nazioenbehatokia.json:6` (`rol: secundaria`) |
| aut13 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut13/202305/MANIFEST.json:35` (`fuentes.observatorio`: hauteskundea/sekzioa de nazioenbehatokia.eus); generador `herramientas/reagregacion_autonomicas.py:19`; `orchestracion/fuente_nazioenbehatokia.json:6` (`rol: secundaria`) |
| aut14 | oficial | `datos/resultados/doble_vuelta_autonomicas/aut14/202305/MANIFEST.json:20` (`fuentes.sec54.csv.url` = econet.carm.es · CREM, Centro Regional de Estadística de Murcia, Región de Murcia) |
| aut15 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut15/202305/MANIFEST.json:37` (`fuentes.observatorio`: hauteskundea/sekzioa de nazioenbehatokia.eus); generador `herramientas/reagregacion_autonomicas.py:19`; `orchestracion/fuente_nazioenbehatokia.json:6` (`rol: secundaria`) |
| aut16 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut16/202404/MANIFEST.json:37` (`fuentes.observatorio`: hauteskundea/sekzioa de nazioenbehatokia.eus); generador `herramientas/reagregacion_autonomicas.py:19`; `orchestracion/fuente_nazioenbehatokia.json:6` (`rol: secundaria`) |
| aut17 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut17/202305/MANIFEST.json:40` (`fuentes.observatorio`: hauteskundea/sekzioa de nazioenbehatokia.eus); generador `herramientas/reagregacion_autonomicas.py:19`; `orchestracion/fuente_nazioenbehatokia.json:6` (`rol: secundaria`) |

### Comprobación de aut12, aut09 y aut06 (pedida por el Planificador)

Pregunta: ¿de qué fichero salen de verdad los votos publicados? Respuesta: los CSV de `datos/resultados/doble_vuelta_autonomicas/<aut>/<AAAAMM>/` los escribe `herramientas/reagregacion_autonomicas.py` (esquema `ddd.reagregacion-autonomicas/1.0` en cada MANIFEST), que SOLO lee del Observatorio (`reagregacion_autonomicas.py` «descarga del Observatorio data/autonomikoak/sekzioa/… y hauteskundea/…»). Las declaraciones oficiales de `territorios/<aut>/config/elecciones/` rigen el paquete electoral de la 00, no estos CSV, y el propio MANIFEST dice `cuadre.oficial: «sin fuente oficial local: AVISO»` (no se contrastó con ningún fichero oficial). Siguen `secundaria`; no hay nada que regenerar.

| Comunidad | procedencia | Fichero del que salen los votos (MANIFEST:línea) | sha256 declarado |
|---|---|---|---|
| aut12 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut12/202402/MANIFEST.json:36` → `hauteskundea/12-202402.json` (nazioenbehatokia.eus) | `e6616886f5680491b33c366c2f2d1d54f0b42c96d5755e7b8e936de110f2bb07` |
| aut12 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut12/202402/MANIFEST.json:37` → `sekzioa/12-202402/15.json` (nazioenbehatokia.eus) | `5f846d58842efd379492a0a4f973d4bbdfd4d466bbca6a1e7bcc28b45aa936f1` |
| aut12 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut12/202402/MANIFEST.json:38` → `sekzioa/12-202402/27.json` (nazioenbehatokia.eus) | `1ecb6772f0932bd14bd94347a61d87e85583f135b8a1837760b7d384b1724e35` |
| aut12 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut12/202402/MANIFEST.json:39` → `sekzioa/12-202402/32.json` (nazioenbehatokia.eus) | `af0b1c009120906d6aed383e3ce6d987f6c6a24e3f8268368a1c1da02a7f0a56` |
| aut12 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut12/202402/MANIFEST.json:40` → `sekzioa/12-202402/36.json` (nazioenbehatokia.eus) | `eb26de9da27c201dc9ff5e4258d0f3f5e1fb3c56bcb4f78bfd7989c3a8f77f89` |
| aut09 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut09/202405/MANIFEST.json:36` → `hauteskundea/09-202405.json` (nazioenbehatokia.eus) | `7f811a27b74bdf33fae5d5bdc7afd1149b3ac6ea27c1f0dfe75246d75edf844c` |
| aut09 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut09/202405/MANIFEST.json:37` → `sekzioa/09-202405/08.json` (nazioenbehatokia.eus) | `f647de0aec4e77ebdbdbff92c7985952d8d7abfc47554db1abbf6e1881596811` |
| aut09 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut09/202405/MANIFEST.json:38` → `sekzioa/09-202405/17.json` (nazioenbehatokia.eus) | `3719882360c1f385fd5b20011126d6c0f0ee6b96d0f4c5c2102d7870bfbb5afe` |
| aut09 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut09/202405/MANIFEST.json:39` → `sekzioa/09-202405/25.json` (nazioenbehatokia.eus) | `27f2bb9227beddc5c30ce4bb40b00f18562d3a334b7078bc340a999a08f192e0` |
| aut09 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut09/202405/MANIFEST.json:40` → `sekzioa/09-202405/43.json` (nazioenbehatokia.eus) | `f876691805f3c9212a1aa2f8588432a1c87aa7d0b1292265cd6ba9663445d7b4` |
| aut06 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut06/202305/MANIFEST.json:36` → `hauteskundea/06-202305.json` (nazioenbehatokia.eus) | `2b5ea5d2e3ae2c43e3efd7dda2616966499e170a6fca5f14f80684ab743f5269` |
| aut06 | secundaria | `datos/resultados/doble_vuelta_autonomicas/aut06/202305/MANIFEST.json:37` → `sekzioa/06-202305/39.json` (nazioenbehatokia.eus) | `ebd0a2ec4f870fcc00b21d6834aa3fed5852ee22c272e98febddd8840bc2e03c` |


Actualización T-651: aut09 (Cataluña) pasa a `oficial` (primera tabla); las filas de aut09 de esta segunda tabla describen la comprobación previa. aut06 (Cantabria) sigue `secundaria`: el espejo declarado da 404 (ver `docs/registro/2026-12-02_t651-cantabria-cataluna-oficial.md`).
