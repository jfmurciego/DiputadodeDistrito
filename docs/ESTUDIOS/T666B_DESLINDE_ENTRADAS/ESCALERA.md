# T-666b · PR-3 · Deslinde 1.7: escalera D-268 y modelo 2.0 (dos mixtos)

Fecha: 2026-12-02. Base: la PR-2. No se ha lanzado ningún workflow. Entradas y entorno de
`../T666_DESLINDE_FORMACION_GLOBAL/comparacion/LINEA_BASE.json` (montaje C, `medicion_t666b`).

## Qué hace
- **Modelo 2.0** (`formacion.py` 1.2.0, MODELO 2.0.0). Un municipio partido puede tener dos trozos mixtos si el contrato
  lo admite (`max_mixed_districts_per_split_municipality: 2`) o si lo da el peldaño ④.
  - En el nivel 1 se representa con un nodo gemelo opcional `m#2`: va en otro distrito (`lab[m] < lab[m#2]`), suma su
    población al trozo, cuenta en la disciplina (j + trozos) y tiene su propia cota de tránsito.
  - En el nivel 2, los trozos de un mismo municipio se eligen disjuntos, y el resto se reparte cuando están todos.
  - El segundo trozo se escribe `:R2`.
  - Sin gemelos, el modelo es el 1.0 tal cual. Con max_mixtos = 2 ya no falla cerrado; el límite está en > 2.
- **Escalera** (`formar(..., escalera=True)`). Un peldaño solo con el certificado del anterior, solo en su unidad y en
  orden (el primero que resuelve):

  | certificado | peldaño | unidad | relajación (la acepta `validar`, y solo esa) |
  |---|---|---|---|
  | enclave bajo el suelo | ① | el municipio del enclave | su distrito, exento de suelo |
  | indivisible sobre el techo | ② | ese municipio | su distrito, exento de techo y de R-MUN-MIN |
  | reparto global | ③ | el indivisible más pequeño junto a la zona del certificado que hace factible el nivel 1 (o que lo hace con su segundo mixto) | se puede partir (R-MUN-MAX) |
  | reparto global, ③ agotado | ④ | el partido de la zona con más población cuyo segundo mixto lo hace factible | dos mixtos (R-MUN-MIXTOS) |

  Cada uso queda en `informe.escalera` y en el certificado, con la clase y la lectura del certificado que lo justifica.
  Como mucho, 8 peldaños por provincia y 24 unidades probadas por peldaño; si se agotan, el certificado dice
  `escalera_agotada`.
- **M04** (adaptador 1.3.0, opción A del Coordinador). Si la escalera llega a un plan, ese plan **no es la salida de M04**:
  se guarda aparte (`*_m04_plan_escalera.geojson.zip` y su informe), y M04 para con `FORMACION_GLOBAL_CERTIFICADO`, el
  certificado y los peldaños. Que M05, M06 y el validador acepten los peldaños ②–④ es T-687.

## Medición con la regla nominal (sin el parche; formación global forzada sobre una copia del contrato)
`medir_escalera.py`, sobre las cachés M01-M03 del montaje C.

| parche | provincia | sin el parche | resultado | tiempo |
|---|---|---|---|---|
| P23 Fuengirola | Málaga (nac29) | sin exención | certificado «enclave bajo el suelo» → ① en Fuengirola → **plan válido** (guardado aparte) | 134 s |
| P26 San Fernando | Cádiz (nac11) | sin exención | «enclave bajo el suelo» → ① en San Fernando → **plan válido** | 8 s |
| P06 techo 1,16 | Cádiz (nac11) | techo 1,15 | «reparto global» → ③ en Puerto Real (elegido porque basta con su segundo mixto) → ④ en Puerto Real → **plan válido** con 2 relajaciones. Antes de la corrección del orden ③→④ en la misma unidad, la escalera partía 4 municipios (209 s) | 1.650 s |
| P28 Mogán | Las Palmas (nac35) | sin exención | **plan válido sin escalera**: la exención no hace falta | 79 s |
| P07 techo 1,28 | Baleares (nac07) | techo 1,15 | **plan válido sin escalera**: el techo de 1,28 no hace falta | 59 s |
| P25 Cornellà | Barcelona (nac08) | sin exención | sin solución en el presupuesto (el nivel 1 por municipios no cierra en 120 s deterministas): no es certificado; se conserva la formación rápida | 1.369 s |
| P27 Cangas | Pontevedra (nac36) | sin exención | sin solución en el presupuesto (ídem): no es certificado | 141 s |
| P24 Águilas | Murcia (nac30) | sin exención | certificado «reparto global» (R-POB-SUELO + R-POB-TECHO + R-CONTIG), escalera agotada: ningún ③ ni ④ resuelve. Sin la exención no hay mapa con las reglas nominales | 2.455 s |

## Tabla parche → parte de la versión → test (inventario T-667: P01-P07, P21-P29 y P43)
| parche | clase T-667 | parte que lo cubre | test o medición | estado |
|---|---|---|---|---|
| P01-P04 atomicidad 1,25 / 1,5 (aut01, aut09, aut16, aut10) | a | peldaño ③ por unidad, en lugar de bajar la atomicidad de toda la comunidad | `test_peldanos_3_y_4_en_orden` | sin medir: el seccionado de aut09, aut10 y aut16 no se puede bajar desde la nube; aut01, para T-666c |
| P05 suelo 0,50 de Melilla (aut19) | a | la escalera no fija umbrales: hace falta el certificado de suelo mínimo | — | sin medir (seccionado INE 2023) |
| P06 techo 1,16 de Cádiz | a | escalera ③ y ④ | medición de arriba | con 1,15 solo hay plan con ③ y ④ en Puerto Real: P06 no se retira sin T-687 |
| P07 techo 1,28 de Baleares | a | formación global con islas | medición de arriba: plan con 1,15 | retirable (frase del propietario) |
| P21 cuatro municipios de Andalucía | a | peldaño ① | `test_peldano_1_enclave` | sin medir (aut01, para T-666c) |
| P22 Beniel (aut14) | a | ① / formación global | — | sin medir (seccionado INE 2023) |
| P23 Fuengirola | b | peldaño ① con certificado | medición: certificado «enclave bajo el suelo» | se queda, ahora con certificado (D-6 probado) |
| P24 Águilas | b | certificado «reparto global» | medición de arriba | se queda, ahora con certificado de que hace falta (ver límite) |
| P25 Cornellà | a | formación global | sin solución en el presupuesto | se queda hasta la escala por descomposición (D-266 punto 4) |
| P26 San Fernando | a | peldaño ① con certificado | medición: «enclave bajo el suelo» | pasa a b con certificado |
| P27 Cangas | a | formación global | sin solución en el presupuesto | se queda hasta D-266 punto 4 |
| P28 Mogán | a | formación global | medición: plan sin la exención | retirable (frase del propietario) |
| P29 copias en `congreso350_*` | a | siguen a su original | sin medir (seccionado INE 2023) | se retiran o certifican a la vez |
| P43 canal D-66 | c | peldaño ④ y modelo 2.0 | `test_un_mixto_certificado_dos_mixtos_plan`, `test_peldanos_3_y_4_en_orden` | el canal queda sustituido; retirar `excepcion_d66.py` va aparte |

## Límite conocido (objeción D-216)
① solo se aplica tras un certificado **local** de enclave (paso 0). En Murcia el enclave es conjunto: {Águilas, Lorca}
llega al suelo sin pasar del techo y {Puerto Lumbreras, Lorca} también, pero no las dos cosas a la vez. El paso 0 no lo
ve, el certificado sale «reparto global» y la escalera pasa a ③ y ④, que no resuelven. ① sobre Águilas, que es lo que
declara el contrato, sí resolvería. Arreglo propuesto para la sucesora: ante un «reparto global», probar antes ① en los
indivisibles bajo el suelo del núcleo. El núcleo por unidades se obtiene con asunciones por municipio en el nivel 1
(`sufficient_assumptions_for_infeasibility` de CP-SAT), no probando uno a uno. ③ cuesta mucho en Murcia (24 pruebas).

## Criterio de aceptación del planificador
Ningún territorio que hoy pasa puede parar con `FORMACION_GLOBAL_CERTIFICADO`.
- Comunidades montables (aut01, aut02, aut07 y aut11): M04+M05 con el código de `main` y con la rama. **4 de 4 huellas
  iguales**, sin ningún certificado.
- Las 52 provincias (montaje C): medición lanzada con la rama en 0231bae8; quedó sin terminar al relevar la sesión. **La
  repite la sucesora** con `montaje_c_m01_m05.sh` (las PR-1 y PR-2 dieron 52 de 52 iguales). La escalera solo entra
  cuando hay certificado, y hoy ninguna de las 52 lo da.

## Tests
`tests/test_t666b_escalera.py`:
- el modelo 2.0 con un mixto da certificado y con dos da plan;
- la escalera: ①, ②, y ③ seguido de ④;
- escalera agotada;
- el adaptador M04 no escribe la salida;
- determinismo.

`tests/test_t666_formacion_global.py` 1.2.0: fuera de alcance queda > 2 mixtos.
