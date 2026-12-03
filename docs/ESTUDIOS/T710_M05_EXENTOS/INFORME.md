# T-710 · M05 equilibra entre sí los distritos exentos de suelo

Rama `t710-m05-exentos`, desde `t666c-deslinde-m01-m02-p31` (`2af7afab`, PR #1295: Las Palmas con techo general 1,15).
Decisión del propietario: «los distritos exentos también se equilibran entre sí».

## Qué pasaba

El objetivo canónico de M05 (`ddd_core/m05_opt_engine_v741.py`) es lexicográfico: violaciones duras, magnitud dura,
distritos fuera de tolerancia, máximo desvío y error cuadrático, todo frente al objetivo general. En 35-G01 (Lanzarote y
La Graciosa, 2 distritos exentos de suelo, 1,424 cuotas) el reparto de M04 es 0,953 / 0,471: un distrito dentro de la
tolerancia general y otro fuera. Cualquier movimiento que acerque los dos deja a ambos fuera de ±15 % del objetivo
general, así que el recuento «fuera de tolerancia» lo rechazaba antes de mirar el desvío: `greedy=0`, `max_rel_dev=0,529`.

## Qué cambia (motor base 7.4.5 → 7.4.6)

Los distritos de una partición de `validation.population_floor_exempt_partitions` tienen como objetivo la media de su
partición (población de la partición / distritos de la partición), si la partición tiene más de un distrito. Con K=1
(Menorca en nac07; 07-C03 en aut04; 35-C04, 38-C02 y 38-C04 en aut05) no hay nada que equilibrar: el distrito conserva
el objetivo general, también para el ámbito inicial del recocido, y el resultado es el de 7.4.5
(`test_particion_exenta_k1_igual_que_745`). Fuera de tolerancia (misma tolerancia relativa),
máximo desvío y error cuadrático se miden frente a ese objetivo, en el voraz, en el recocido y en las provincias activas.
El resto de distritos conserva el objetivo general con los mismos números en coma flotante: sin particiones exentas de
suelo el objetivo es idéntico al de 7.4.5 (test `test_sin_particion_exenta_igual_que_745`). La exención municipal (Beniel y
similares) no cambia. El informe M05 añade `floor_exempt_partition_balance` (objetivo local y desvío declarado). El
estado final que recalcula el wrapper (`objective_final`, `districts_outside_tolerance`) sigue midiendo frente al objetivo
general.

## 35-G01 (Las Palmas)

| | distrito 8 | distrito 9 | desvío local máx. |
|---|---|---|---|
| antes (7.4.5) | Arrecife, San Bartolomé, Tías: 0,953 | Haría, Teguise, Tinajo, Yaiza: 0,471 | 33,8 % |
| después (7.4.6) | Arrecife, San Bartolomé: 0,768 | Haría, Teguise, Tías, Tinajo, Yaiza: 0,656 | **7,87 %** |

Media de la partición: 0,712. El 0,71/0,71 no es alcanzable: las unidades de M04 son municipios enteros y Arrecife solo
ya es 0,600. Con municipios enteros y contigüidad (fuerza bruta en el test), 7,87 % es el óptimo. Llegar más cerca
exigiría partir municipios (atomicidad: decisión del propietario).

## Huellas (`huellas_t710.csv`)

Mismo entorno para base y rama (CPython 3.13 de la sesión, `requirements.lock` + `requirements-exacto.lock`,
`PYTHONHASHSEED=0`), entradas con `entradas2026.py` (contrato `_2026`), M04 una vez y M05 con el código de la base
(`git worktree` de `2af7afab`) y de la rama; se compara el GeoJSON M05 descomprimido (`medir.sh`). La base da en nac35
`56163a22699a9ffa`, la misma huella de optimización que el informe de T-666c.

- **Solo cambia nac35.** nac07 (Ibiza y Formentera, 07-G01) tiene particiones exentas de suelo pero ya estaba
  equilibrado (0,776 / 0,632; 10,3 % de la media local) y no cambia. Las de exención municipal (nac08, nac11, nac29,
  nac30, nac36) no cambian.
- 50 de 52 medidas: 49 iguales y nac35 distinta. nac28 (Madrid) necesita la formación global de Deslinde en M04 (~45 min
  en local, con `requirements-exacto.lock`) y su M05 es igual (`75c6bb1a…`). nac26 y nac45 no montan sus entradas (igual que
  en T-666c); no tienen particiones exentas de suelo, así que su objetivo es idéntico al de 7.4.5.
- Comunidades con particiones exentas (aut04 Baleares, aut05 Canarias): no se montan en la sesión cloud (seccionado
  2023/2024 fuera del espejo). Pueden cambiar en sus particiones exentas con más de un distrito (aut04: 07-C02 y 07-C04;
  aut05: 35-C02 y 38-C01), por la misma razón. Son condición de fusión.

## Modo de la 00

Cambia M05 (`ddd_core/m05_opt_engine_v741.py`, en la huella M05): invalida los checkpoints M05/M06; la P00 siguiente,
«Desde el principio». No se fusiona hasta que acaben las 52 provincias (D-276).
