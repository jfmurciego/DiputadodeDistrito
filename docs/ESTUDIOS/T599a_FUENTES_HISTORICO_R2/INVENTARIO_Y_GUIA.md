# T-599a · Fuentes del histórico por época que faltan en R2, guía de subida y estado de T-393 y P43

VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ANTERIOR: ninguna (fichero nuevo) · ESTADO: informe (solo documentación; D-262, orden del Planificador)

Todo sale de ficheros de `origin/main` (f7249e67): `orchestracion/fuentes_r2.json`, `configuracion/historico_epoca/*`,
`docs/ESTUDIOS/T357_PADRON_SECCION_2011_2020/`, `docs/ESTUDIOS/T399_2011_SIN_POBLACION/`, los diseños de T-393 y T-395 y
`docs/PLAN.md`. Ningún sha256 es de memoria.

## 0. Límite de esta medición: R2 no se ha podido leer

Esta sesión no tiene `aws` ni `R2_ACCOUNT_ID` (solo claves de acceso sin la dirección de la cuenta), así que **no se ha comprobado
qué hay de verdad en R2**. El inventario es el del índice del repositorio, y ese índice se quedó atrás: T-356 subió
632 de 642 piezas el 16-11 y el campo `estado` de las 625 del Observatorio y de los seccionados sigue diciendo
«pendiente de subir». Por eso la lista de §1 es lo que **el repositorio dice que falta**; la lista exacta de lo que falta en R2
la da, sin tocar nada, el paso 3 de la guía (§2): `-Reanudar` con `-SoloBajar` no sube, y el reanudar normal salta lo que ya está.

## 1. Inventario de piezas

### 1.1 Las que exige un contrato de época (bloquean T-599)

| # | Pieza | Para qué elección | URL oficial | sha256 (del repositorio) | Bytes | Por qué falta |
|---|---|---|---|---|---|---|
| 1 | `seccionado_2012.zip` | 2011-11 | https://www.ine.es/prodyser/cartografia/seccionado_2012.zip | `772ad76b84e1b3bb9293a5595d2ccafa06f21a3a58ccc96a9ec5dadd99e46c4a` | 63.966.805 | Índice: «pendiente de subir (T-356)»; clave prevista `arc-e/fuentes/ine/seccionado_2012_772ad76b84e1.zip` |
| 2 | `seccionado_2015.zip` | 2015-12 | https://www.ine.es/prodyser/cartografia/seccionado_2015.zip | `50dda58ed4afb57c7f1f38e6b6b8150768efaa225bfc3a523b9c210a2a218c03` | 63.901.341 | ídem |
| 3 | `seccionado_2016.zip` | 2016-06 | https://www.ine.es/prodyser/cartografia/seccionado_2016.zip | `3410af763bfe58d1b0f9c0d0038cbdd6417e0f3f6d0fce6a3e70bef64c84b3e1` | 64.043.263 | ídem |
| 4 | `seccionado_2019.zip` | 2019-04 | https://www.ine.es/prodyser/cartografia/seccionado_2019.zip | `656119dadadb57ef3fa9d20a8ba33399fe606e553c9fef3fc338786e52fae967` | 72.059.641 | ídem |
| 5 | `seccionado_2020.zip` | 2019-11 | https://www.ine.es/prodyser/cartografia/seccionado_2020.zip | `07544bb49256e9e9f290b6f459a0a833e69c97900eb840c3f5bbe863914ede6e` | 65.901.199 | ídem |
| 6 | `30832.csv` (Atlas de Renta, tabla 30832) | población 2015-12 a 2019-11 | https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/30832.csv | `37716cba8cda50a492f52e2bae91a1c543bafb4263110e5aa5da18107ef68311` | 445.592.835 | Índice: «pendiente de subir (T-356)»; es el único de ~445 MB, la subida se corta con facilidad |
| 7 | `indicadores_seccion_censal_csv.zip` (Censo 2011 por sección) | población 2011-11 | https://www.ine.es/censos2011_datos/indicadores_seccion_censal_csv.zip | `305a19f11b87d4e13d2ea4267774b9b0e3a69a3b7b1ff8e483aad90867628fe7` | 4.575.186 | ídem |
| 8 | `cartografia_censo2011_nacional.zip` | 2011-11 (donante de las secciones, `contrato_2011_11.json`) | https://www.ine.es/censos2011_datos/cartografia_censo2011_nacional.zip | `d0151e0cc126695933bc30a922c803ab09af03fdfb622238b22f769c7a883acc` | 64.103.930 | **No está ni en el índice ni en el script de T-356**: nadie la ha puesto nunca en la lista de subida |
| 9 | `1mun00.csv` (total municipal del Censo 2011) | 2011-11 (ajuste municipal, D-185) | https://www.ine.es/jaxi/files/_px/es/csv_bdsc/t20/e244/avance/p02/l0/1mun00.csv_bdsc?nocab=1 | `ad95479c07ce4ae37ed03732025d7039b1338f43ead181bb2c450fcac64f8267` | 105.319.154 | Índice: pendiente; clave `fuentes/ine/2011/1mun00.csv`; se sube con P10 «Espejo de fuente oficial» (territorio `ine-censo2011-1mun00`, T-448), no con el script |
| 10 | `caj_esp_072023.zip` (callejero) | referencia 2025 (T-605) | https://www.ine.es/prodyser/callejero/caj_esp/caj_esp_072023.zip | `1f17e473ae5b0e16f8c4eb8ed3205a1a5cebde1d9cacf00d4efccae118c5bda3` | 42.701.280 | Índice: «pendiente de subir» con `herramientas/fuente_r2.py subir` y credenciales; no es del histórico, se lista por estar en el mismo estado |

Bytes de las filas 1-8: tabla de `T357_PADRON_SECCION_2011_2020/INFORME.md` (medidos en la nube el 15-11, sin contraste externo);
9 y 10: índice. Los tres seccionados 2023, 2024 y 2025 y `65034.csv.zip` sí constan como subidos (sin «pendiente»).

**Total: 8 piezas que exige el histórico (1-8), 10 con las dos sueltas (9-10).** Si las ya subidas el 16-11 incluyen alguna de 1-7,
serán menos; solo R2 lo dice (§0).

### 1.2 Las del lote de T-356 con estado «pendiente» que no bloquean

- **Observatorio, 625 piezas JSON** (`arc-e/fuentes/nazioenbehatokia/<ruta>_<sha12>.json`, huellas en
  `orchestracion/fuente_nazioenbehatokia.json`, URL base `https://nazioenbehatokia.eus/data/<AAAAMM>/sekzioa/<NN>.json`): son los
  votos por sección de las cinco elecciones. T-356 y el PLAN dicen que 632 de 642 piezas (INE + Observatorio) estaban subidas el 16-11
  y «faltan 10»: **no consta cuáles**, el reanudar del script las encuentra solo. Licencia en el índice: «sin acreditar» (no hay
  licencia en el repositorio; el proveedor no ha respondido en ningún fichero).
- **Seccionados 2010, 2011, 2013, 2014, 2017, 2018, 2021, 2022, 2026** (9, sha256 `null`): ningún contrato los usa. No bloquean.
  Con `null` el sistema falla cerrado y no los usa; el script los mide al bajarlos y habría que anotar su sha256 después.

## 2. Guía de subida para el propietario (Windows, PowerShell 5.1)

Lo que hace falta: el ordenador de siempre con `C:\ddd`, `aws` configurado con las credenciales de R2 y conexión. No se pega
ninguna clave en el chat.

1. **Bajar el script.** Del repositorio, `herramientas/espejo_ine_observatorio_r2.ps1` (versión de `main`); se guarda en `C:\ddd`.
   El script lleva solo ASCII: no abrirlo y guardarlo con un editor que le cambie la codificación.
2. **Probar con una pieza, sin subir:**
   `.\espejo_ine_observatorio_r2.ps1 -Limite 1 -SoloBajar`. Debe terminar en verde y dejar un fichero en `C:\ddd`.
3. **Ver qué falta de verdad (sin tocar R2):** el script, con `-SoloBajar`, no sube. Para saber qué hay ya en R2 se arranca el lote real
   y se mira el mensaje inicial «Reanudando: N piezas ya en R2»: el resto es lo que sube.
4. **Subir lo que falta:** `.\espejo_ine_observatorio_r2.ps1 -Grupo ine` (los seccionados), luego `-Grupo padron`
   (30832 y Censo 2011, ~445 MB: si se corta, se repite el mismo comando, reanuda por bloques) y por último `-Grupo observatorio`.
   Cada pieza se baja, se comprueba (no es HTML, el ZIP abre, el sha256 coincide con el de §1 cuando consta) y se sube con su sha256.
   Si el sha256 bajado no coincide con el del repositorio, **la pieza falla y no se sube**: no es un error del ordenador, es que el INE
   cambió el fichero; se avisa al Coordinador con el JSON de resultado.
5. **Pegar el resultado.** Al acabar, se pega al Coordinador el contenido de `espejo_ine_observatorio_r2_resultado.json`
   (lleva `resumen` y `fallidas`). Con eso un implementador actualiza `fuentes_r2.json` (sha256 y bytes de los seccionados sin medir y
   el `estado`).
6. **La pieza 8 (cartografía del Censo 2011):** no está en el script. Se baja del enlace de §1, se mide con
   `Get-FileHash -Algorithm SHA256 .\cartografia_censo2011_nacional.zip` y **debe dar** `d0151e0c…883acc`; si coincide, se
   avisa al Coordinador (hace falta una tarea para darla de alta en el índice y en el script). No se sube a mano a una clave inventada.
7. **Piezas 9 y 10:** no se suben con el script. La 9 la sube el Operador con P10 «Espejo de fuente oficial»
   (`ine-censo2011-1mun00`) con frase del propietario; la 10 con `fuente_r2.py subir caj_esp_072023.zip <fichero>`.

Qué no hay que hacer: subir a otra clave, subir ficheros con otro sha256, o ejecutar el script con el trabajo en una carpeta
sincronizada (OneDrive) que lo bloquee.

## 3. Estado de los diseños T-393 y P43

Estado en `PLAN.md`: T-393 y T-395 «HECHA (diseño)»; la implementación está detrás de T-377 (**HECHA**, #880) y se recoge en T-599.

### T-393 (`docs/ESTUDIOS/T393_HISTORICO_IDS/DISENO_HISTORICO_IDS.md` 1.0.0, #873)

- **Hecho:** diseño de ids propios `<t>_hAAAA_MM`, 260 filas del catálogo generadas de los contratos, `contract_path` al vuelo,
  qué cuenta como producto del histórico. Los contratos por elección existen en `configuracion/historico_epoca/` (cinco).
  D-152 (propietario) lo aprueba.
- **Falta (medido en `main`):** `ddd_core/territorio_ids.py` no conoce el sufijo `_h`; no existe
  `herramientas/catalogo_historico_epoca.py`; no hay filas del histórico en el catálogo; los tests del diseño (§6) no existen.
- **Decide el propietario:** nada nuevo. Quedan «secciones con población sin geometría» (T-365 §5.1) y los 46 municipios con aviso
  (T-364), que bloquean provincias concretas, no el diseño.

### P43 (`docs/ESTUDIOS/T395_P43_HISTORICO/DISENO_P43_HISTORICO.md` 1.5.0, #875)

- **Hecho:** diseño con kinds propios `historico_m06`/`historico_m08` (Planificador, 17-11), P43 como opción «Histórico» de P40,
  decisiones D-154 del propietario (verdes y ámbar con aviso, rojas nunca; primera entrega solo en visor y catálogo de
  procedencia; etiqueta «distritos de <fecha>, con datos de esa época»). El documento dice «sin preguntas abiertas».
  Revisado por revisor independiente.
- **Falta (medido):** `p40-publicacion.yml` no tiene modo histórico (0 apariciones); ni el registro de kinds propios, ni `historico_m06`
  en ningún `.py` o `.yml`. La implementación del §6 y §8 (cuatro PR con turno exclusivo en P40, `no-automerge`) no ha empezado, y
  la prueba real (P40 «Histórico» con `simular` y después sin simular) requiere frase del propietario en el chat del Operador (D-52).
- **Aparte, ya hecho (T-644, D-254):** el visor v4 pinta las cinco generales anteriores a 2023 desde `rotacion.json`
  (ganador por distrito actual); es otra cosa que P43 (que publica el mapa propio de cada época). No lo sustituye.
- **Decide el propietario:** solo la frase D-52 para la prueba real y para publicar; y, por D-216, aprobar los criterios de T-599
  antes de implementar (qué pasa hoy: el histórico se ve sobre los distritos de 2023; por qué: D-125; qué recibe; qué pasa si no;
  criterio: las cinco elecciones publicadas con su etiqueta de época).

### Dependencia común

T-599 también incluye reanudar 2011-11 (T-399, PR #883 con D-158 y D-161) y necesita las piezas 1-8 de §1 en R2 antes de
cualquier ejecución del histórico desde la nube.
