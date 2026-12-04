## 2026-12-03 — T-714 — La muestra de la población de M01 no corta caracteres (Toledo)

Criterios (D-216, aprobados por el propietario: «Apruebo T-714: la lectura de la base territorial no corta caracteres,
con prueba del caso de Toledo y revisión del mismo patrón en todo el código; se fusiona junto con T-666c después de
las 52.»). Qué pasa hoy: Toledo (nac45) para en M01, job «P21 Base territorial y población» (run 47096278205, job
144244860837): `UnicodeDecodeError: 'utf-8' codec can't decode byte 0xc3 in position 4092: unexpected end of data`.
Por qué: `load_cip` decodificaba en estricto los 4096 primeros bytes y la «ó» de «sección» del recorte de Toledo cae en
los bytes 4095-4096. Qué recibe el propietario: Toledo pasa M01; un fichero que no está en la codificación declarada
sigue parando. Qué pasa si no: Toledo no tiene mapa. Criterio de aceptación: test rojo con M01 7.3.0 y verde con
7.3.1 sobre el recorte real de Toledo, control negativo en otra codificación y ninguna otra huella cambiada.

Causa: fallo de código, no del dato (lote 2 de la campaña, run 47096278205).

Cambio:
- `ddd_core/lectura_texto.py` 1.0.0 (nuevo): `leer_muestra` decodifica los `n` primeros bytes con
  `codecs.getincrementaldecoder(encoding)(errors="strict")`; el resto de un carácter partido queda fuera de la muestra,
  y al fin del fichero la decodificación es final. Sin `ignore` ni `replace`.
- `modulos/01_preparar_base_territorial.py` 7.3.1: las dos lecturas de la muestra (zip y fichero suelto; esta además
  cerraba mal el fichero) usan `leer_muestra`.
- `ddd_core/comarcas.py`: la muestra del separador usa `leer_muestra` en estricto (antes `errors="replace"`).
- `herramientas/_resolver_ejecucion_completa_core.py` 1.0.7: acepta también la evidencia pre-M04 de M01 7.3.0
  (`T714_M01_V730_BLOB_SHA1 = e3b63c1a…`), con la caducidad de `T666C_*` (se retira en la PR que active P31). La de
  7.2.0 ya se aceptaba.
- Tests: `tests/test_t714_muestra_poblacion.py` (nuevo) y `tests/test_t666c_entradas_m01_m02.py` 1.1.0 (su equivalencia
  de M01 compara 7.2.0 con la copia congelada de 7.3.0 en `tests/fixtures/t714/`).

Patrón (regla 2): lecturas de bytes troceadas que luego se decodifican, en `modulos/`, `ddd_core/`, `herramientas/` y
`paquetes/*/src`.

| Sitio | Qué hace | Riesgo | Decisión |
|---|---|---|---|
| `modulos/01…py` `load_cip` (zip) | `read(4096).decode(strict)` | para con un carácter partido (Toledo) | arreglado |
| `modulos/01…py` `load_cip` (fichero) | igual | igual | arreglado |
| `ddd_core/comarcas.py` `load_comarcas` | `read(4096).decode("utf-8", "replace")` | no para; tapa bytes ajenos | arreglado (estricto) |
| `ddd_core/m05_gerrychain_engine.py:115` | `read(8192)` en modo texto | lee caracteres, no bytes | sin cambio |
| `ddd_core/congreso_cnig_receipt.py:126` | firma de 4096 bytes | no se decodifica | sin cambio |
| `herramientas/adquirir_fuentes_oficiales.py:524` | prefijo de 2048 bytes | no se decodifica (HTML en bytes) | sin cambio |
| `herramientas/probar_fuentes_oficiales.py:75` | `readline` y decodifica la línea | línea completa | sin cambio |
| `herramientas/comprobar_fuente_electoral_oficial.py:117` | `data[:65536].decode("utf-8", "ignore")` | busca marcas ASCII en una fuente de codificación desconocida; un carácter partido no cambia el resultado | sin cambio |
| `herramientas/espejo_fuente_oficial.py:681` | cuerpo con tope `read(tope+1)`, `decode("utf-8", "replace")` | extrae enlaces de HTML; el corte solo afecta al último carácter | sin cambio |
| `herramientas/imagenes_distritos.py:111`, sumas sha256 por bloques | trozos que se unen o se hashean | no se decodifican por trozos | sin cambio |

Huellas: el recorte de Toledo se reproduce con `_filter_population` (declaración de nac45, 2025, provincia 45) sobre la
65034 versionada (`inputs/partes`, sha256 `91d3ff9a…`): 62.279 bytes, sha256 `c8f734f1…`, y la misma posición 4092
del log. Recortes de los 120 territorios con declaración de fuentes (52 provincias incluidas): solo nac45 (y su id
retirado congreso350_toledo, mismo fichero) tiene un carácter partido en el byte 4096; en los demás la muestra no cambia. M01 real 7.3.0 frente a 7.3.1: Ávila
(nac05) mismo GeoJSON byte a byte (`767c3c69…`); Toledo, 7.3.0 para y 7.3.1 da 531 secciones sin población ausente.
Equivalencia general: donde 7.3.0 no fallaba la muestra es el mismo texto (test con 400 casos) y solo elige el
separador por la primera línea. Cambiar M01 cambia su blob: la compatibilidad 7.3.0/7.2.0 evita rehacer las
preparaciones. Fusión: junto con T-666c (#1295), después de las 52. Modo de la 00 para Toledo: «Regenerar desde la
fuente acreditada» (el que falló), sin otro cambio.
