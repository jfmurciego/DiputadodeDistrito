## 2026-12-18 — Auditoría — Entradas: esquema del contrato electoral aplicado, contraste de población con el RD 1117/2025 e inventario de fuentes con estado controlado (M-A1-10, M-A1-07, M-A1-11)

Tres tareas de la auditoría de entrada de datos (informe a1, H-A1-09, H-A1-10, H-A1-04/H-A1-14). Ninguna toca criterios del motor, políticas ni mapas.

- **Causa.**
  - M-A1-10: `motor/configuracion/esquemas/contrato_electoral.schema.json` existía y nadie lo aplicaba (`jsonschema` no está en los locks): un
    contrato con un `adapter.kind` inventado o una fuente sin sha256 solo fallaba al llegar a M07.
  - M-A1-07: el contraste del padrón (INE 65034) con el RD 1117/2025 era estático (un CSV y un test): una edición nueva del padrón no se
    contrastaba sola, aunque las tolerancias estaban aprobadas desde T-586/T-594 (D-236 B).
  - M-A1-11: `estado` de las 659 entradas de `fuentes_r2.json` era texto libre (16 valores; 647 decían «pendiente») y las copias únicas se
    contaban a mano («diez piezas»): el inventario no servía de control.
- **Cambio.**
  - `motor/herramientas/validar_paquete_electoral.py` (compartido; sin cabecera de versión, como antes): validador mínimo sin dependencias
    nuevas que interpreta las palabras clave del esquema y falla cerrado ante una que no conoce; `errores_contrato_electoral` (esquema + adaptador
    soportado por `ddd_core.electoral_contract.SUPPORTED_ADAPTERS`, `path` y `sha256` de cada fuente y del diccionario),
    `errores_manifiesto_paquete`, `errores_contratos_infoelectoral` (mismas exigencias que `fuente_infoelectoral_mesas.resolve`) y
    `--contratos` (valida los 3 contratos de territorios vigentes y los 104 de Infoelectoral). `validate_package` comprueba siempre el
    manifiesto y el contrato embebido; el contrato estático solo con `esquema_estricto`, que la línea de órdenes (P12/P30) pone siempre:
    los llamadores programáticos con contratos sintéticos mínimos no cambian.
  - `motor/herramientas/contrastar_poblacion_rd.py` (nuevo, v1.0.0, solo biblioteca estándar): suma el 65034 por provincia, lo compara con
    `poblacion_oficial_provincias_<año>-01-01.csv` y emite `::warning::` si |Δ| > 1,5 % por provincia o > 0,1 % en España; por defecto sale con 0.
    El paso de workflow no se aplica en esta PR (ruta protegida): el diff va en el informe de la PR.
  - `motor/herramientas/inventario_fuentes.py` (nuevo, v1.0.0) y `motor/orchestracion/fuentes_r2.json`: `estado` ∈ {en_r2, solo_release,
    solo_ordenador, pendiente_subir, pendiente_medir} y `nota` con el texto libre anterior; `sha256: null` solo con `pendiente_medir`; el
    recuento de copias lo calcula la herramienta. Resultado: 11 en_r2, 6 solo_release, 635 pendiente_subir, 7 pendiente_medir; 651 con una sola copia.
- **Pruebas.** `test_esquema_contrato_electoral` (24: mutaciones del contrato, el intérprete, Infoelectoral frente a la cadena real, `validate_package`
  y la línea de órdenes), `test_contraste_poblacion_rd` (13: valores esperados de los dos CSV con su sha256; mutación +2 % en Soria; +0,3 % en
  todas; conjunto parcial; paquete P11) y `test_inventario_fuentes` (12). Sin cambios en ningún test existente; los 8 módulos que llaman a
  `validate_package` (77 tests) y los 24 que leen `fuentes_r2.json` (380 tests, 10 saltos ya declarados) siguen en verde.
- **Riesgos.** Herramientas y `fuentes_r2.json` compartidos (varias PR lo tocan: fusionar `origin/main` y unir por clave; una entrada nueva sin
  `estado` la rechaza el validador). Las 5 entradas que no tenían `estado` (seccionados 2023 a 2025, 65034, 02202307_MESA) pasan a `en_r2` por
  tener clave y huella: no contrastado con R2. Los textos públicos no cambian.
- **Huellas afectadas.** Ninguna: ni M04/M05 ni la política ni las fuentes entran en una huella por este cambio (`fuentes_r2.json` lo leen los
  adquisidores por clave y sha256, no por `estado`). No hace falta ningún modo de P00 especial.
