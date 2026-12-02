# T-652 · Madrid 2025: residuales encerrados y dos restos (estudio cerrado por D-265)

VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ANTERIOR: ninguna (fichero nuevo)

Estado: **sin decidir**. Por D-265 no se implementa (no hay PR; D-261 queda en suspenso). Es la base de T-666,
«Formación global en Deslinde». Rama: `m04-residual-encerrado-nac28`.

## 1. Fallo de partida
P00 run 46834486074, job 143337962518 (nac28, P24, fuentes 2025, «Ejecutar desde el principio»):
`M04: componente abierto sin cardinalidad factible provincia 28: {'units': 1, 'pop': 75363, 'kmin': 1, 'kmax': 0, 'ids': ['28:28074:R']}`.
M01-M03 en verde. Reproducido en local con el mismo mensaje (M04 266 s).

## 2. Causa
M04 parte cada municipio sobredimensionado por separado (núcleos cerrados `:U` + un resto abierto `:R`), sin mirar a
los vecinos. Padrón 2025: media 120.574, suelo 102.488, techo 138.660 (K=59). El sur metropolitano tiene ocho
municipios divididos contiguos (Madrid 28 núcleos; Leganés, Getafe, Alcorcón, Fuenlabrada, Móstoles, Alcalá y
Torrejón, uno cada uno).

| Caso | 2023 | 2025 |
|---|---|---|
| Leganés 28074:R | linda con los restos de Alcorcón, Fuenlabrada y Getafe | 75.363, rodeado por Leganés U1, Alcorcón U1 y Madrid U25: kmax 0 |
| Pozuelo 28115 (89.474) | el resto de Madrid lindaba solo con él | entre núcleos de Madrid; vecinos abiertos: Boadilla (+66.319 = 155.793) y Majadahonda (+73.662 = 163.136), los dos sobre el techo |
| Coslada 28049 (80.365) | — | su único vecino abierto es San Fernando; sin el resto de Madrid en el este queda bajo el suelo |

No hay cambio de seccionado ni de contrato: cambia la población (y con ella la media), y así la colocación de los núcleos.

## 3. Lo que se probó (en la rama, sin PR)
- **M04 7.6.9** (`ddd_core/m04_seed_engine.py`): tras el fallo «sin cardinalidad factible» con un `:R`, o ante una unidad
  abierta bajo el suelo que supera el techo con cualquier vecina, repite la formación forzando una pasarela abierta en
  el resto del municipio afectado. Leganés y Pozuelo pasan; luego Coslada queda bajo el suelo.
- **D-261 (dos restos)**: `m04_seed_engine_v7410.py` 7.4.19 acepta una lista de restos (`:R` y `:2:R`). La fachada
  convierte en segundo resto el núcleo de Madrid que linda con Pozuelo (`validation.large_capital_min_full_districts`,
  N=20, solo Madrid). Pozuelo + segundo resto = 138.202 (cabe), pero M05 deja 4 distritos fuera: Tres Cantos 54.506,
  Majadahonda 73.662, sierra 74.332 y sur 219.243.
- Tests: `tests/test_m04_residual_encerrado.py` (13); regresión M04 certificada, huellas y R015 en verde.

## 4. Estudio exacto (CP-SAT) y Deslinde
- Modelo (`cpsat_zona_libre.py`): unidades de la salida final de M04 con dos restos; distritos cerrados fijos (como en M05);
  180 unidades abiertas en 25 distritos abiertos, 426 aristas, 2.937.958 hab.; asignación booleana, suelo y techo,
  conexidad por flujo de una mercancía desde una raíz por distrito y ruptura de simetría (raíz = índice mínimo); pista
  con la solución de M05. OR-Tools 9.14.6206, 4 hilos.
- Resultado: **UNKNOWN a los 7.000 s**: ni solución ni certificado.
- Deslinde (`python -m ddd_motor2.competidor --sin-exhaustivo`, 110 s): gana el canónico, INVÁLIDO (4 duros); las 5
  cadenas GerryChain fallan con BASELINE_INVALID (rc 42), porque exigen partir de una formación sin violaciones duras.
- Parejas forzosas en la zona libre (`parejas_forzosas.py`): Tres Cantos solo con Colmenar Viejo (113.160; Colmenar es
  también el único acceso de la sierra), Coslada + San Fernando + resto de Torrejón (125.466), resto de Leganés con
  resto de Alcorcón, Pozuelo con el segundo resto de Madrid.

## 5. Málaga 2025 (T-657, diagnóstico; el arreglo pasó a otra sesión)
Distrito 10 = Fuengirola (84.857, eximida del suelo por D-6) + Benalmádena (78.787) = 163.644 > techo 137.324. El
resto de Málaga capital (119.415) queda al norte y al este, solo; los núcleos U2 y U3 tapan el oeste. Benalmádena y
Torremolinos (71.270) solo caben con Alhaurín de la Torre (45.324): las dos lo necesitan, así que sin secciones de
Málaga capital no hay solución. El detector de 7.6.9 no lo ve (es un conflicto de dos unidades por el mismo vecino).

## 6. Barrido de las 52 provincias (2025, motor de main 27f91dc, M04 + M05 canónico)
Limpias: 47. Fallan: nac28 (kmax 0) y nac29 (techo). Sin evaluar por el método (contrato de 2023 cambiado a 2025
a mano): nac25 (pasarela con un extremo del seccionado 2023), nac35 (falta la exención de techo T-235), nac47
(municipio no conexo sin acreditar).

## 7. Tiempos medidos (sesión cloud, 4 núcleos)
M01 4 s, M02 6 s, M03 2 s (nac28). M04: 266 s (main, falla), 505 s (7.6.9, un reintento), 769-787 s (dos reintentos).
M05 nac28: 86-200 s. CP-SAT: 7.001 s. Deslinde: 110 s. Barrido de 48 provincias M01-M05: ~20 min con 4 en paralelo.

## 8. Reproducir
```bash
bash inputs/partes/reconstruir_fuentes.sh
# población de Madrid 2025 (sin secciones históricas vacías)
unzip -p inputs/65034.csv.zip 65034.csv | awk -F'\t' '{v=$8; sub(/\r$/,"",v)} NR==1 || (substr($4,1,2)=="28" && $5=="Total" && $6=="Todas las edades" && $7=="2025" && v!="\"\"" && v!="")' > /tmp/p/65034.csv
(cd /tmp/p && zip -q 65034.csv.zip 65034.csv) && cp /tmp/p/65034.csv.zip inputs/65034_nac28.csv.zip
sed 's/2023/2025/g; s/^      sep: ;$/      sep: auto/; s#inputs/65034.csv.zip#inputs/65034_nac28.csv.zip#' \
  territorios/nac28/config/nac28_2025.yaml > territorios/nac28/config/nac28_2025_t.yaml
# D-261 (solo para la prueba de dos restos):
sed -i 's/^validation:$/validation:\n  large_capital_min_full_districts: 20/' territorios/nac28/config/nac28_2025_t.yaml
export PYTHONPATH=$PWD
for m in 01_preparar_base_territorial 02_construir_adyacencias 03_construir_grafo 04_generar_semillas 05_optimizar_distritos; do
  python modulos/$m.py --params territorios/nac28/config/nac28_2025_t.yaml; done
pip install ortools==9.14.6206
python -I docs/ESTUDIOS/T652_MADRID_RESTOS/cpsat_zona_libre.py $PWD 7000 /tmp/resultado.json
python -I docs/ESTUDIOS/T652_MADRID_RESTOS/parejas_forzosas.py $PWD
# Deslinde: venv /opt/ddd-gerrychain con requirements-gerrychain-m05.lock
DDD_RUN_ID=local PYTHONHASHSEED=0 python -m ddd_motor2.competidor --params territorios/nac28/config/nac28_2025_t.yaml --run-id local --sin-exhaustivo
```

## 9. Para T-666
- La formación debe ser global: colocar núcleos y restos sabiendo qué vecinos los necesitan (demanda de los municipios
  bajo el suelo y de las parejas forzosas), no municipio a municipio.
- GerryChain necesita una formación inicial válida: sin ella, Deslinde se queda en el canónico.
- El CP-SAT por flujo no basta a esta escala en 2 h: conviene descomponer (norte y sur), fijar primero las parejas
  forzosas o usar cortes de conexidad perezosos.
- Hueco aparte (T-653): el diagnóstico automático de p20 no puede subir (`contents: read`); `diagnostico/auto` lleva parada desde el 08-11.
