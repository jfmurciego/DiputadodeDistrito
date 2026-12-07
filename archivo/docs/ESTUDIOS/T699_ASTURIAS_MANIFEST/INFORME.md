# T-699 — Por qué el MANIFEST de comunidad de Asturias (aut03) no cuadra con el tope

Análisis, sin cambios de código ni de workflows. Antecedente: T-645 (#1198).

## 1. Causa exacta

**El fichero de datos cuadra; lo que falla es la regla con la que T-645 derivó el MANIFEST de comunidad.**

| Cifra | Valor | De dónde sale |
|---|---|---|
| Total oficial de candidaturas (fila «ASTURIAS») | 527 500 | SADEI 190426 |
| Σ concejos (voto geolocalizable) | 520 466 | mismo fichero; es lo que entra en `aut03_partidos.csv` |
| «Residentes ausentes» (voto CERA, por circunscripción) | 7 034 = 1 397 + 4 296 + 1 341 | mismo fichero |
| Σ distritos tras el reparto | 520 466 (pérdida 0) | `202305/MANIFEST.json`, 45 distritos |
| Σ concejos + ausentes = total oficial | exacto, por cada uno de los 15 partidos | `adaptador_sadei_asturias_2023.py` (`cuadra_con_total_oficial`) |

El 0,013335 es 7 034 / 527 500 (= 7 034 / (520 466 + 7 034)): el peso del CERA sobre el total oficial **con** CERA. T-645 lo
comparó con el tope D-17 (0,005) y marcó `ok=false`.

Hay dos reglas distintas para el mismo concepto, y por eso no cuadra:

1. `reagregacion_autonomicas.cuadre_autonomico` (comunidades por sección) mide la fuente frente al total oficial **sin CERA**
   (`reagregacion_autonomicas_oficial.py:18`). Para Asturias eso da defecto 0.
2. `doble_vuelta_votos_aut.manifest_comunidad` (T-645, `ok = … and defecto <= TOPE_D17`) mide `fuera / (entrada + fuera)`: mete el
   CERA en el denominador y en el numerador. Cualquier comunidad cuyo CERA pese más del 0,5 % queda en falso, y Asturias tiene
   un 1,33 % (diáspora asturiana).

El MANIFEST por elección de Asturias (`202305/MANIFEST.json`) ya dice `cuadre.ok = true`: la contradicción está entre los dos
ficheros del mismo territorio. La causa **no es** que SADEI dé solo nivel municipio (como dice `docs/ESTADO.md`, tema 13): el
nivel municipio es solo `aproximado_en_distrito`, no afecta al cuadre; los 520 466 votos se reparten sin pérdida.

### La regla de T-645 no es general (medido con la propia función, hoy)

| Comunidad | Fuera de distritos | `manifest_comunidad` | `cuadre.ok` de la elección | Lectura |
|---|---|---|---|---|
| aut03 Asturias | 7 034 (1,3335 %) | **False** | true | CERA explícito y oficial, pero > 0,5 % |
| aut08 Castilla-La Mancha | 2 558 (0,24 %) | True | true | pasa solo por ser pequeño |
| aut14 Murcia | 691 269 (51,2 %) | **False** | true | la función suma como «fuera» también `votos_a_candidaturas` (673 996) y `otros_votos` (14 715), que no son CERA |
| aut18 Ceuta | 135 (0,40 %) | True | true | por poco |
| aut19 Melilla | 211 (0,72 %) | **False** | true | D-274 acepta su CERA derivado hasta el 2 %; esta función lo rechaza al 0,5 % |

Aut14 y aut19 no tienen MANIFEST de comunidad en `main`; si se generaran con la herramienta actual saldrían en falso. Asturias es
el primer caso visible, no el único.

## 2. Fuente oficial de cada dato

| Dato | Valor | Fichero con fuente y sha256 | Nota |
|---|---|---|---|
| Total oficial, CERA y votos por concejo | 527 500; 7 034; 520 466 | `fuentes/sadei_asturias_2023/190426_votos_2023.csv`, sha256 `197045e10fe0d2ada7170054371673340690d36846d85cb5b8b047226f248f06` (recalculado hoy, coincide con `adaptador_sadei_asturias_2023.SHA256`). Origen: SADEI, tabla PxWeb 190426, https://www.sadei.es/sadei/pxweb/es/01/19__04/190426.px/ (juntas electorales del Principado) | El CERA es explícito (filas «Residentes ausentes» por circunscripción), no derivado. El total coincide con `official_candidate_votes: 527500` y `expected_cera_candidate_votes: 7034` de `territorios/aut03/config/elecciones/asturias_jgpa_2023_vigente.yaml` (esa declaración cita sus URL pero no lleva sha256) |
| Escaños | 45 (5 oriental, 34 central, 6 occidental) | misma tabla SADEI, columnas «Escaños TOTAL»; K=45 en `configuracion/politica_generacion_territorial_2025.yaml` (`k_source: norma`) | No hay en el repo el texto del Estatuto de Autonomía que fija la Junta General; la norma de K está citada, no archivada con sha256. Propuesta: BOE del Estatuto (LO 7/1981) con `curl https://www.boe.es/diario_boe/xml.php?id=BOE-A-…` y sha256, como `fuentes/estatutos_asambleas/` |
| Población | 1 013 529 (Asturias, 1-1-2025) | `configuracion/poblacion_oficial_provincias_2025-01-01.csv` (sha256 `ae2d0855b83d371c00900ff16fec55f866f4b2fc25fac4109ab136b9cd07b02f`); cabecera: RD 1117/2025, BOE-A-2025-25362, sha256 del XML `c557f393…ae3d69` | No interviene en el desajuste |
| Tope | 0,005 (D-17); 0,02 (D-274, solo CERA derivado) | D-17 y D-274 en `docs/PLAN.md` (líneas 904 y 415); constante `TOPE_D17` en `herramientas/doble_vuelta_votos_aut.py` | D-17 nació para desajustes de códigos de sección (T-72), no para el CERA |

**Falta** un fichero oficial con el censo y los votantes del CERA de Asturias 2023: SADEI 190426 solo da votos a candidaturas. Sin
él no puede aplicarse la condición 3 de D-274 (participación del CERA menor que la de las mesas) a Asturias. No la exige esta
propuesta (ver §3). Si el propietario la quisiera, habría que sacarla de la tabla de participación de SADEI para 2023 (número de
tabla por localizar en su catálogo PxWeb) o del acta de la Junta Electoral. No se ha buscado en la red: este informe solo usa
ficheros del repositorio.

## 3. Propuesta general (cualquier comunidad)

**Regla.** Una elección autonómica *cuadra* si todo voto oficial está en un distrito, declarado como perdido, o declarado como
voto fuera de distritos de un tipo cerrado (CERA/ausentes) con su fuente; y el tope D-17 se mide sobre lo geolocalizable, no sobre
el total con CERA.

Condiciones (todas):
1. Σ distritos + perdidos = Σ fuente, exacto, por partido.
2. Σ fuente + CERA = total oficial, exacto, por partido, con el fichero oficial y su sha256 en el MANIFEST.
3. `fuera_de_distritos` solo admite CERA/ausentes (esquema cerrado: sin `votos_a_candidaturas` ni `otros_votos`). El CERA es oficial
   (explícito en la fuente) o derivado; el derivado sigue D-274 sin cambios.
4. CERA / total oficial ≤ 2 % para ambos orígenes (el tope de D-274, hoy solo para el derivado).
5. El defecto D-17 (≤ 0,5 %) se mide sobre el total oficial sin CERA, como `cuadre_autonomico`.
6. Un solo código calcula `ok`: el MANIFEST de comunidad copia el de la elección y no lo recalcula con otra fórmula.

**Criterio de aceptación verificable.**
- Test parametrizado sobre las comunidades con voto fuera de distritos (aut03, aut08, aut14, aut18, aut19): el `ok` del MANIFEST de
  comunidad coincide con el `cuadre.ok` de su elección.
- Valores esperados literales tomados del fichero oficial, no recalculados: aut03 → `ok=true`, defecto 0, CERA 7 034 (1,3335 %),
  total oficial 527 500 (sha256 `197045e1…`).
- Casos negativos: CERA del 2,5 % → false; Σ fuente + CERA ≠ total oficial en un solo voto de un partido → false; defecto sobre
  lo geolocalizable de 0,6 % → false; clave distinta de CERA/ausentes en `fuera_de_distritos` → false.
- Tras el cambio, `manifest_comunidad` sobre las cinco comunidades da `ok=true` y el tema 13 de `docs/ESTADO.md` pasa Asturias a verde.

**Qué requiere decisión del propietario.** La regla cambia lo que significa el tope D-17 para el CERA (y extiende a las cifras
oficiales el 2 % de D-274). No lo he tocado: la política exige decisión para cambiar topes. Si se rechaza, la alternativa es
dejar Asturias en 🟡 y corregir solo `docs/ESTADO.md` (la causa no es «SADEI solo municipio»).

**Alcance de la implementación (si se aprueba).** `doble_vuelta_votos_aut.py` (`manifest_comunidad`, esquema de `fuera_de_distritos`),
su test y los MANIFEST de comunidad de aut03, aut14 y aut19. No toca motor, p10, p20, p30 ni p00-cadena; no invalida huellas.
