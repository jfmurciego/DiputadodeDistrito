# Informe «sombra» de divergencias de reglas: Deslinde `evaluar` frente a `validar_ejecucion`

Generado por `motor/herramientas/informe_sombra_reglas.py` 1.0.0 (M-A4CERT-11). Mide y documenta; no cambia ningún criterio ni umbral, y no certifica la validez de ningún mapa: compara dos validadores sobre la misma entrada. Es una foto de los ficheros citados (con su sha256) y sus cifras NO se actualizan solas: `python motor/herramientas/informe_sombra_reglas.py --comprobar-foto <este fichero>` dice si el código que cita ya cambió; para rehacerla: `python motor/herramientas/informe_sombra_reglas.py --salida <fichero.md>`.

## 1. Qué se comparó

- Producción: `validar_ejecucion.main()` real, versión 1.4.0, sha256 `4ffc92eb1db8068b75f6f4f8222fb57e53311fea7d429a0ab6620f923eb0ad13`.
- Núcleo: `deslinde.reglas.evaluar` 1.2.0 (sha256 `02bc96bdae10e1b540c2d3e2438ae85cd7f9b5ed073fb20e9d19cffd5b0c091d`) con `modelo.py` 1.1.1 (sha256 `3017333df95ddd9156738447a5369e959c13da02eef7de42840604a57045e4e2`).
- Perfiles de `Criterio`:
  - `Criterio()`: tolerancia=metrica, max_mixtos=contrato, provincia_defecto=obligatoria, exencion_particion=todas
  - `compatibilidad_produccion()`: tolerancia=metrica, max_mixtos=fijo_1, provincia_defecto=no, exencion_particion=primera
- Territorios: el run más reciente de cada `autNN`/`nacNN` en `motor/datos/composicion/runs/` (sha256 contra `MANIFEST.json` y `MANIFEST_RUNS.json`) y el contrato de `motor/territorios/<id>/config/` cuyo `source_baseline` casa con la composición.
- Límites: la comparación es por CLASE de regla (qué reglas viola cada lado), no por distrito ni por recuento: si los dos lados violan la misma regla en distritos distintos, o en un número distinto de ellos, aquí no consta; contigüidad no comparada (ambos lados reciben el mismo grafo en cadena por distrito); R-NUCLEO no comparado (la composición no trae `ddd_closed_urban`); M06 no se ejecuta (su `population_floor` del resumen no entra: producción recalcula la exención sobre las secciones); en las islas la partición sale de `particiones_insulares_2025.json` por municipio y el municipio va sin sufijo de partición (un componente físico dentro de un municipio de otro, como el 35-C04 de aut05, 733 hab. según `partition_populations` de su contrato, queda en la partición del municipio: de ahí el R-CUOTA y R-POB-SUELO de aut05, que no son una divergencia).

## 2. Resultado

- Territorios evaluados: 69; no evaluables: 2.
- Con veredicto de producción PASS: 68; FAIL: 1; ERROR: 0.
- Discrepancias (una por perfil y regla): 0; sin explicar: 0.

Territorios con algún veredicto distinto de PASS (la composición versionada no cumple lo que declara el contrato vigente, o el dato derivado es aproximado; si los tres lados coinciden no es una divergencia de reglas):

- `aut05`: producción FAIL (R-CUOTA, R-MUN-MAX, R-POB-SUELO): distritos bajo límite poblacional=1; provincia 35-C03: distritos=6, esperados=5; provincia 35-C04: distritos=0, esperados=1; municipios con fragmentación inválida=1

## 3. Discrepancias por territorio

Ninguna: en los territorios evaluados producción y Deslinde (con los dos perfiles) dan las mismas clases de violación.

## 4. Cuántos territorios cambian de veredicto con cada opción de criterio (la condición con que D-44 quedó «provisional»)

Cada fila cambia SOLO esa decisión respecto de `Criterio()` y cuenta los territorios evaluados cuyo veredicto de Deslinde (PASS, FAIL o ERROR) cambia.

| Opción | Territorios que cambian |
|---|--:|
| `exencion_particion=alguna` | 0 |
| `exencion_particion=primera` | 0 |
| `max_mixtos=fijo_1` | 0 |
| `provincia_defecto=no` | 0 |
| `provincia_defecto=si` | 0 |
| `tolerancia=dura` | 15 |

## 5. Casos de control (planes escritos a mano; una divergencia por caso)

| Caso | Producción | `Criterio()` | `compatibilidad_produccion()` | Discrepancias |
|---|---|---|---|---|
| control-exencion-primera-frente-a-todas | PASS | FAIL (R-POB-SUELO) | PASS | Criterio(): R-POB-SUELO ← exencion_particion=alguna, exencion_particion=primera |
| control-max-mixed-2 | PASS | PASS | FAIL (R-MUN-MIXTOS) | compatibilidad_produccion(): R-MUN-MIXTOS ← max_mixtos=contrato |
| control-provincia-por-defecto | ERROR (ERROR-CONTRATO) | ERROR (ERROR-CONTRATO) | PASS | compatibilidad_produccion(): ERROR-CONTRATO ← provincia_defecto=obligatoria |
| control-baseline-del-contrato | FAIL (SOLO-PRODUCCION:baseline) | PASS | PASS | Criterio(): SOLO-PRODUCCION:baseline ← regla solo de producción; compatibilidad_produccion(): SOLO-PRODUCCION:baseline ← regla solo de producción |
| control-mismo-estado-otras-clases | FAIL (R-POB-SUELO) | FAIL (R-POB-SUELO) | FAIL (R-MUN-MIXTOS, R-POB-SUELO) | compatibilidad_produccion(): R-MUN-MIXTOS ← max_mixtos=contrato |

## 6. Territorios no evaluables

- `aut03`: la disciplina municipal se mide por `M04_PARTITION_UNIT`, que la composición versionada no trae.
- `aut11`: la disciplina municipal se mide por `M04_PARTITION_UNIT`, que la composición versionada no trae.

## 7. Entradas (composición versionada y contrato)

| Territorio | Secciones | K | Run | sha256 de la composición | Manifiesto | Producción | `Criterio()` | `compatibilidad_produccion()` | Contrato |
|---|--:|--:|---|---|---|---|---|---|---|
| aut01 | 6029 | 109 | 43736363274 | `bfd0ca2f59c74449…` | OK | PASS | PASS | PASS | contrato aut01_2025.yaml |
| aut02 | 1463 | 67 | 47557396352 | `2b07bc5cc1e92f45…` | OK | PASS | PASS | PASS | contrato aut02_2025.yaml |
| aut04 | 670 | 59 | 43734347063 | `4cb4cb117915b9aa…` | OK | PASS | PASS | PASS | contrato aut04_2025.yaml |
| aut05 | 1396 | 70 | 43733630946 | `d8d511bba3b49bd3…` | OK | FAIL (R-CUOTA, R-MUN-MAX, R-POB-SUELO) | FAIL (R-CUOTA, R-MUN-MAX, R-POB-SUELO) | FAIL (R-CUOTA, R-MUN-MAX, R-POB-SUELO) | contrato aut05_2025.yaml |
| aut06 | 460 | 35 | 43745191560 | `a6f03a3c55a5b68f…` | OK | PASS | PASS | PASS | contrato aut06_2025.yaml |
| aut07 | 3506 | 82 | 47557396352 | `0cc314720f12deca…` | OK | PASS | PASS | PASS | contrato aut07_2025.yaml |
| aut08 | 1954 | 33 | 49326090287 | `5938011ca9c6bec7…` | OK | PASS | PASS | PASS | contrato aut08_2025.yaml |
| aut09 | 5117 | 135 | 43748279920 | `511f82e6b9a8ad4c…` | OK | PASS | PASS | PASS | contrato aut09_2025.yaml |
| aut10 | 3503 | 99 | 43748866318 | `145af5b1a910db96…` | OK | PASS | PASS | PASS | contrato aut10_2025.yaml |
| aut12 | 2141 | 75 | 47557396352 | `e3a4ce5d18f6818c…` | OK | PASS | PASS | PASS | contrato aut12_2025.yaml |
| aut13 | 4479 | 135 | 43749008571 | `e829710e942f313b…` | OK | PASS | PASS | PASS | contrato aut13_2025.yaml |
| aut14 | 1223 | 45 | 49326090287 | `8dad1d04c7e71616…` | OK | PASS | PASS | PASS | contrato aut14_2025.yaml |
| aut15 | 578 | 50 | 43753347645 | `dd6882b5927ec0a6…` | OK | PASS | PASS | PASS | contrato aut15_2025.yaml |
| aut16 | 1713 | 75 | 43752121775 | `e5bb2f9a83d564ab…` | OK | PASS | PASS | PASS | contrato aut16_2025.yaml |
| aut17 | 343 | 33 | 47713023418 | `8188163fb702882c…` | OK | PASS | PASS | PASS | contrato aut17_2025.yaml |
| aut18 | 56 | 25 | 47598808416 | `7caceb283fc2a2f6…` | OK | PASS | PASS | PASS | contrato aut18_2025.yaml |
| aut19 | 44 | 25 | 47598808416 | `ff02305601017192…` | OK | PASS | PASS | PASS | contrato aut19_2025.yaml |
| nac01 | 240 | 3 | 46998529785 | `0b3212607a026124…` | OK | PASS | PASS | PASS | contrato nac01_2026.yaml |
| nac02 | 296 | 3 | 46998529785 | `28b56d43e165ff85…` | OK | PASS | PASS | PASS | contrato nac02_2026.yaml |
| nac03 | 1238 | 17 | 46998529785 | `b3cea1164d44c1b4…` | OK | PASS | PASS | PASS | contrato nac03_2026.yaml |
| nac04 | 469 | 6 | 46998529785 | `41c8a9d134458002…` | OK | PASS | PASS | PASS | contrato nac04_2026.yaml |
| nac05 | 308 | 1 | 46998529785 | `3ec73124d2968f4a…` | OK | PASS | PASS | PASS | contrato nac05_2026.yaml |
| nac06 | 553 | 6 | 46998529785 | `66696a4a35bc866d…` | OK | PASS | PASS | PASS | contrato nac06_2026.yaml |
| nac07 | 674 | 10 | 46998529785 | `0de05cbc2792967b…` | OK | PASS | PASS | PASS | contrato nac07_2026.yaml |
| nac08 | 3652 | 50 | 46941228328 | `96c0479ddb3e2083…` | OK | PASS | PASS | PASS | contrato nac08_2026.yaml |
| nac09 | 577 | 3 | 46998529785 | `18d6275159c948b8…` | OK | PASS | PASS | PASS | contrato nac09_2026.yaml |
| nac10 | 411 | 3 | 46998529785 | `00d59694d6198ef0…` | OK | PASS | PASS | PASS | contrato nac10_2026.yaml |
| nac11 | 923 | 11 | 46998529785 | `03708c255251998d…` | OK | PASS | PASS | PASS | contrato nac11_2026.yaml |
| nac12 | 447 | 5 | 47056274691 | `b493770213331330…` | OK | PASS | PASS | PASS | contrato nac12_2026.yaml |
| nac13 | 418 | 4 | 46998529785 | `81b8d2f5484699cd…` | OK | PASS | PASS | PASS | contrato nac13_2026.yaml |
| nac14 | 622 | 6 | 46998529785 | `51850e4fe06d7a14…` | OK | PASS | PASS | PASS | contrato nac14_2026.yaml |
| nac15 | 878 | 9 | 46998529785 | `06487dd1fba40cfe…` | OK | PASS | PASS | PASS | contrato nac15_2026.yaml |
| nac16 | 310 | 2 | 46998529785 | `584893ae734f4bcc…` | OK | PASS | PASS | PASS | contrato nac16_2026.yaml |
| nac17 | 536 | 7 | 47056274691 | `da976fbfdf8edda4…` | OK | PASS | PASS | PASS | contrato nac17_2026.yaml |
| nac18 | 674 | 8 | 47056274691 | `1e0b53c96f581901…` | OK | PASS | PASS | PASS | contrato nac18_2026.yaml |
| nac19 | 406 | 2 | 46998529785 | `c104f229b5c37159…` | OK | PASS | PASS | PASS | contrato nac19_2026.yaml |
| nac20 | 544 | 6 | 47056274691 | `4d56e587213f5d9f…` | OK | PASS | PASS | PASS | contrato nac20_2026.yaml |
| nac21 | 374 | 4 | 47056274691 | `8f9a625dff49c8ff…` | OK | PASS | PASS | PASS | contrato nac21_2026.yaml |
| nac22 | 287 | 2 | 47056274691 | `dee58daa6d2c1482…` | OK | PASS | PASS | PASS | contrato nac22_2026.yaml |
| nac23 | 498 | 5 | 47056274691 | `9012d81658839090…` | OK | PASS | PASS | PASS | contrato nac23_2026.yaml |
| nac24 | 444 | 4 | 47056274691 | `e78eb8b645a25629…` | OK | PASS | PASS | PASS | contrato nac24_2026.yaml |
| nac25 | 387 | 4 | 47233763337 | `95ecb34c4eafee4a…` | OK | PASS | PASS | PASS | contrato nac25_2026.yaml |
| nac26 | 343 | 3 | 47144745368 | `df3762528d51fd8e…` | OK | PASS | PASS | PASS | contrato nac26_2026.yaml |
| nac27 | 273 | 3 | 47056274691 | `0d823f78902b9b6d…` | OK | PASS | PASS | PASS | contrato nac27_2026.yaml |
| nac28 | 4518 | 59 | 47186701552 | `ccf3f9b5690df8ed…` | OK | PASS | PASS | PASS | contrato nac28_2026.yaml |
| nac29 | 1092 | 15 | 47186701552 | `153185d832e7cc01…` | OK | PASS | PASS | PASS | contrato nac29_2026.yaml |
| nac30 | 1224 | 13 | 47056274691 | `6d37ddd1a93f13dd…` | OK | PASS | PASS | PASS | contrato nac30_2026.yaml |
| nac31 | 582 | 6 | 47056274691 | `26c6fc6fda580d32…` | OK | PASS | PASS | PASS | contrato nac31_2026.yaml |
| nac32 | 256 | 3 | 47056274691 | `692d86aaaf683f03…` | OK | PASS | PASS | PASS | contrato nac32_2026.yaml |
| nac33 | 826 | 8 | 47056274691 | `6118e56d4fb4daf6…` | OK | PASS | PASS | PASS | contrato nac33_2026.yaml |
| nac34 | 273 | 1 | 47096278205 | `8933298aa9e7e81d…` | OK | PASS | PASS | PASS | contrato nac34_2026.yaml |
| nac35 | 723 | 10 | 47272988089 | `f6a3f38a88477037…` | OK | PASS | PASS | PASS | contrato nac35_2026.yaml |
| nac36 | 727 | 8 | 47096278205 | `4113ec4f3fb66137…` | OK | PASS | PASS | PASS | contrato nac36_2026.yaml |
| nac37 | 530 | 3 | 47096278205 | `d2703b0557a57002…` | OK | PASS | PASS | PASS | contrato nac37_2026.yaml |
| nac38 | 684 | 9 | 47096278205 | `88372bbfb1a6d81e…` | OK | PASS | PASS | PASS | contrato nac38_2026.yaml |
| nac39 | 458 | 5 | 47096278205 | `9124d5c4300af6ef…` | OK | PASS | PASS | PASS | contrato nac39_2026.yaml |
| nac40 | 276 | 1 | 47096278205 | `c9ec75ccafac64e6…` | OK | PASS | PASS | PASS | contrato nac40_2026.yaml |
| nac41 | 1377 | 16 | 47096278205 | `b74fbb8d1e24016c…` | OK | PASS | PASS | PASS | contrato nac41_2026.yaml |
| nac42 | 218 | 1 | 47096278205 | `fee74523af1da1ef…` | OK | PASS | PASS | PASS | contrato nac42_2026.yaml |
| nac43 | 568 | 7 | 47215912597 | `51404d0404ff6633…` | OK | PASS | PASS | PASS | contrato nac43_2026.yaml |
| nac44 | 284 | 1 | 47096278205 | `eb35db8ad9d4c1e5…` | OK | PASS | PASS | PASS | contrato nac44_2026.yaml |
| nac45 | 531 | 6 | 47259703909 | `42ca21f834ca825f…` | OK | PASS | PASS | PASS | contrato nac45_2026.yaml |
| nac46 | 1830 | 23 | 47144745368 | `5e79c2bea30bb423…` | OK | PASS | PASS | PASS | contrato nac46_2026.yaml |
| nac47 | 565 | 4 | 47233763337 | `6ed249af563cac94…` | OK | PASS | PASS | PASS | contrato nac47_2026.yaml |
| nac48 | 923 | 10 | 47144745368 | `bd9c8c08ee1f65cf…` | OK | PASS | PASS | PASS | contrato nac48_2026.yaml |
| nac49 | 315 | 1 | 47096278205 | `4a73d211c8f4cc82…` | OK | PASS | PASS | PASS | contrato nac49_2026.yaml |
| nac50 | 892 | 8 | 47096278205 | `3804fdd357fff13f…` | OK | PASS | PASS | PASS | contrato nac50_2026.yaml |
| nac51 | 56 | 1 | 47096278205 | `6b17372ce83a4748…` | OK | PASS | PASS | PASS | contrato nac51_2026.yaml |
| nac52 | 44 | 1 | 47096278205 | `16bfe955da847741…` | OK | PASS | PASS | PASS | contrato nac52_2026.yaml |
