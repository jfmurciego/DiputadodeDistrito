## 2026-12-02 — T-676 — Ceuta (aut18) y Melilla (aut19) en el calendario autonómico, con los votos oficiales de su Asamblea 2023

**Criterios (D-216).** *Hoy:* el calendario tenía 17 comunidades; Ceuta y Melilla no tenían fuente de votos. *Por qué:* su Asamblea se elige el día de las elecciones locales (Estatutos, LO 1/1995 y LO 2/1995, arts. 7.1, 8.1 y 8.3; texto del BOE con sha256 en `fuentes/estatutos_asambleas/`), y el propietario subió el fichero oficial por mesa de Interior (`04202305_MESA.zip`, sha256 `20dac696…0de3`, 8.503.878 bytes, release `fuente-infoelectoral-municipales-202305`). *Qué recibe:* 19 comunidades en el calendario y votos por sección y distrito de aut18 y aut19 con `procedencia: oficial` (D-259). *Si no:* siguen fuera de la doble vuelta autonómica. *Aceptación:* test de 19 comunidades, test del cuadre D-17 con totales oficiales literales, procedencia con sha256.

**Cambio.**
- `herramientas/adaptador_infoelectoral_asambleas_2023.py` 1.0.0 (nuevo): recorta del ZIP (verificado por sha256) las filas de las comunidades 18 y 19 de los ficheros 03, 07, 08, 09 y 10 (`fuentes/infoelectoral_asambleas_2023/`, con `ORIGEN.json`) y construye `datos/resultados/doble_vuelta_autonomicas/aut18|aut19/202305/` con `doble_vuelta_votos_aut.construir` (nivel sección, sobre las composiciones de los runs M08 vigentes 43755466122 y 43755885850).
- `herramientas/calendario_autonomicas.py` 1.1.0 → 1.2.0: `ASAMBLEAS` sustituye a `SIN_PARLAMENTO`; una fila por Asamblea (2023-05-28, la vigente), huella = texto del BOE ; ZIP de Interior. `configuracion/calendario_autonomicas.csv`: 79 → 81 filas.
- Tests: `test_calendario_autonomicas` 1.1.0 (17 → 19), `test_t676_asambleas_ceuta_melilla` 1.0.0 (nuevo), `test_t443_rutas_r2` (Ceuta y Melilla ya tienen ruta de mapa).

**Cuadre D-17 (TOPE_D17 0,005): el total oficial de la comunidad (fichero 08, contrastado con el 07) frente a la suma de mesas (09/10).**

| | total oficial | suma de mesas | sin mesa en el fichero | defecto | D-17 |
|---|---|---|---|---|---|
| aut18 Ceuta | 33.888 | 33.753 | 135 | 0,398 % | dentro |
| aut19 Melilla | 29.359 | 29.148 | 211 | 0,719 % | **fuera** |

Melilla no cuadra con D-17: el total oficial trae 211 votos que el fichero por mesa no desglosa (el censo de escrutinio oficial también excede al de mesas en 5.940; en Ceuta, 2.959). Es probable que sean voto CERA, pero el fichero no lo dice y no se ha asumido. Su MANIFEST lleva `cuadre.ok: false` con el motivo; no se reparten esos votos.

**Web (D-270).** No cambia la web ni la publicación: `procedencia: oficial` ya es un caso cubierto por el test Playwright de T-649 (sin aviso). Ninguna dependencia externa ni paso manual pendiente: los recortes y el texto del BOE están en el repositorio y los tests no descargan nada.

**No toca** P75 (`NO_APLICA` de aut18 y aut19 sigue: con aut19 en `CUADRE_NO_OK` la 75 fallaría entera), la regeneración de mapas, el catálogo territorial ni T-598b. Sin 00. Efectos en huellas: ninguno.

**Riesgos.** (1) Aut19 no cumple el criterio de aceptación «cuadre dentro de D-17»; hace falta decisión del propietario (excluir el CERA con evidencia, o dejar aut19 fuera). (2) Para que la doble vuelta use estos votos, un cambio posterior debe retirar aut18 y aut19 de `NO_APLICA` en `p75_doble_vuelta_r2.py`.
