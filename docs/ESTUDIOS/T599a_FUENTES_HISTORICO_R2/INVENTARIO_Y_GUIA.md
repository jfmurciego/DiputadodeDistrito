# T-599a · Fuentes del histórico por época que faltan en R2, guía de subida y estado de T-393 y P43

VERSIÓN: 1.0.1 · FECHA: 2026-12-02 · ANTERIOR: legacy/docs/T599a_INVENTARIO_Y_GUIA_v1.0.0.md · ESTADO: informe (solo documentación; D-262, orden del Planificador)
CAMBIOS 1.0.1: paso 4 de §2: desde #1214 (T-664) el script sube también la cartografía del Censo 2011.

Todo sale de ficheros de `origin/main` (f7249e67): `orchestracion/fuentes_r2.json`, `configuracion/historico_epoca/*`,
`docs/ESTUDIOS/T357_PADRON_SECCION_2011_2020/`, `docs/ESTUDIOS/T399_2011_SIN_POBLACION/`, los diseños de T-393 y T-395 y
`docs/PLAN.md`. Ningún sha256 es de memoria.

## 0. Cómo se ha medido

Desde la sesión de implementación R2 no se puede leer (sin `aws` ni `R2_ACCOUNT_ID`). El Operador listó R2 (P70 P74, run 46858707193) y
comunicó el resultado al Coordinador el 02-12: **de las 10 piezas, 8 ya están en R2**; el estado «pendiente de subir» de
`orchestracion/fuentes_r2.json` está desfasado. Faltan solo **dos: el Censo 2011 por sección y su cartografía.**

## 1. Inventario de piezas

### 1.1 Faltan en R2 (lo único que sube el propietario)

| # | Pieza | Para qué | URL oficial | sha256 (del repositorio) | Bytes | Por qué falta |
|---|---|---|---|---|---|---|
| 1 | `indicadores_seccion_censal_csv.zip` (Censo 2011, indicadores por sección) | población 2011-11 | https://www.ine.es/censos2011_datos/indicadores_seccion_censal_csv.zip | `305a19f11b87d4e13d2ea4267774b9b0e3a69a3b7b1ff8e483aad90867628fe7` | 4.575.186 | Índice: «pendiente de subir (T-356)»; no aparece en el listado de R2 del Operador |
| 2 | `cartografia_censo2011_nacional.zip` | 2011-11 (donante de secciones, `contrato_2011_11.json`) | https://www.ine.es/censos2011_datos/cartografia_censo2011_nacional.zip | `d0151e0cc126695933bc30a922c803ab09af03fdfb622238b22f769c7a883acc` | 64.103.930 | No está ni en el índice ni en el script de T-356: nunca se puso en la lista de subida |

Bytes de T-357 (`INFORME.md`, medidos en la nube el 15-11, sin contraste externo).

**¿Sirve `1mun00` en lugar del Censo por sección?** No. `1mun00` es otra tabla del Censo 2011: población por **municipio**, sexo y edad
(`total_municipal_censo_2011.json`, D-185), usada para el ajuste municipal. No trae secciones ni geometría, así que no sustituye ni a la
tabla de indicadores por sección (1) ni a la cartografía (2). Las dos siguen haciendo falta.

### 1.2 Ya están en R2 (confirmado por el Operador, run 46858707193)

| Pieza | Clave en R2 | sha256 del repositorio |
|---|---|---|
| `seccionado_2012.zip` (2011-11) | `arc-e/fuentes/ine/seccionado_2012_772ad76b84e1.zip` | `772ad76b84e1b3bb9293a5595d2ccafa06f21a3a58ccc96a9ec5dadd99e46c4a` |
| `seccionado_2015.zip` (2015-12) | `arc-e/fuentes/ine/seccionado_2015_50dda58ed4af.zip` | `50dda58ed4afb57c7f1f38e6b6b8150768efaa225bfc3a523b9c210a2a218c03` |
| `seccionado_2016.zip` (2016-06) | `arc-e/fuentes/ine/seccionado_2016_3410af763bfe.zip` | `3410af763bfe58d1b0f9c0d0038cbdd6417e0f3f6d0fce6a3e70bef64c84b3e1` |
| `seccionado_2019.zip` (2019-04) | `arc-e/fuentes/ine/seccionado_2019_656119dadadb.zip` | `656119dadadb57ef3fa9d20a8ba33399fe606e553c9fef3fc338786e52fae967` |
| `seccionado_2020.zip` (2019-11) | `arc-e/fuentes/ine/seccionado_2020_07544bb49256.zip` | `07544bb49256e9e9f290b6f459a0a833e69c97900eb840c3f5bbe863914ede6e` |
| `30832.csv` (Atlas de Renta) | `arc-e/fuentes/ine/30832_37716cba8cda.csv` | `37716cba8cda50a492f52e2bae91a1c543bafb4263110e5aa5da18107ef68311` |
| `1mun00.csv` (total municipal Censo 2011) | `fuentes/ine/2011/1mun00.csv` (con `fuentes/ine/2011/manifiesto.json`; **sin el prefijo `arc-e/`**) | `ad95479c07ce4ae37ed03732025d7039b1338f43ead181bb2c450fcac64f8267` |
| `caj_esp_072023.zip` (callejero, T-605) | `arc-e/fuentes/ine/caj_esp_072023_1f17e473ae5b.zip` | `1f17e473ae5b0e16f8c4eb8ed3205a1a5cebde1d9cacf00d4efccae118c5bda3` |

Deuda de índice (tarea aparte, no del propietario): `fuentes_r2.json` sigue con «pendiente de subir» en estas ocho; el sha256 y los
bytes de los seccionados no constan en el índice (bytes `null`).

### 1.3 Sin relación con el bloqueo de T-599

Observatorio (625 JSON de votos por sección, huellas en `orchestracion/fuente_nazioenbehatokia.json`; licencia en el índice «sin acreditar»)
y los seccionados 2010, 2011, 2013, 2014, 2017, 2018, 2021, 2022 y 2026 (sha256 `null`; ningún contrato los usa). El listado del Operador
que se me ha transmitido no los menciona: si hay que confirmarlos, basta mirar R2 por `arc-e/fuentes/nazioenbehatokia/`.

## 2. Guía de subida para el propietario (Windows, PowerShell 5.1)

Se suben **dos ficheros**. Hace falta el ordenador de siempre con `aws` configurado con las credenciales de R2 y conexión. No se pega
ninguna clave en el chat.

1. **Bajar los dos ficheros** de las URL de §1.1 (el navegador sirve; son 4,6 MB y 64 MB).
2. **Medir cada uno:** `Get-FileHash -Algorithm SHA256 .\<fichero>` debe dar exactamente el sha256 de la tabla.
   Si no coincide, **no subir**: el INE ha cambiado el fichero; avisar al Coordinador con el valor medido.
3. **Subida.** El script de T-356 (`herramientas/espejo_ine_observatorio_r2.ps1` 1.2.0, #1214) sube las dos piezas con el grupo `padron`
   (3 piezas: tabla INE 30832, Censo 2011 por sección y su cartografía): `.\espejo_ine_observatorio_r2.ps1 -Grupo padron`
   (baja, verifica el sha256 del índice y sube; salta lo que ya está, como la 30832). Antes, prueba `-Limite 1 -SoloBajar`.
4. **La cartografía (pieza 2) ya está en el script** (clave `fuentes/ine/2011/cartografia_censo2011_nacional.zip`, sha256 y bytes del índice,
   comprobados al bajar y tras subir): el mismo comando del paso 3 la sube; no hace falta subirla a mano ni avisar para darla de alta.
5. **Pegar el resultado.** Se pega al Coordinador el contenido de `espejo_ine_observatorio_r2_resultado.json` (`resumen` y `fallidas`).

Nada más hay que subir para T-599: las otras ocho piezas ya están (§1.2).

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

T-599 también incluye reanudar 2011-11 (T-399, PR #883 con D-158 y D-161) y necesita en R2 el Censo 2011 por sección y su
cartografía (§1.1) antes de cualquier ejecución del histórico de 2011 desde la nube.
