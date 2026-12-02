## 2026-12-02 — T-666b — Deslinde 1.5: entradas de la formación con código (PR-1 de la fase 2)

Criterios (D-216). Qué pasa hoy: un defecto de datos se rellena en silencio o falla sin código. La formación global da población 0 a un nodo sin `pop` y descarta una sección sin nodo; un municipio partido falla a mitad de la formación; un hueco del seccionado se tapa con un enlace escrito en cada contrato (P31, cuatro contratos de Burgos). Por qué: D-266, punto 1 (aprobado), y D-268. Qué recibe el propietario: cada defecto de entrada con un código, y una sola regla declarada que lo repara o que para. Qué pasa si no: los defectos siguen apareciendo como atascos de la formación o como parches por contrato. Criterio de aceptación: (a) las provincias que hoy pasan dan la misma huella de formación y de optimización que `main` con las entradas de `LINEA_BASE.json`; (b) un caso sintético por código, con control positivo y negativo; (c) Burgos: la normalización de P31 reproduce sus dos huecos declarados, y la tolerancia solo se activa si en las 52 provincias y las 19 comunidades no crea ninguno más.

Causa: D-266, punto 1 (validación de entradas antes del motor).
Cambio:
- `paquetes/deslinde/src/deslinde/entradas.py` (nuevo, 1.0.0), con los códigos `ENTRADA_POBLACION_FALTA`, `ENTRADA_SIN_GEOMETRIA`, `ENTRADA_MUNICIPIO_NO_CONEXO`, `ENTRADA_CODIGO_CAMBIADO` y `ENTRADA_HUECO`. Son funciones puras: `validar`, `reconciliar_codigos` (solo filas 1:1 de una tabla con fuente y sha256), `enlaces_hueco` (bosque mínimo de huecos ≤ tolerancia) y `TOLERANCIA_HUECO_M` (única, sin activar). Deslinde pasa a 1.5.0.
- `ddd_core/m04_formacion_global.py` 1.1.0 (`validar_entradas`) y `modulos/04_generar_semillas.py` 7.8.0: validan antes de la formación rápida. `_cargar` ya no rellena con 0.
- `modulos/01_preparar_base_territorial.py` 7.3.0: código cambiado con la tabla declarada en `io.input.population_cip.code_equivalence`. Sin esa clave, la salida es la de 7.2.0.
- `modulos/02_construir_adyacencias.py` 7.5.0: `normalizar_huecos`, solo en territorios continentales y solo si la provincia sigue partida tras las pasarelas. Con la tolerancia sin activar, la salida es la de 7.4.0 byte a byte.
- `herramientas/huella_checkpoint_motor.py` 1.3.0: `entradas.py` entra en la capa M04.
- `herramientas/verificar_evidencia_n08_readonly.py` 1.1.4, `tests/test_preflight_caceres_n08.py` 1.2.0 y `.dockerignore` 1.4.7: montan M01 7.2.0 archivado para la evidencia N08 de Cáceres.
- Copias de las versiones anteriores en `legacy/`. Documentación en `docs/MODULOS/M01_*`, `M02_*` y `M04_*`. Estudio en `docs/ESTUDIOS/T666B_DESLINDE_ENTRADAS/`.

Pruebas:
- `tests/test_t666b_entradas.py` (15 tests): un caso por código, el adaptador M04 y la normalización de M02.
- Además, en verde: `test_t666_formacion_global`, M02 (CRS, candidatos, contactos), topología, pre-M04, huellas, N08 y R015.
- P31 con 1.000 m: medido en 56 de 71 territorios, crea exactamente los huecos declarados (Burgos: nac09 y aut07) y ninguno más. Las otras 15 comunidades necesitan los seccionados INE 2023 y 2024, que no se pueden bajar desde la nube: falta el certificado intermedio de la FNMT y su host está bloqueado. Por eso la tolerancia queda sin activar.
- Huellas de la rama frente a `main`, montaje C desde cero en el mismo entorno: **52 de 52 iguales**, Madrid incluida. `LINEA_BASE.json` guarda ahora las versiones del entorno de la medición (GEOS 3.13.1, shapely 2.1.1, numpy 2.4.6). Con ese entorno, `main` difiere de las huellas de T-666 en Badajoz y Pontevedra con el mismo código: es efecto del entorno.

Modo de la 00: cambian M01, M02 y M04, así que va «Desde el principio». Los contratos con `physical_components` van con «Generar desde fuente territorial acreditada».

Riesgos: ninguno en lo que hoy pasa, porque ninguna de las 52 tiene defectos de entrada. Activar P31 queda pendiente de medir las 15 comunidades (T-666c).
