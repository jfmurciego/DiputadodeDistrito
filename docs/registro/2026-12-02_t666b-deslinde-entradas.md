## 2026-12-02 — T-666b — Deslinde 1.5: entradas de la formación con código (PR-1 de la fase 2)

Criterios (D-216). Qué pasa hoy: un defecto de datos se rellena en silencio o falla sin código. La formación global da población 0 a un nodo sin `pop` y descarta una sección sin nodo; un municipio partido falla a mitad de la formación; un hueco del seccionado se tapa con un enlace escrito en cada contrato (P31, cuatro contratos de Burgos). Por qué: D-266, punto 1 (aprobado), y D-268. Qué recibe el propietario: cada defecto de entrada con un código, y una sola regla declarada que lo repara o que para. Qué pasa si no: los defectos siguen apareciendo como atascos de la formación o como parches por contrato. Criterio de aceptación: (a) las provincias que hoy pasan dan la misma huella de formación y de optimización que `main` con las entradas de `LINEA_BASE.json`; (b) un caso sintético por código, con control positivo y negativo; (c) Burgos: la normalización de P31 reproduce sus dos huecos declarados, y la tolerancia solo se activa si en las 52 provincias y las 19 comunidades no crea ninguno más.

Causa: D-266, punto 1 (validación de entradas antes del motor).
Cambio:
- `paquetes/deslinde/src/deslinde/entradas.py` (nuevo, 1.0.0), con los códigos `ENTRADA_POBLACION_FALTA`, `ENTRADA_SIN_GEOMETRIA`, `ENTRADA_MUNICIPIO_NO_CONEXO`, `ENTRADA_CODIGO_CAMBIADO` y `ENTRADA_HUECO`. Funciones: `validar`, `reconciliar_codigos` (solo filas 1:1 de una tabla con fuente y sha256), `enlaces_hueco` y `normalizar_huecos` (bosque mínimo de huecos ≤ tolerancia, por provincia) y `TOLERANCIA_HUECO_M` (única, sin activar). Deslinde pasa a 1.5.0.
- `ddd_core/m04_formacion_global.py` 1.1.0 (`validar_entradas`) y `modulos/04_generar_semillas.py` 7.8.0: validan antes de la formación rápida. `_cargar` ya no rellena con 0.
- M01 y M02 no cambian. Su blob entra en la identidad de la preparación pre-M04 (`_pre_m04_implementation_binding`): tocarlos invalida la preparación de todos los territorios, como lo detectó `test_reanudacion_m08_huerfano` (Ceuta), sin efecto en ningún mapa. Conectar `reconciliar_codigos` a M01 y `normalizar_huecos` a M02 va con la activación de P31 (T-666c), en una sola invalidación.
- `herramientas/huella_checkpoint_motor.py` 1.3.0: `entradas.py` entra en la capa M04.
- Copias de las versiones anteriores en `legacy/`. Documentación en `docs/MODULOS/M04_*`. Estudio en `docs/ESTUDIOS/T666B_DESLINDE_ENTRADAS/`.

Pruebas:
- `tests/test_t666b_entradas.py` (17 tests): un caso por código, el adaptador M04 y la normalización de huecos. T-666d, por el rojo de `test_m04_default_certified_regression` (aut02 y aut07) en la CI de #1263: la composición certificada (tabla sin tipo geográfico ni columna de geometría) pasa con aviso, sin comprobar la geometría; una entrada M01 sin columna de geometría para con `ENTRADA_SIN_GEOMETRIA`. Un test para cada caso; los dos tests de regresión vuelven a pasar.
- Además, en verde: `test_t666_formacion_global`, M02 (CRS, candidatos, contactos), topología, pre-M04, huellas, N08 y R015.
- `validar_entradas`, además de en las 52 provincias: entradas válidas en aut01, aut02, aut07 y aut11 (Extremadura, con unidades internas). Las otras 15 comunidades y los `congreso350_*` necesitan el seccionado INE 2023 o 2024: quedan para T-666c.
- La clave de preparación (`calcular_clave_preparacion`) y el binding pre-M04 (`m01_git_blob_sha1`…) no cambian: M01-M03 quedan como en `main`.
- P31 con 1.000 m: medido en 56 de 71 territorios, crea exactamente los huecos declarados (Burgos: nac09 y aut07) y ninguno más. Las otras 15 comunidades necesitan los seccionados INE 2023 y 2024, que no se pueden bajar desde la nube: falta el certificado intermedio de la FNMT y su host está bloqueado. Por eso la tolerancia queda sin activar.
- Huellas de la rama frente a `main`, montaje C desde cero en el mismo entorno: **52 de 52 iguales**, Madrid incluida. `LINEA_BASE.json` guarda ahora las versiones del entorno de la medición (GEOS 3.13.1, shapely 2.1.1, numpy 2.4.6). Con ese entorno, `main` difiere de las huellas de T-666 en Badajoz y Pontevedra con el mismo código: es efecto del entorno.

Modo de la 00: cambia M04, así que va «Desde el principio». Los contratos con `physical_components` van con «Generar desde fuente territorial acreditada».

Riesgos: ninguno en lo que hoy pasa, porque ninguna de las 52 tiene defectos de entrada. Activar P31 queda pendiente de medir las 15 comunidades (T-666c).
