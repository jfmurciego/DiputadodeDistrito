## 2026-12-02 — T-676 — Ceuta (aut18) y Melilla (aut19) en el calendario autonómico, con los votos oficiales de su Asamblea 2023

**Criterios (D-216).** *Hoy:* el calendario tenía 17 comunidades; Ceuta y Melilla no tenían fuente de votos. *Por qué:* su Asamblea se elige el día de las elecciones locales (Estatutos, LO 1/1995 y LO 2/1995, arts. 7.1, 8.1 y 8.3; texto del BOE con sha256 en `fuentes/estatutos_asambleas/`), y el propietario subió el fichero oficial por mesa de Interior (`04202305_MESA.zip`, sha256 `20dac696…0de3`, 8.503.878 bytes, release `fuente-infoelectoral-municipales-202305`). *Qué recibe:* 19 comunidades en el calendario y votos por sección y distrito de aut18 y aut19 con `procedencia: oficial` (D-259). *Si no:* siguen fuera de la doble vuelta autonómica. *Aceptación:* test de 19 comunidades, test del cuadre D-17 con totales oficiales literales, procedencia con sha256.

**Cambio.**
- `herramientas/adaptador_infoelectoral_asambleas_2023.py` 1.0.0 (nuevo): recorta del ZIP (verificado por sha256) las filas de las comunidades 18 y 19 de los ficheros 03, 07, 08, 09 y 10 (`fuentes/infoelectoral_asambleas_2023/`, con `ORIGEN.json`) y construye `datos/resultados/doble_vuelta_autonomicas/aut18|aut19/202305/` con `doble_vuelta_votos_aut.construir` (nivel sección, sobre las composiciones de los runs M08 vigentes 43755466122 y 43755885850).
- `herramientas/calendario_autonomicas.py` 1.1.0 → 1.2.0: `ASAMBLEAS` sustituye a `SIN_PARLAMENTO`; una fila por Asamblea (2023-05-28, la vigente), huella = texto del BOE ; ZIP de Interior. `configuracion/calendario_autonomicas.csv`: 79 → 81 filas.
- `herramientas/publicar_doble_vuelta.py` 1.6.0 → 1.7.0: falla cerrado (`CUADRE_NO_OK`) si el MANIFEST de una comunidad no trae `cuadre.ok` (o `cuadre.exacto`) verdadero; defensa propia de la publicación, que hasta ahora dependía de que P75 saltara la comunidad.
- `herramientas/p75_doble_vuelta_r2.py` 1.3.0 → 1.3.1: solo el texto del motivo de `NO_APLICA` de aut18 y aut19: «excluida a propósito hasta T-682 (P75 por comunidad)».
- Tests: `test_calendario_autonomicas` 1.1.0 (17 → 19), `test_t676_asambleas_ceuta_melilla` 1.0.0 (nuevo), `test_t427_publicar_aut` 1.2.0 (cuadre roto no se publica), `test_t427_p75_aut` 1.0.1 (aut19 no sale OK con cuadre roto), `test_t646_oficial_aut` 1.2.0 (aut18 y aut19 en la tabla). `test_t443_rutas_r2` y `test_medir_historico_autonomico` no llevan cabecera VERSIÓN (no son ficheros versionados; `GovernanceHeaders` pasa): Ceuta y Melilla ya tienen ruta de mapa, y la medida cuenta 77 elecciones en alcance.
- Filtro de la fuente: por código de **comunidad** 18 y 19 (posiciones 10-11 de los ficheros), no por código INE de municipio. Todas esas filas son de la provincia 51 o 52, municipio **001** (51001 Ceuta, 52001 Melilla; no 51019/52019), sin otro municipio ni mesa CERA (código 999); comprobado por el adaptador, que para si encuentra una sección con sufijo.

**Cuadre D-17 (TOPE_D17 0,005) con CERA derivado (decisión del Planificador, con el informe de T-681).** El total oficial de la comunidad (fichero 08, contrastado con el 07) menos la suma de mesas (09/10) es el CERA derivado: en municipales los ficheros de mesas no incluyen el CERA (`FICHEROS.doc` de Interior, guardado en `fuentes/infoelectoral_asambleas_2023/`, sha256 `b441f5f5…2d37a5`). No es una cifra oficial de CERA; el MANIFEST la declara derivada.

| | total oficial | suma de mesas | CERA derivado: votos / blancos / nulos / votantes | censo derivado | participación derivada (mesas) | bruto | `cuadre.ok` |
|---|---|---|---|---|---|---|---|
| aut18 Ceuta | 33.888 | 33.753 | 135 / 1 / 18 / 154 | 2.959 | 5,2 % (57,2 %) | 0,398 % | verdadero |
| aut19 Melilla | 29.359 | 29.148 | 211 / 2 / 17 / 230 | 5.940 | 3,9 % (54,4 %) | 0,719 % | verdadero |

La derivación vale solo si es coherente (nada negativo, censo de escrutinio de más y participación menor que la de las mesas); si no, `cuadre.ok` es falso. Sin la derivación, Melilla (0,719 %) no cumpliría D-17. El test lee los ficheros 07, 08 y 09 con un lector propio y compara con el MANIFEST.

**Web (D-270).** No cambia la web ni la publicación: `procedencia: oficial` ya es un caso cubierto por el test Playwright de T-649 (sin aviso). Ninguna dependencia externa ni paso manual pendiente: los recortes y el texto del BOE están en el repositorio y los tests no descargan nada.

**No cambia** la lógica de P75 (`NO_APLICA` de aut18 y aut19 sigue hasta que T-682 haga la P75 por comunidad), la regeneración de mapas, el catálogo territorial ni T-598b. Sin 00. Efectos en huellas: ninguno.

**Riesgos.** (1) El CERA es derivado, no una cifra oficial: si Interior publicara la cifra real de CERA de Ceuta o Melilla y difiriera, habría que rehacer el cuadre. (2) Para que la doble vuelta use estos votos, un cambio posterior debe retirar aut18 y aut19 de `NO_APLICA` en `p75_doble_vuelta_r2.py`.
