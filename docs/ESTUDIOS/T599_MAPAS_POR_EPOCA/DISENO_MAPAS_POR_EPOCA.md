# T-599 · Diseño: mapas por época 2011-2019 (tema 9 de `docs/ESTADO.md`)

VERSIÓN: 1.0.0 · FECHA: 2026-12-05 · ANTERIOR: ninguna (fichero nuevo) · ESTADO: propuesta para el propietario (D-216: criterios antes que implementación)
MOTIVO: D-240 (frente 4: mapas del histórico por época), D-286 (semana autónoma, tarea C). Solo diseño: sin código, workflows ni datos.
Base: `origin/main` 3ff200cb. Todo hecho de `main` está medido en esa base; ninguna cifra ni sha256 es de memoria (cada una sale del fichero que se cita).
Reúne y actualiza lo ya diseñado (T-393 ids, T-395 P43, T-365 contrato por elección, T-599a fuentes): no lo repite, lo corrige donde `main` ha cambiado desde el 17-11 (§6).

## 0. Los cinco puntos que aprueba el propietario (D-216)

1. **Qué pasa hoy.** Solo hay el diseño y una prueba local de 2019-11 (`nac22`, Huesca, puerta PASS, 15 s, T-365 §4). No hay ningún mapa de época generado en Actions ni publicado. Lo que el visor enseña hoy de 2011-2019 son los **votos de cada elección sobre los distritos actuales** (tema 8, 🟢, T-644): es otra cosa, y se queda.
2. **Por qué.** D-125: ejercicio retrospectivo «quién habría mandado en ese momento», con el seccionado, el padrón y los escaños oficiales de cada época, sin trasladar al mapa de 2023. Parado desde el 17-11 por orden de frentes (D-240) y por falta de dos fuentes del Censo 2011.
3. **Qué recibe el propietario.** Para cada una de las 5 generales anteriores a 2023, un mapa de distritos propio de su año, publicado en el visor con la etiqueta «distritos de `<fecha>`, con datos de esa época» (D-154), solo en las provincias que superan la puerta. Medido en los contratos de `main` (§2): **188 de 260 provincias-elección** son generables hoy (2011-11 47, 2015-12 27, 2016-06 33, 2019-04 35, 2019-11 46); las otras 72 no se publican y cada una queda declarada con su causa. Rojas, nunca (D-154); ámbar, con aviso visible.
4. **Qué pasa si no.** El tema 9 sigue 🔴 y el proyecto solo puede decir «con los distritos de hoy, ¿quién habría ganado?» y no «con los distritos de entonces». Nada de lo vigente se rompe: el histórico va aislado del vigente (kinds propios, §4).
5. **Criterio de aceptación.** §3 (verificable). El tema 9 pasa a 🟢 cuando las cinco elecciones están publicadas con su etiqueta y se cumplen A1-A8.

## 1. Qué hay hoy (medido en `main`)

| Pieza | Estado |
|---|---|
| Contratos por elección | **Hechos**: `configuracion/historico_epoca/contrato_{2011_11,2015_12,2016_06,2019_04,2019_11}.json` (v1.6.0 el de 2011; v1.3.0 los demás), con fuentes, K del BOE (Σ = 350 en las cinco) y estado por provincia. |
| Herramienta | **Hecha**: `herramientas/contrato_historico_epoca.py` (`contrato`, `materializar`, `electoral`, `cadena`) y `tests/test_t365_historico_epoca.py`. Motor intacto (huellas M04/M05 sin cambios). |
| Ids `<t>_hAAAA_MM` (T-393) | **Medio hechos**: `herramientas/p20_territorios.py` y `p30_resolver.py` ya aceptan el patrón; **faltan** `ddd_core/territorio_ids.py` (sufijo `_h`), `herramientas/catalogo_historico_epoca.py` y las 260 filas del catálogo. |
| P00 «generales 2019-11 … 2011» | Existe (`p00-campana.yml` 1.2.x, D-241) pero ejecuta el **paso A** (`historico_campana.py`): votos sobre el mapa 2023. Es legacy para el mapa de época (D-125) y alimenta el tema 8. **Ningún workflow llama a `cadena`.** |
| P43 (T-395) | **Sin implementar**: `p40-publicacion.yml` dice «P43 queda fuera»; no hay `historico_m06`/`historico_m08` en `herramientas/`, `.github/` ni `visor/`. |
| Fuentes en R2 | 8 de 10 (T-599a, listado del Operador del 02-12). **Faltan** el Censo 2011 por sección y su cartografía. |
| Espejo del Censo 2011 (T-691) | El release `fuente-ine-censo2011-2011` existe y tiene **0 ficheros** (consultado el 05-12): el propietario aún no ha ejecutado el guion; hasta entonces `subir_fuentes_r2.py` vuelve al INE. |
| Ficha 2019-11 | `docs/autorizaciones/2026-11-17_historico-2019-11.md`: AUTORIZADA, en espera de su condición previa, caduca el 07-12 (23:59); tabla «Ejecutado» vacía. Su condición previa pide P00 con el piloto `nac22_h2019_11`, que no existe en Actions. |

## 2. Qué se recibe: provincias-elección generables (de los contratos)

| Elección | Fecha | K total | LISTA (generables) | No generables | BOE de los escaños |
|---|---|---|---|---|---|
| 2011-11 | 2011-11-20 | 350 | 47 | 5 APARTADA_VOTOS (03, 24, 27, 32, 33; D-158) | BOE-A-2011-19391 |
| 2015-12 | 2015-12-20 | 350 | 27 | 13 BLOQUEADA_SIN_DATO, 12 BLOQUEADA_RELLENO | BOE-A-2016-867 |
| 2016-06 | 2016-06-26 | 350 | 33 | 17 BLOQUEADA_RELLENO, 2 BLOQUEADA_SIN_DATO | BOE-A-2016-7133 |
| 2019-04 | 2019-04-28 | 350 | 35 | 17 BLOQUEADA_RELLENO | BOE-A-2019-8070 |
| 2019-11 | 2019-11-10 | 350 | 46 | 6 BLOQUEADA_RELLENO | BOE-A-2019-18147 |
| **Total** | | | **188** | **72** | |

Medido con un recuento sobre los cinco JSON (`estado` por provincia; en los cinco, ninguna LISTA tiene `secciones_sin_seccionado`). Es una cota: lo que la puerta (M07 ≤ 0,1 %, contraste BOE, K = distritos) rechace al ejecutar baja la cifra. El semáforo **ámbar** (T-393 §7, «declarada con aviso») no tiene hoy una definición literal más que un ejemplo (2011-11): la fija la PR 3 (§5) con campos del contrato y la aprueba el propietario.

## 3. Criterio de aceptación (verificable)

| # | Comprobación | Cómo se mide |
|---|---|---|
| A1 | Contratos y herramienta intactos | `python -m unittest tests.test_t365_historico_epoca` verde y las huellas M04/M05 sin cambio (`.claude/rules/huellas.md`). |
| A2 | Cobertura declarada | Para cada elección: provincias publicadas + provincias no publicadas con causa = 52, y publicadas ≤ las LISTA de §2. Informe por elección (issue/CSV), ninguna provincia sin explicar. |
| A3 | Puerta | Cada provincia publicada trae `PUERTA_<t>_<AAAA_MM>.json` con `estado = PASS`, y distritos del M08 = K del BOE de esa elección. Valor esperado: el CSV oficial (sha256 de §4), no recalculado. |
| A4 | Fuentes reproducen sus huellas | Cada pieza de §4 medida en R2 da su sha256; la tabla de población 2011-11 regenerada con el Censo 2011 de R2 da `45aa3552…` (contrato). Cualquier diferencia: fallo cerrado, no se relanza. |
| A5 | Producto duradero | `productos/<id>/<run>/MANIFEST.json` en R2 con sha256 por fichero y relectura tras subir; nada en artefactos de GitHub (D-233, T-598). |
| A6 | Aislamiento del vigente | Tras publicar las cinco: las entradas `canonical_*` de 2023 del registro, `datos_abiertos/INDEX.json`, los M06/M08 vigentes y los resultados del tema 8 quedan **idénticos byte a byte**; `catalogo_procedencia.py --comprobar` da 0; los 13 consumidores de T-395 §5 C4 no ven el kind nuevo (test con histórico de `run_id` mayor). |
| A7 | Visor | Por cada una de las 5 elecciones, un test Playwright: etiqueta «distritos de `<fecha>`, con datos de esa época», una provincia verde con su mapa, una ámbar con su aviso visible y una roja sin capa. Capturas aprobadas por el propietario (como T-644). |
| A8 | Publicación real | P40 «Histórico» primero con `simular` marcado y después, con frase D-52 en el chat del Operador, sin simular; una elección por lote. El tema 9 se pasa a 🟢 solo con las cinco publicadas. |

## 4. Fuentes con sha256 (todas de ficheros de `main`)

Contrato de cada elección (sha256 del propio JSON): 2011-11 `aac7d2d40083c79761c1811880dfa1017c9cb730b5907ab8883fb9bd73feebe1`; 2015-12 `de475dca530b5ad4aa79984aceb4a53a8d2a049865ae83ee9b6c7a088c5a31e3`; 2016-06 `68b55b2b6bf5f8d039ce577dc28c2d31b4200f90a182925f2168a0bc69ac6be0`; 2019-04 `d74e92035b19221284209dd88314a1b80152353da5fbec22d1248781f2f4b557`; 2019-11 `645a04bdd350ca03c4f867ebc96574f5e74c08e092e965b4e4fd0e6cb6aa8a44`.

| Elección | Seccionado INE (fichero, sha256) | Población (tabla derivada, sha256; año) | Escaños BOE (CSV, sha256) |
|---|---|---|---|
| 2011-11 | `seccionado_2012.zip` `772ad76b84e1b3bb9293a5595d2ccafa06f21a3a58ccc96a9ec5dadd99e46c4a` | Censo 2011; `45aa3552592a8819beab26b2a885551fbe1e8ccba0ec68ac3ccbb7621f0496a3` | `…2011_11.csv` `a445cf50bee5e0fa102695431d04e0711b5da05da6c512e1ae4bb97bbe9507df` |
| 2015-12 | `seccionado_2015.zip` `50dda58ed4afb57c7f1f38e6b6b8150768efaa225bfc3a523b9c210a2a218c03` | Atlas 2015; `7d8a67dccaca7dd87fbde6bec8b4a13abed808dd8c028a6a429e00324c7909b3` | `…2015_12.csv` `6dc9c7e7196e431864919980e02eee3fd1145448be405dc5675bba6b8a664bac` |
| 2016-06 | `seccionado_2016.zip` `3410af763bfe58d1b0f9c0d0038cbdd6417e0f3f6d0fce6a3e70bef64c84b3e1` | Atlas 2016; `6941ae4af6b8b58ef31dfd7e1aca56d10632b864d59b8b92c55e3838100cd9a5` | `…2016_06.csv` `4fd01ba0e6ee92433227060238a23bf151e7e16f4b9761781539e2fe5498626e` |
| 2019-04 | `seccionado_2019.zip` `656119dadadb57ef3fa9d20a8ba33399fe606e553c9fef3fc338786e52fae967` | Atlas 2019; `55048fe207e6ddc97653aa237f700bfa42800846848682aa59d17119f60677e7` | `…2019_04.csv` `1f0600b21a69889e9eca433f63c6225375a21c57a6518b3944461907b4fcdc40` |
| 2019-11 | `seccionado_2020.zip` `07544bb49256e9e9f290b6f459a0a833e69c97900eb840c3f5bbe863914ede6e` | Atlas 2020; `aef26748a31f9500efa8d9c30f9cf7b2e3a7312c41d214906a96141454acf56d` | `…2019_11.csv` `9a5333865a5ff1933f19111b4418fb04e9188f116b1fd29e5206da66bee2b30d` |

(Los CSV de escaños son `configuracion/resultados_oficiales_congreso_<AAAA>_<MM>.csv`.) Comunes: Atlas de Renta `30832.csv` `37716cba8cda50a492f52e2bae91a1c543bafb4263110e5aa5da18107ef68311`; votos por sección del Observatorio, manifiesto `orchestracion/fuente_nazioenbehatokia.json` `b22ff749d3ba9570b9c1000e1d146ee963ab990f0c624388c41ddca803cbc5b3`; total municipal del Censo 2011 `1mun00.csv` `ad95479c07ce4ae37ed03732025d7039b1338f43ead181bb2c450fcac64f8267` (ya en R2).

**Pendientes de subir a R2 (solo 2011-11), de `orchestracion/fuentes_r2.json`:** `indicadores_seccion_censal_csv.zip` `305a19f11b87d4e13d2ea4267774b9b0e3a69a3b7b1ff8e483aad90867628fe7` (4.575.186 bytes) y `cartografia_censo2011_nacional.zip` `d0151e0cc126695933bc30a922c803ab09af03fdfb622238b22f769c7a883acc` (64.103.930 bytes; donante de las secciones sin geometría). Camino: el propietario ejecuta el guion de T-691 (llena el release) y P70 sube a R2 con `subir_fuentes_r2.py --grupo padron`, que ya para si la huella no es la del índice (D-198). Las cuatro elecciones de 2015 a 2019 **no dependen** de estas dos piezas.

## 5. Plan por PR (cada una `no-automerge`, una causa, revisor independiente)

| PR | Contenido | Ficheros compartidos (turno exclusivo) | Depende de |
|---|---|---|---|
| 0 | Revalidar T-393/T-395 contra `main` (§6): sin código, nota en el registro y, si hace falta, v1.1 de esos diseños | — | B |
| 1 | Ids `_h` y catálogo: `territorio_ids` 1.2.0, `catalogo_preparacion` (`lookup`/`validate`), `catalogo_historico_epoca.py`, 260 filas generadas, tests de T-393 §6 | `ddd_core/`, `herramientas/`, catálogo | 0 |
| 2 | P00 con opción nueva de época («generales AAAA-MM, distritos de su época»; el paso A y sus cinco opciones **no se tocan**): por provincia llama a P20/P30 con `<t>_hAAAA_MM`; sube a `productos/<id>/<run>/` con `MANIFEST.json` (`historico_epoca_r2.py`); informe por elección (A2). Sin publicar | workflows P00, P20, P30 | 1, B |
| 3 | Registro: `historico_m06`/`historico_m08`, `historico_par`, `describe-historico`, `preparar_visor_ejecucion`, `resultados_ligeros --kind`; definición literal de ámbar; test de los 13 consumidores | `registro_publicaciones_visor.py` y consumidores | 1 |
| 4 | P40 «Histórico» (P43): `modo`, condiciones `if`, pasos nuevos, resolver de R2; equivalencia de P40 | `p40-publicacion.yml` | 2, 3 |
| 5 | Catálogo de procedencia y visor (capa de época, etiqueta, aviso ámbar, exclusión en visores antiguos); Playwright por elección (A7) | `visor/`, `catalogo_procedencia.py` | 3 |
| 6+ | Una **campaña con ficha por elección** (D-52), en este orden: 2019-11 (piloto), 2019-04, 2016-06, 2015-12, 2011-11. Cada una: P00 de época → P40 Histórico simulado → frase del propietario → P40 real | solo Operador | 2-5; 2011-11 además del Censo 2011 en R2 |

Una elección no se publica partida (T-395 D2). 2011-11 va la última porque es la única que necesita las dos piezas del Censo y la que más lleva (D-158, D-161, D-185); cierra A4 con la huella de la tabla.

## 6. Qué ha cambiado desde el 17-11 y obliga a revalidar (PR 0)

1. **P00 «histórico» hoy es el paso A** (D-241): el diseño de T-393 §7 («`elección = AAAA-MM` expande a `nacNN_hAAAA_MM`») ya no es la forma de `main`; hay que añadir la opción de época sin retirar las cinco del paso A (tema 8 depende de ellas) y decidir si el paso A se retira después (decisión del propietario, no de esta tarea).
2. **R2 (D-233, T-598a/b, D-256):** P40, P50, P70 y P80 ya van a R2 y P40 restaura el mapa desde la copia mínima de R2 (T-733). La identidad del producto pasa a ser el sha256 de un índice canónico (D-256): el `MANIFEST.json` de `productos/` de T-395 §4 debe usar esa identidad, no una propia. P10, P20, P30 y la cadena (T-598b, «B») siguen en curso: la PR 2 no se arranca antes.
3. **Reanudar (T-541a):** la clave de reanudar por territorio + edición + huella del contrato debe admitir `<t>_hAAAA_MM`; evita repetir provincias ya hechas al partir una elección en tandas.
4. **Visor:** T-395 §7 está escrito contra `visor/v3`; T-644 (#1199) hizo que el visor v4 pinte las cinco generales sobre los distritos actuales desde `rotacion.json`. La PR 5 se diseña contra el visor que sirve la web pública hoy (se comprueba en la PR 0) y mantiene los dos modos separados: «votos de cada elección sobre los distritos de hoy» y «distritos de su época».
5. **Ficha de 2019-11:** caduca el 07-12 y su condición previa (P00 validada con el piloto) no se cumple; no se lanzará. Habrá fichas nuevas, una por elección (§5, PR 6+).

## 7. Riesgos

1. **Lectura engañosa:** un mapa retrospectivo se lee como propuesta a futuro. Mitigación: etiqueta de D-154, separado del vigente, textos de T-395 §7.
2. **Tope de cinco campañas:** la ficha de 2019-11 estimó ≈ 4.000 min de Actions para 46 provincias; extrapolado a 188 serían del orden de 16.000 min, por encima del tope semanal de 15.000 (D-46). **Es una extrapolación de la ficha del 17-11, no una medición**: se mide con el piloto en Actions (PR 2) y se reparte en al menos dos semanas.
3. **Archivos compartidos con otras sesiones** (workflows, registro, catálogo, `visor/`): turno exclusivo pedido al Coordinador antes de cada PR; el registro del visor y el catálogo los reescriben robots, hay que rebasar con la herramienta.
4. **Fuentes que cambian en el origen (INE):** el sha256 distinto para la subida (D-198) y el fallo cerrado de `materializar` paran la ejecución; no se relanza, se informa.
5. **Provincias que cambian de estado** al regenerar contratos (T-364b, D-153): las cifras de §2 son las de hoy; la PR 1 deriva las filas del contrato sin fijar cifras.
6. **Un lector futuro que ignore el kind** (olvido del `run_id` mayor dentro de la elección): helper único `historico_vigente` y su test (T-395 §11b).
7. **No probable sin Actions:** flujo completo de P40 «Histórico», subida y lectura de R2 y despliegue del visor (T-395 §10): se cubre con el piloto simulado y capturas.

## 8. Lo que decide el propietario y lo que no

- **Decide ahora (D-216):** aprobar los cinco puntos de §0 y los criterios de §3, en particular el orden de elecciones (§5) y que el paso A siga vivo (§6.1).
- **Decide después:** la frase D-52 de cada campaña y de cada publicación (no se pide en este diseño); la definición de ámbar (PR 3); retirar o no el paso A.
- **Objeción del implementador (una línea, D-216):** el Censo 2011 solo bloquea 2011-11; arrancar las PR 0-5 y la campaña de 2019-11 sin esperarlo adelantaría el frente sin riesgo para las otras cuatro elecciones.
- **Arranque:** la implementación no empieza hasta que B (T-598b) termine y el propietario ejecute el guion del Censo 2011; si el Coordinador acepta la objeción, puede empezar antes con 2019-11.
