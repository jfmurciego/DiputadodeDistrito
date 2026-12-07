# T-666c · Entradas de Deslinde en M01 y M02, P31 y Las Palmas 7/1/2

Rama `t666c-deslinde-m01-m02-p31`. Antecedentes: `docs/ESTUDIOS/T666B_DESLINDE_ENTRADAS/` (PR-1 a PR-3 de T-666b),
D-266, D-268, D-275 y D-276; inventario de parches en `docs/ESTUDIOS/T667_INVENTARIO_PARCHES/` (#1216).

## Qué cambia

| fichero | versión | cambio |
|---|---|---|
| `modulos/01_preparar_base_territorial.py` | 7.2.0 → 7.3.0 | Una sección de la población sin geometría pasa por `deslinde.entradas.reconciliar_codigos` (`ENTRADA_CODIGO_CAMBIADO`): solo se renombra con una fila 1:1 de la tabla oficial que declare el contrato (`tabla_equivalencias_secciones`); si no, para con el código |
| `modulos/02_construir_adyacencias.py` | 7.4.0 → 7.5.0 | Llama a `deslinde.entradas.normalizar_huecos` (`ENTRADA_HUECO`, P31) en territorios continentales sin particiones físicas, con la tolerancia única de Deslinde. Hoy `TOLERANCIA_HUECO_M = None`: no añade nada |
| `herramientas/_resolver_ejecucion_completa_core.py` | 1.0.5 → 1.0.6 | La identidad pre-M04 incluye `deslinde_entradas_git_blob_sha1`; compatibilidad con caducidad para la evidencia de M01 7.2.0 y M02 7.4.0 (opción A del Planificador) |
| `territorios/nac35/config/nac35_2025.yaml`, `nac35_2026.yaml`, política 1.7.6 | — | Las Palmas 7/1/2 (D-268, D-275) y techo general del Congreso 1,15 (P08); fuera la exención de techo de D-83 y la de suelo de 35-C02 |

`paquetes/deslinde/src/deslinde/entradas.py` no cambia: su blob está en la huella M04 (`huella_checkpoint_motor`) y
en la nueva clave de la identidad pre-M04.

## Caso aut09 (Tremp)

La acreditación topológica de aut09 declara 2523403001 (Lérida, paquete fuente 2024). Con su propia edición (2024) la
sección existe y M01 no renombra nada. Con el seccionado 2025/2026 se llama 2523401002, y la tabla oficial
`configuracion/equivalencia_seccionado_ine_2026_a_2023.csv` (sha256 `d57d5fcf…`) lo da como fila 1:1
(`2523401002,2523403001,1:1`). M01 7.3.0 lo renombra con esa tabla. Tests:
`ReconciliarCodigosM01.test_aut09_tremp_*`.

## P31 (tolerancia de 1.000 m)

Se activa solo si, en los 71 territorios y con la edición de entrada que usa cada uno, las adyacencias nuevas son
exactamente los huecos declarados (D-275).

- 56 de 71 medidos. 54 con la ruta conectada de M02 (`medir_p31_m02.py`, `p31_m02.csv`): solo Burgos (nac09 y aut07)
  recibe aristas nuevas, y son exactamente sus 2 huecos declarados (621-622 m y 758-759 m); los demás, ninguna. nac26 y
  nac45 no montan sus entradas en este montaje; están medidos en T-666b (`p31_tolerancia_1000.csv`, 0 nuevas).
- 15 comunidades sin medir: aut03, aut04, aut05, aut06, aut08, aut10, aut13, aut14, aut15, aut17, aut18 y aut19
  (seccionado INE 2023) y aut09, aut12 y aut16 (INE 2024). El espejo `fuente-ine-ogc-secciones-2025` solo tiene la
  edición 2025. R2 guarda `seccionado_2023` y `seccionado_2024` (`orchestracion/fuentes_r2.json`), pero no se leen
  desde la sesión cloud. El INE en vivo falla por TLS (falta el certificado intermedio).
- Por eso **P31 queda sin activar** (decisión del Planificador): los enlaces `cartographic_gap` de Burgos se quedan
  en sus 4 contratos, «pendiente de P31». La ampliación del espejo es T-683c.

## Huellas (`huellas_t666c.csv`)

Medición: dos venv nuevos de CPython 3.11.13 (`uv python install 3.11.13`), `requirements.lock` +
`requirements-exacto.lock` (como la imagen de producción) y `requirements-gerrychain-m05.lock` como
`DDD_GERRYCHAIN_PYTHON`; `tests.test_t685_entorno_fijo` en verde en los dos. Un `git worktree` de la rama por
entorno, `PYTHONHASHSEED=0`, entradas con `entradas2026.py` (contrato `_2026`, par 2025/2025) y M04+M05 por territorio.

- **Las 52 provincias: 52 de 52 iguales entre los dos entornos.** Frente a `LINEA_BASE.json` (main `f013a295`; el
  motor y los contratos no cambian en `main` desde entonces), **51 de 52 iguales**. nac26 y nac45 fallan al montar las
  entradas, igual que en la línea base.
- **La única diferencia es nac35 (Las Palmas)**, por el contrato: reparto 7/1/2 y techo general 1,15 (P08 retirado,
  D-268). Formación `439a268d707caef3` y optimización `56163a22699a9ffa`, frente a `7c7b91d8…` y `a99c34b4…`; iguales en
  los dos entornos, `hard=0`, sin formación global ni escalera. Gran Canaria queda con 7 distritos (0,968 a 1,095),
  Fuerteventura con 1 (1,102), y Lanzarote y La Graciosa con 2, exentos de suelo (0,953 y 0,471). Con el techo de 1,40
  la medición intermedia daba `476ec2ff…`/`5b77abe8…` (Gran Canaria hasta 1,176; Lanzarote 0,768 y 0,656).
  Observación: dentro de 35-G01 la optimización no equilibra los dos distritos exentos de suelo (0,471).
- **Comunidades montables** (aut01, aut02, aut07 y aut11, con su paso de unidades internas): 4 de 4 iguales entre los
  dos entornos y con `main` en el mismo entorno.

Lista exacta de territorios cuya huella cambia: **nac35**.

## Preparación pre-M04 (`preparacion_pre_m04.txt`)

Hoy hay 34 preparaciones pre-M04 válidas en `main`, contando las de `configuracion/catalogo_preparacion.yaml` con
`generation_preflight`. En la rama siguen siendo 34, porque la evidencia de M01 7.2.0 y M02 7.4.0 es compatible
(opción A).

- **Prueba de equivalencia:** `EquivalenciaM01M02` fija por sha256 el diff de código. M01 solo cambia la rama que paraba
  ante una sección huérfana; M02 solo añade la llamada que devuelve [] con la tolerancia en None. El test vale para
  cualquier entrada, también para las 13 comunidades con preparación válida que no se pueden montar (de las 15 no montables).
- **Comparación byte a byte** (`comparar_m01_m02.sh`, `m01_m02.csv`): M01 7.2.0/M02 7.4.0 (worktree de `main`) frente
  a 7.3.0/7.5.0 (rama), con las mismas entradas: el GeoJSON de M01 y el JSONL de M02 son iguales en los **54 territorios
  montables** (50 provincias y aut01, aut02, aut07 y aut11; nac26 y nac45 no montan sus entradas en ninguno de los dos).
  En el JSONL se sustituye la raíz del árbol, que `load_params_yaml` mete en el campo `source` de las pasarelas.
- **Caducidad:** la compatibilidad caduca en la PR que active P31.

Solo **nac35** se rehace, por su contrato: P00 «Desde el principio». El resto no necesita rehacer la preparación.
