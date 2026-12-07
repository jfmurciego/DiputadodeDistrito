# T-666c · Parches del inventario T-667 frente a Deslinde 1.7

Fuente: `docs/ESTUDIOS/T667_INVENTARIO_PARCHES/INVENTARIO.md` (PR #1216). Solo se retira lo que Deslinde 1.7 ya absorbe
sin hacer parar un territorio que hoy sale (D-275). Los umbrales solo cambian por decisión: P08 lo retira el
Planificador por D-268 (nunca umbrales por territorio).

## Retirados en esta PR

| parche | qué se retira | regla de Deslinde que lo sustituye | test que lo demuestra |
|---|---|---|---|
| P20 | Exención de techo de Lanzarote y La Graciosa (35-G01, `nac35_2026.yaml`, D-83, T-235) | `deslinde.componentes`: clase «entre suelo y techo», peldaño ① en el orden de D-268 (2 distritos exentos de suelo, 0,712 de la media), no ② (1 distrito exento de techo, 1,424). D-268 deroga D-83 (D-275) | `test_t666b_componentes.Clasificar.test_isla_entre_peldano_1_aunque_se_desvie_mas`; `test_exencion_techo_particion.ContratoLasPalmas2026.test_sin_exencion_de_techo`; medición nac35 en dos entornos: `hard=0` |
| P09 (solo Las Palmas) | Reparto 8/1/1 de la política y de los dos contratos de nac35 | `deslinde.componentes.repartir` (reparto exacto por componentes) y `comprobar_declarado`: 7/1/2 | `test_generar_provincias_congreso.test_owner_fixed_island_apportionment`; `test_exencion_techo_particion.ContratoLasPalmas2026.test_reparto_7_1_2_y_lanzarote_exenta_de_suelo`; `_hard_partition_spec` del resolver acepta los dos contratos |
| P08 | Techo provincial 1,40 de Las Palmas (política y los dos contratos de nac35) | Reparto exacto 7/1/2 con ① (Lanzarote y La Graciosa, 2 distritos exentos de suelo): ningún distrito necesita pasar del techo general. D-268: nunca umbrales por territorio (decisión del Planificador, 03-12) | `test_exencion_techo_particion.ContratoLasPalmas2026.test_techo_general_del_congreso`; nac35 con 1,15 en dos entornos: `hard=0`, Gran Canaria 0,968-1,095 |
| — (no inventariado) | Exención de suelo de 35-C02 en `territory_contract` de nac35 (Fuerteventura, 1,10 de la media: no la necesita; la decisión hablaba de Lanzarote) | El mismo reparto exacto: Fuerteventura cabe con 1 distrito | `test_reparto_7_1_2_y_lanzarote_exenta_de_suelo` (C01 y C02 entre suelo y techo) |

La regla P09 (reparto por isla declarado por el propietario) se queda, con el valor 7/1/2.

## Absorbidos por Deslinde 1.7, pero no se retiran en esta PR

| parche | regla de Deslinde | test o medición | por qué se queda |
|---|---|---|---|
| P31 enlaces `cartographic_gap` de Burgos (nac09 2025 y 2026, congreso350_burgos, aut07) | `entradas.normalizar_huecos`, ya conectada en M02 7.5.0 | `test_t666c_entradas_m01_m02.HuecosP31M02`; P31 medida con la ruta de M02 en 56 de 71 | **pendiente de P31**: 15 comunidades sin su seccionado 2023/2024 accesible (T-683c) |
| P43 canal D-66 | modelo 2.0 (dos mixtos) y peldaño ④ | `test_t666b_escalera.test_un_mixto_certificado_dos_mixtos_plan`, `test_peldanos_3_y_4_en_orden` | `excepcion_d66.py` sigue como guarda: `competicion.py` rechaza un contrato que declare la excepción. Quitarla toca Deslinde y `ddd_motor2` (otra huella) |
| P23 Fuengirola, P24 Águilas, P26 San Fernando | peldaño ① con certificado | `test_peldano_1_enclave`, `test_peldano_1_enclave_conjunto`; mediciones de T-666b | Sin la exención, M04 para con `FORMACION_GLOBAL_CERTIFICADO` hasta T-687: D-275 prohíbe que un territorio que hoy sale pase a parar |
| P06 techo 1,16 de Cádiz | peldaños ③ y ④ | medición de T-666b | Igual que P23 (T-687) |
| P07 techo 1,28 de Baleares, P28 Mogán | formación global (plan sin el parche) | mediciones de T-666b | Retirables solo con la frase del propietario (techo y exención) |
| P11, P18, P19 | clases insulares | `test_isla_menor`, `test_isla_entre_peldano_1` | Clase b: quedan como regla, ahora probada |

Sin medir o sin solución en el presupuesto (no se tocan): P01-P05, P12-P17, P21, P22, P25, P27, P29.

## Compatibilidad añadida en esta PR (con caducidad)

| entrada | qué acepta | prueba | caduca |
|---|---|---|---|
| `T666C_M01_V720_BLOB_SHA1` = `b5d8e588…` | evidencia pre-M04 hecha con M01 7.2.0 | `test_t666c_entradas_m01_m02.EquivalenciaM01M02` (diff de código fijado por sha256: solo cambia la rama que paraba) | en la PR que active P31 |
| `T666C_M02_V740_BLOB_SHA1` = `bed5df93…` | evidencia pre-M04 hecha con M02 7.4.0 | ídem (solo añade huecos, que con la tolerancia en None son []) | en la PR que active P31 |
| evidencia sin `deslinde_entradas_git_blob_sha1` | solo si `entradas.py` es `18365a1f…` (P31 sin activar) | `test_resolver_acepta_la_evidencia_anterior_solo_con_esos_blobs` | al activar P31 cambia el blob y deja de valer sola |

Opción A del Planificador (03-12): con ella, las 34 preparaciones pre-M04 válidas en `main` siguen válidas; solo Las Palmas
(nac35) se rehace «Desde el principio» por su contrato.
