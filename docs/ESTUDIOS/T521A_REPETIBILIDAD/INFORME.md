# T-521a — Repetibilidad de M04-M05 con datos de 2025 (línea base de T-666)

- **Resultado.** 49 provincias en alcance (52 menos nac28 Madrid, nac29 Málaga y nac43 Tarragona, ya medida en T-652). 46 medidas: **46 con la misma huella en las 5 ejecuciones, 0 distintas**. 3 no medibles (abajo).
- **Uso.** Línea base de «misma huella» para T-666: el motor nuevo debe dar, en las 46, las huellas de `HUELLAS.csv` (columnas `huella_m04`, `huella_m05`) con el mismo método y los mismos datos.
- **Motor.** El de `main` en f7249e67 (sin tocar código). Datos 2025 rematerializados con `herramientas/contrato_m01_desde_paquete.py` (T-629).
- **Fichero.** `HUELLAS.csv`: provincia, repetición (1-5), huella M04, huella M05, huella del informe M05, motor, commit.

## No medibles (fallan antes de la primera pasada de M04/M05)

- nac25: M02 «pasarela inválida: bridge endpoint does not exist».
- nac35: M04 INCOMPATIBLE_ATOMIC_POPULATION provincia 35-G01: nodes=78 k=1 pop=166878 floor=99581.49 cap=164016.58 required_singletons=0 hard_valid_singletons=0 reason=PROVINCE_POPULATION_OUTSIDE_K_HARD_RANGE.
- nac47: M04 «invalid administrative component source binding» (present False, declared None).

Son fallos de datos o contrato, no de repetibilidad: T-666 no puede compararlos hasta que se resuelvan.

## Avisos (cómo se prepararon los datos; hay que repetirlo igual para comparar)

1. El paquete de fuentes no es el de P11: población real del CSV nacional (`inputs/partes`) con un seccionado sintético dentro del paquete (el M01 lee el seccionado real `inputs/seccionado_2025.zip`). El contrato se rematerializó con la herramienta de T-629.
2. El CSV 65034 se normalizó a mano: separador ';', id de sección = los 10 primeros caracteres del campo, solo periodo 2025 / Total / Todas las edades, y sin las 338 filas vacías (secciones sin dato 2025, ausentes del seccionado; con ellas M01 para con POPULATION_MISSING o POPULATION_WITHOUT_GEOMETRY). Lo que haga P21 con el CSV real puede diferir.
3. M01-M03 se ejecutaron una vez por provincia; solo M04+M05 se repitieron 5 veces.
4. Huella = sha256[:16] del GeoJSON descomprimido (M04 y M05); no es la huella de código de `huella_checkpoint_m05`. La del informe M05 es el sha256[:16] del JSON con claves ordenadas.
5. Ejecución local con `requirements.lock`, en copia del repo; 2 provincias en paralelo.

## Tabla (5 ejecuciones por provincia)

| provincia | huella M04 (x5) | huella M05 (x5) | informe M05 (x5) | iguales |
|---|---|---|---|---|
| nac01 | c330a20a09edc9ff x5 | d326719f93b36049 x5 | 16de521bd6eaf6b4 x5 | sí |
| nac02 | a8805e12e07eb7a2 x5 | 5f83c010eba95e3c x5 | 4ff9d3eb88989d92 x5 | sí |
| nac03 | 2d498d38adbde43a x5 | 32e1a6e219640340 x5 | 5482c279034c41ea x5 | sí |
| nac04 | 70f1eadbba38841c x5 | 5bd18f4f7bb8fe6e x5 | 75c6de8942691dd9 x5 | sí |
| nac05 | e2f43ba84bffa692 x5 | afdd015d192e800b x5 | ee569e7b8b9fb536 x5 | sí |
| nac06 | 780116769057501f x5 | 9932d0c72e8ee8bb x5 | 045706bbfb655746 x5 | sí |
| nac07 | 2293072bb414d615 x5 | e79a7a484ece7e72 x5 | 8562c5d33a68f7cd x5 | sí |
| nac08 | 491f7e2843f3e345 x5 | 51ade9195fb45c60 x5 | 12f74758a450d51e x5 | sí |
| nac09 | 39058774c4d807ce x5 | fca8792e32cdbc9a x5 | fc0dd39a4477f30d x5 | sí |
| nac10 | c3631d9b8ea76652 x5 | 90bd0925e7e42f15 x5 | 176654fac2285bb0 x5 | sí |
| nac11 | 08b5d492c114083c x5 | 6c03029178dfa637 x5 | f6bd8e47d5301533 x5 | sí |
| nac12 | cb307c9dd9f42792 x5 | 083c5deb3a6f3731 x5 | 7ae85410c0fc0b62 x5 | sí |
| nac13 | 6495f73b2d8e50fd x5 | 46ee4e9c6331ef4b x5 | 075b13dd0ddbacb2 x5 | sí |
| nac14 | 466ac5ff1ee020e1 x5 | 647c6c140d485b24 x5 | dfe28c3409ef5be8 x5 | sí |
| nac15 | 01f12973a8524c48 x5 | d3807f5d5def7dc6 x5 | 7f19bf953086392e x5 | sí |
| nac16 | 52edf8dc219e176e x5 | 21eb0a7c9375a5e6 x5 | 639ced39e917f7fd x5 | sí |
| nac17 | 3952642b8fdbd836 x5 | 3d1a657f2d5608e5 x5 | a075c16818fca7f0 x5 | sí |
| nac18 | cdcf2d2782930c38 x5 | 5e8d8815d75e1af0 x5 | b484518047c5e6d2 x5 | sí |
| nac19 | 00c183eb974ae1dd x5 | de647718072edbfd x5 | f098577232f8d606 x5 | sí |
| nac20 | d5f87f38b25dde97 x5 | 0976474cd1b1b02d x5 | 945a11ef13596bf7 x5 | sí |
| nac21 | 02c9a0e5c6dccbae x5 | 08fb0c24f2a52d5a x5 | bb72a70a36ab0e2b x5 | sí |
| nac22 | 8d839fff4ae8bb54 x5 | 75a52378b0736882 x5 | 8a60a6fea726f97a x5 | sí |
| nac23 | 480d7bd3f7859201 x5 | 0b6a3518f076e50c x5 | a7bfaf14446d7de6 x5 | sí |
| nac24 | a93af10ff21692a5 x5 | 244a98afffd060b0 x5 | 40e863a171fc71b7 x5 | sí |
| nac25 | — | — | — | NO MEDIBLE (FALLA_02) |
| nac26 | efb49fe1132d78fb x5 | b2cf31a4a8ec42ab x5 | 13ca2dad6b3dead0 x5 | sí |
| nac27 | c1b0ccfad16a7f25 x5 | 3c96a7506df472f5 x5 | 6a7065c40e25e67e x5 | sí |
| nac30 | ed17521a5583b88d x5 | 275c2730d5339075 x5 | 86bfaccc28fd625a x5 | sí |
| nac31 | 0497e4e92fb7d15c x5 | f59074e8498b9b23 x5 | ac05c4daa6b11df3 x5 | sí |
| nac32 | 5180d31333c01271 x5 | d1765a459bdbe08b x5 | cff927d52c3532a5 x5 | sí |
| nac33 | 04c02d2cbbf1533c x5 | 2a1cb4b44db033aa x5 | 1af12fe6a657f491 x5 | sí |
| nac34 | 628b64056b1fb57f x5 | 7063ba0f84f6cc09 x5 | 905ba51dad9327b2 x5 | sí |
| nac35 | — | — | — | NO MEDIBLE (FALLA_04_run1) |
| nac36 | c716f396215d6cc3 x5 | 5fc87d03d8b1154c x5 | dd67425f1b52b5af x5 | sí |
| nac37 | 758fe51a1d3bbd6e x5 | 1e1e208398dbced8 x5 | ee3d4de859fb27fb x5 | sí |
| nac38 | 3b094a7d84d0d65e x5 | fa902afe5310fe19 x5 | db93a9aa5ef80620 x5 | sí |
| nac39 | 34822a9727227663 x5 | 354e21592f48740a x5 | af96761e4246b5c2 x5 | sí |
| nac40 | eb36a058c61e08b8 x5 | 452c18848036edbe x5 | 372e7d1b91880ff3 x5 | sí |
| nac41 | c15ef2befa249713 x5 | 935f85765f346efb x5 | bfc5a067bfa3b62e x5 | sí |
| nac42 | 5fe36c67734acb16 x5 | 81ba916dee72fb22 x5 | 316dbcd404915aab x5 | sí |
| nac44 | d223450e190d604e x5 | c526fd410a63e33b x5 | 69cead08367eb36f x5 | sí |
| nac45 | b4614ecdf81dd942 x5 | 9f529c3136deea23 x5 | 075b88d22ef0e2fe x5 | sí |
| nac46 | 390883328ef5796b x5 | c2bc6de3c40366f8 x5 | c879f782c119a986 x5 | sí |
| nac47 | — | — | — | NO MEDIBLE (FALLA_04_run1) |
| nac48 | 853dd86d02ce3f08 x5 | bf3ecd27cb0d82be x5 | 9bd3fbeacf17f1da x5 | sí |
| nac49 | 089ed1d1c4f9f716 x5 | 8927ba5853535c99 x5 | e83065465012c43e x5 | sí |
| nac50 | b65bb545bbfb6212 x5 | 6a04db925851dd74 x5 | 9e9e1e3d57bba53c x5 | sí |
| nac51 | e7d7434b72624309 x5 | 414e2489aae30a30 x5 | 255e531ebdfa40e1 x5 | sí |
| nac52 | c208dcc26fa12ed7 x5 | 59e5feeee0ceee8a x5 | 95b03c577ea1385f x5 | sí |

