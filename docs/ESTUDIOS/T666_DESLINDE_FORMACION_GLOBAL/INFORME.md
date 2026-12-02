# T-666 · Deslinde 1.4: formación global exacta (fase 1, núcleo)

Fecha: 2026-12-02. Decisiones: D-265, D-266 y D-267 (núcleo aprobado). Base: `origin/main` 05a24410.
Datos: pareja INE 2025 (`inputs/partes` y seccionados 2023/2024 del INE, con el sha256 de `orchestracion/fuentes_r2.json`).
Contratos `nac*_2026`, montados en local por la ruta de la batería (`entradas_uno`). No se ha lanzado ningún workflow.

## Qué pasaba
- **Madrid (nac28)**: la formación se paraba. El resto de Leganés (75.363) quedaba encerrado por núcleos ya fijados.
- **Málaga (nac29)**: la formación ignoraba la exención declarada de Fuengirola. Juntaba Fuengirola con Benalmádena
  (163.644, techo 137.324), y la optimización no lo arreglaba.
- Hasta ahora, cada atasco se resolvía con un parche por territorio.

## Qué hace la versión
`paquetes/deslinde/src/deslinde/formacion.py` (modelo 1.0.0) y su entrada condicional en la formación
(`ddd_core/m04_formacion_global.py`, punto de entrada 7.7.0).
- **Entrada.** Solo si la formación rápida se para, o si su salida no cumple el núcleo de Deslinde y la optimización
  canónica (sondeada sobre una copia temporal) tampoco la repara. Lo que hoy pasa no cambia.
- **Paso 0.** Pruebas locales con certificado legible:
  - «enclave bajo el suelo»;
  - «unidad indivisible sobre el techo».
- **Nivel 1 (municipios).** Contigüidad por árbol padre/nivel. Por cada municipio partido decide sus distritos
  propios, su único trozo mixto y la población de ese trozo. Añade una cota de tránsito: un trozo que une dos vecinos
  contiene un camino de secciones entre ellos. El nivel 1 es una relajación exacta: si es infactible sin cortes,
  emite un certificado «reparto global», con el núcleo mínimo de reglas obtenido por eliminación. Para construir,
  agrupa antes municipios pequeños contiguos (½ y ¼ de la media). Esto es una restricción: lo que encuentra es válido.
- **Nivel 2 (secciones).** Elige las secciones de cada trozo y reparte el resto con el particionador de hoy. Si no se
  realiza, añade un corte al nivel 1; desde ese momento una infactibilidad ya no cuenta como certificado.
- **Determinismo.** 1 hilo, `interleave_search`, semilla 0 y tiempo determinista. Se ha comprobado con dos ejecuciones
  sobre Málaga: mismo plan, mismas unidades y mismos núcleos.

## Resultados (criterios de aceptación)
| criterio | resultado |
|---|---|
| (a) Madrid y Málaga sin reglas añadidas | **Madrid: mapa válido** (59 distritos, de 103.243 a 138.012, 0 violaciones del núcleo; tras la optimización, `hard=0` y 0 violaciones). **Málaga: mapa válido** tras la optimización (0 violaciones, `hard=0`). Ninguna regla nueva: Málaga solo usa su exención declarada de Fuengirola (clase b, D-6). |
| (b) las que hoy pasan, misma huella | Montaje C, estilo T-521a, desde cero frente a `main@f7249e67`: **50 de 52** iguales, La Rioja y Toledo incluidas; solo cambian Madrid y Málaga (`comparacion/`). Montaje A: **48 de 48** provincias medibles dan el mismo sha256 en la salida de formación y en la de optimización que `main` con el mismo montaje. Las otras 4: Madrid y Málaga cambian (ver a); La Rioja y Toledo fallan antes de la formación, en `main` y aquí. |
| (c) caso imposible a propósito | `tests/test_t666_formacion_global.py`: «enclave bajo el suelo» (certificado local) y «reparto global» (ciudad entre dos pueblos con un solo mixto: núcleo R-POB-SUELO + R-POB-TECHO + R-CONTIG). |
| (d) tiempos | tabla siguiente |

| provincia | formación de hoy | formación global | detalle |
|---|---|---|---|
| Málaga | 15,7 s (salida inválida) | 117-320 s según la carga; 205 s en el camino real con la sonda | nivel 1 ¼: 2 iteraciones, 1 corte |
| Madrid | 348 s (se para) | 565 s (nivel 1 ½: 75 s, 1 iteración; nivel 2 y restos: 490 s) | camino real: 907 s de formación (rápida parada + global); optimización `hard=0`, 0 violaciones |
| las otras 48 | sin cambio | no entra; la sonda solo en Álava y Murcia (+5-10 s) | |

Sin la exención de Fuengirola, Málaga sale con certificado en 30 s: Fuengirola (84.857) solo linda con Mijas (94.320)
y Benalmádena (78.787), ambos indivisibles. Es exactamente la clase «enclave bajo el suelo» del paso 0. La exención
D-6 pasa a tener prueba.

## Parches de clase a (inventario T-667, #1216) → parte de la versión → test
| parche | qué lo resuelve | test | estado |
|---|---|---|---|
| P33-P35 (alivio de residuos, dos saltos, núcleo extra) | nivel 1 + nivel 2: el trozo y los núcleos se deciden juntos | `test_factible_da_plan_valido` | Málaga (P34) resuelto sin alivio; Murcia y Alicante siguen hoy por la vía rápida y su retirada exige medirlas con la global pedida |
| P36 (unidad `:F`) | nivel 2 (el trozo ya sale del tamaño justo) | ídem | se conserva mientras la vía rápida sea la de defecto (Álava la usa) |
| P37 (cadena de reintentos de núcleos) | nivel 1 + nivel 2 | ídem | ídem |
| P38-P41, P56 (reparación en la optimización) | entra la global cuando la optimización no repara | `EntradaCondicional` | ídem |
| P42 (exacto sin exenciones ni K grande) | la formación global admite exenciones de suelo por municipio y cualquier K | `test_exencion_declarada_de_suelo_es_entrada_no_relajacion` | hecho |
| P01-P07, P13, P15, P16, P21, P22, P25-P29, P57 (umbrales y exenciones sin prueba) | paso 0 + nivel 1 dan el certificado o el mapa con reglas nominales | `test_enclave_…`, `test_un_solo_mixto_…` | pendiente: medir cada territorio con la regla nominal (fase 2, P80) |
| P23 (Fuengirola, clase b) | paso 0: certificado «enclave bajo el suelo» sin la exención | medido en local (30 s) | prueba aportada |

## Límites conocidos (objeción D-216)
- Islas con exenciones por partición: la global no aplica y se conserva la vía rápida (`FORMACION_GLOBAL_NO_APLICA`).
  Va en la fase siguiente: componentes físicos (página D-266, punto 2).
- La decisión de entrar depende de la optimización (sonda). La huella de la capa de formación incluye Deslinde, pero
  no el código de la optimización: si cambia la optimización, un punto de control de formación no se invalida solo.
- El modelo admite un único trozo mixto por municipio partido (regla de hoy). El peldaño «segundo mixto» de la
  escalera exigirá otra versión del modelo.
