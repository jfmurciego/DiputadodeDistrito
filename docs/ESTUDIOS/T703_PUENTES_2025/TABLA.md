# T-703 · Puentes de los contratos nac*_2025 frente al seccionado 2025

52 contratos; 20 declaran puentes (28 en total): 27 casan, 1 corregidos, 0 sin correspondencia.

Fuentes (cada una con su sha256):

- Espejo INE OGC, edición 2025, release `fuente-ine-ogc-secciones-2025`; manifiesto `orchestracion/espejo_ine_ogc_secciones.json` sha256 `613b44a48dfaa5ec29f2956b9a7432214a31efb1fc8dd1ccf105094bb5432dd6` (52 piezas verificadas una a una, 36554 secciones).
- Tabla de equivalencia INE 2023→2026: `configuracion/equivalencia_seccionado_ine_2026_a_2023.csv` sha256 `d57d5fcfd80372b4842edc914bd43f89a655c91f996d4bd8bbceb5fd6fbfb35e`; umbral de peso de área 0.95 (declarado en su JSON).

| territorio | puente (u – v) | tipo | estado | extremos 2025 | acción | clase T-667 | naturaleza |
|---|---|---|---|---|---|---|---|
| nac03 Congreso Alicante | 0309907006 – 0309907004 | municipal_discontinuity | casa | 0309907006 – 0309907004 | ninguna | P30 · b | hecho geográfico |
| nac06 Congreso Badajoz | 0604405005 – 0604405003 | same_municipality_exclave | casa | 0604405005 – 0604405003 | ninguna | P30 · b | hecho geográfico |
| nac06 Congreso Badajoz | 0604405006 – 0604405004 | same_municipality_exclave | casa | 0604405006 – 0604405004 | ninguna | P30 · b | hecho geográfico |
| nac07 Congreso Baleares | 0702401001 – 0702602001 | maritime_group | casa | 0702401001 – 0702602001 | ninguna | P10 · b | hecho geográfico |
| nac09 Congreso Burgos | 0910901001 – 0921904001 | administrative_enclave | casa | 0910901001 – 0921904001 | ninguna | P30 · b | hecho geográfico |
| nac09 Congreso Burgos | 0922301001 – 0941401001 | cartographic_gap | casa | 0922301001 – 0941401001 | ninguna | P31 · c | parche |
| nac09 Congreso Burgos | 0915401001 – 0933001001 | cartographic_gap | casa | 0915401001 – 0933001001 | ninguna | P31 · c | parche |
| nac13 Congreso Ciudad Real | 1301701001 – 1304901001 | administrative_exclave | casa | 1301701001 – 1304901001 | ninguna | P30 · b | hecho geográfico |
| nac17 Congreso Gerona | 1709401001 – 1714101003 | administrative_enclave | casa | 1709401001 – 1714101003 | ninguna | P30 · b | hecho geográfico |
| nac20 Congreso Guipúzcoa | 2006401001 – 2006402001 | municipal_discontinuity | casa | 2006401001 – 2006402001 | ninguna | P30 · b | hecho geográfico |
| nac21 Congreso Huelva | 2102502002 – 2102502001 | administrative_bridge | casa | 2102502002 – 2102502001 | ninguna | P30 · b | hecho geográfico |
| nac25 Congreso Lérida | 2523401002 – 2523403001 | administrative_component | corregido | 2523401002 – 2523401002 | retirar (los dos extremos son ya la sección 2523401002) | — · — | parche |
| nac29 Congreso Málaga | 2909401015 – 2909403005 | administrative_bridge | casa | 2909401015 – 2909403005 | ninguna | P30 · b | hecho geográfico |
| nac30 Congreso Murcia | 3003008005 – 3003008002 | municipal_discontinuity | casa | 3003008005 – 3003008002 | ninguna | P30 · b | hecho geográfico |
| nac30 Congreso Murcia | 3003501007 – 3003501005 | municipal_discontinuity | casa | 3003501007 – 3003501005 | ninguna | P30 · b | hecho geográfico |
| nac31 Congreso Navarra | 3120301001 – 3113501001 | administrative_enclave | casa | 3120301001 – 3113501001 | ninguna | P30 · b | hecho geográfico |
| nac31 Congreso Navarra | 3107601002 – 3107601001 | municipal_exclave | casa | 3107601002 – 3107601001 | ninguna | P30 · b | hecho geográfico |
| nac34 Congreso Palencia | 3403201001 – 3413501001 | administrative_exclave | casa | 3403201001 – 3413501001 | ninguna | P30 · b | hecho geográfico |
| nac34 Congreso Palencia | 3424201001 – 3412101001 | administrative_exclave | casa | 3424201001 – 3412101001 | ninguna | P30 · b | hecho geográfico |
| nac35 Congreso Las Palmas | 3502401010 – 3502401001 | maritime_group | casa | 3502401010 – 3502401001 | ninguna | P10 · b | hecho geográfico |
| nac36 Congreso Pontevedra | 3690101003 – 3606103002 | island_administrative_bridge | casa | 3690101003 – 3606103002 | ninguna | P32 · b | hecho geográfico |
| nac36 Congreso Pontevedra | 3600601002 – 3600601001 | municipal_discontinuity | casa | 3600601002 – 3600601001 | ninguna | P30 · b | hecho geográfico |
| nac38 Congreso Santa Cruz de Tenerife | 3803601001 – 3803701001 | maritime_group | casa | 3803601001 – 3803701001 | ninguna | P10 · b | hecho geográfico |
| nac38 Congreso Santa Cruz de Tenerife | 3803601001 – 3804801001 | maritime_group | casa | 3803601001 – 3804801001 | ninguna | P10 · b | hecho geográfico |
| nac39 Congreso Cantabria | 3910101001 – 3903001001 | administrative_exclave | casa | 3910101001 – 3903001001 | ninguna | P30 · b | hecho geográfico |
| nac46 Congreso Valencia | 4620101001 – 4604101001 | administrative_enclave | casa | 4620101001 – 4604101001 | ninguna | P30 · b | hecho geográfico |
| nac47 Congreso Valladolid | 4713401001 – 4718301001 | administrative_exclave | casa | 4713401001 – 4718301001 | ninguna | P30 · b | hecho geográfico |
| nac48 Congreso Vizcaya | 4807401002 – 4807501001 | administrative_exclave | casa | 4807401002 – 4807501001 | ninguna | P30 · b | hecho geográfico |
