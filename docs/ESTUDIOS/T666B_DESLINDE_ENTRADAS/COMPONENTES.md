# T-666b · PR-2 · Deslinde 1.6: componentes físicos y reparto exacto de K (D-266 punto 2, D-268)

Fecha: 2026-12-02. Base: la PR-1 (#1245). No se ha lanzado ningún workflow. Medido en local con las entradas de
`../T666_DESLINDE_FORMACION_GLOBAL/comparacion/LINEA_BASE.json` (montaje C) y el entorno de su clave `medicion_t666b`.

## Qué hace
- `paquetes/deslinde/src/deslinde/componentes.py`:
  - componentes físicos (grafo terrestre más enlaces declarados) dentro de cada provincia o partición, aunque no esté
    partida: M04 clasifica cada componente por separado (T-666d, revisión de #1263);
  - distritos posibles de cada componente, de ⌈P/techo⌉ a ⌊P/suelo⌋;
  - reparto exacto de K entre los distritos permitidos: primero la menor desviación máxima, después la menor suma de
    desviaciones y, como desempate, Hamilton. Se calcula con programación dinámica exacta sobre la suma, no con
    CP-SAT: es una suma de enteros con pocos valores por componente.
  - el reparto declarado (P09, o el K de cada provincia o partición del contrato) se respeta si suma K y si el K de
    cada partición se alcanza sumando los distritos permitidos de sus componentes. Los permitidos son el intervalo; si
    está vacío, el valor de su clase. Una exención de suelo declarada quita el límite superior y una de techo admite 1.
    Si no se cumple, **falla cerrado** con `COMPONENTES_DECLARADO_SUMA_K` o `COMPONENTES_DECLARADO_FUERA` (T-666d).
- Si el intervalo está vacío, cada clase trae su certificado aritmético:

  | clase | condición | distritos | exención |
  |---|---|---|---|
  | isla menor que un distrito | P < suelo | 1 | suelo |
  | isla indivisible mayor que el techo (peldaño ②) | P > techo y un solo municipio indivisible: ① no la puede partir | 1 | techo (solo un distrito) |
  | isla entre suelo y techo (peldaño ①) | suelo ≤ P, ⌈P/techo⌉ = n > ⌊P/suelo⌋ y divisible | n | suelo, en los n |

  Orden de D-268 (planificador, 02-12): el primer peldaño que resuelve, no la menor desviación. D-268 deroga la elección
  por territorio de D-83. El certificado informa de la desviación de las dos opciones.
  | reparto de K imposible | ninguna combinación de distritos permitidos suma K | — | para |

- `formacion.py` 1.1.0:
  - admite las exenciones por partición: deja de dar `FORMACION_GLOBAL_NO_APLICA` en islas;
  - una partición de un distrito es la partición entera o el certificado de su clase;
  - en islas, la exención municipal se compara por el código INE (`35012:35-C01` → `35012`).
- `ddd_core/m04_formacion_global.py` 1.2.0: el informe y el certificado llevan `componentes`, que dice qué exenciones
  declaradas quedan probadas, por tipo.

## Baleares y Las Palmas medidas (formación global forzada sobre una copia temporal del contrato)
| caso | reparto exacto | ¿coincide con el declarado? | exenciones | formación global | M04 |
|---|---|---|---|---|---|
| Baleares (nac07), contrato de hoy (techo 1,28) | 7 / 1 / 2 | sí | Menorca: isla menor (suelo); Ibiza y Formentera: entre suelo y techo, ① 2 exentos de suelo (0,296; ② daría 0,408). Las dos declaradas quedan probadas | PLAN, 20 s | 10 distritos, 78.935–152.963, `hard=0` |
| Las Palmas (nac35), contrato de hoy (techo 1,40) | 7 / 1 / 2 | no: declarado 8 / 1 / 1 (D-83) | Lanzarote y La Graciosa: entre suelo y techo, divisible → ① (2 exentos de suelo, 0,288; ② daría 0,424). La exención de techo declarada (D-83) no la prueba el certificado: D-268 la deroga | PLAN con lo declarado, 88 s | 76.328–166.878; 2 exentos (Mogán y Lanzarote), declarados |
| Las Palmas, techo nominal 1,15 y reparto declarado | 7 / 1 / 2 | no | igual | PLAN, 72 s | 76.328–166.878; 2 exentos, declarados |
| Las Palmas, techo nominal 1,15 y reparto exacto (Lanzarote exenta de suelo) | 7 / 1 / 2 | sí | igual | PLAN, 21 s | 70.265–129.080, `hard=0` |

Lectura: en Las Palmas, el techo de 1,40 no hace falta para formar un mapa válido, ni con el reparto de D-83 ni con el
exacto. El reparto exacto (Lanzarote con 2 distritos exentos de suelo) cumple el techo nominal en todos los distritos.
El planificador (02-12) fija ① para Lanzarote y La Graciosa, con certificado: D-268 deroga D-83. El cambio de contrato
(8/1/1 → 7/1/2) va en T-666c; esta PR no cambia ningún contrato.

## Tabla parche → parte de la versión → test (inventario T-667, P08-P20 y P31)
| parche | clase T-667 | parte que lo cubre | test o medición | estado |
|---|---|---|---|---|
| P08 techo 1,40 Las Palmas | c | formación global con islas | medición de arriba: con 1,15, PLAN con los dos repartos | retirable (T-666c) |
| P09 reparto fijo por isla | b | `componentes.comprobar_declarado` (falla cerrado si no cabe) | `test_declarado_*`, `RutaM04`; Baleares coincide; Las Palmas no (7/1/2 frente a 8/1/1) | se respeta; Las Palmas pasa a 7/1/2 en T-666c |
| P10 aristas marítimas | b | `componentes_fisicos` (enlaces declarados) | `test_islas_y_enlace_declarado`; nac07 y nac35: ninguna partición no conexa | se queda |
| P11 isla bajo el suelo → 1 distrito exento | b | clase «isla menor que un distrito» | `test_isla_menor`, `test_isla_pequena_sin_exencion_da_certificado_de_su_clase` | probada |
| P12 Menorca (aut04) | b | ídem | no medido: aut04 usa el seccionado INE 2023 (ver PR-1) | pendiente de medir |
| P13 Ibiza (aut04) | a | clase «entre suelo y techo» | no medido (ídem) | pendiente de medir |
| P14 Formentera (aut04) | b | clase «isla menor» | no medido (ídem) | pendiente de medir |
| P15 35-C02 (aut05) | a | clases insulares | no medido: aut05 usa el seccionado INE 2023 | pendiente de medir |
| P16 Tenerife (aut05) | a | clases insulares + formación global | no medido (ídem) | pendiente de medir |
| P17 islas pequeñas de Canarias (aut05) | b | clase «isla menor» | no medido (ídem) | pendiente de medir |
| P18 Menorca (nac07) | b | clase «isla menor» | Baleares: certificado | probada |
| P19 Ibiza y Formentera, 2 distritos (nac07) | b | clase «entre suelo y techo», ① | Baleares: certificado (0,296 frente a 0,408) | probada |
| P20 Lanzarote y La Graciosa, techo exento (nac35) | b | clase «entre suelo y techo», ① (orden de D-268) | Las Palmas: certificado ① (2 exentos de suelo) | D-268 deroga D-83: contrato a 7/1/2 en T-666c |
| P31 huecos cartográficos de Burgos | c | `entradas.enlaces_hueco` + M02 7.5.0 (PR-1) | `HuecoM02`; 56 de 71 territorios medidos | sin activar (T-666c) |

## Igual que `main` en las 52
Montaje C desde cero, mismo entorno que la PR-1 (`LINEA_BASE.json`, `medicion_t666b`): **52 de 52 iguales** en formación
y optimización, Madrid y Málaga incluidas (`huellas_rama_pr2.csv`). En las provincias continentales la formación global
no cambia (sin exenciones por partición, el modelo es el mismo).

## Tests
- `tests/test_t666b_componentes.py` (22 tests): clases, bordes P = suelo y P = techo, reparto exacto, reparto declarado
  (dentro se respeta; fuera del intervalo o sin sumar K falla cerrado; por partición con varios componentes y con
  exenciones), K imposible, componentes con enlace declarado, ruta real de M04 sobre una provincia con isla sin
  partición previa (componentes aparte, y lo declarado que no cabe falla cerrado), archipiélago sintético con plan válido, isla pequeña sin exención (certificado), isla indivisible sobre el
  techo con y sin exención, y exención de techo con más de un distrito (falla cerrado).
- `tests/test_t666_formacion_global.py` 1.1.0: las islas ya no fallan cerrado; sus exenciones llegan a las reglas.
