# Tarea A (tema 2 de ESTADO) · Inventario de retirada de parches

Fecha: 2026-12-05. Base: `origin/main` 3ff200cb. Parte de `T667_INVENTARIO_PARCHES/INVENTARIO.md` (60 entradas) y de
`T666C_DESLINDE_M01_M02/PARCHES.md` (ya retirados P20, P09 solo Las Palmas y su 8/1/1, P08 y la exención de Fuerteventura).
Solo documentación. Criterio de aceptación de la tarea: tras retirar, las 52 provincias dan la misma huella (ganador de la
P30, `herramientas/comparar_ganadores_p30.py`) y pasan los tests. Los criterios del motor los decide el propietario.

## Retirable sin tocar criterios ni mapas, pero aplazado

| parche | qué hace | qué lo absorbe | riesgo | acción |
|---|---|---|---|---|
| P58 | `municipality_min/max_districts_rule` en Aragón (aut02) | nada: ningún código la lee (solo YAML y fixtures congelados) | cambia el sha256 del contrato: `resolver_activos_durables.py` (l.176-178) lanza `DURABLE_LINEAGE_INCOMPATIBLE` si no coincide con `m06_manifest.contract`, y la evidencia vigente de `generaciones_m06` fija el sha actual | **aplazar** a la próxima regeneración de aut02 |
| P59 | `require_closed_core_province_residual_feasibility` en aut07, aut12, aut17 | nada: ningún código la lee | igual que P58 | **aplazar** a la próxima regeneración de cada una |

Retirarlas antes invalida el linaje durable de las cuatro autonómicas sin ganancia en el motor (hallazgo del revisor en #1358).

## Absorbido, pero retirarlo cambia un criterio, una huella o un territorio que hoy sale (no se toca sin decisión)

| parche | absorbe | por qué no se retira ya |
|---|---|---|
| P23 Fuengirola, P24 Águilas, P26 San Fernando, P06 techo 1,16 Cádiz | peldaños ① y ③/④ de Deslinde 1.7 | sin la exención M04 para con `FORMACION_GLOBAL_CERTIFICADO` hasta T-687 (D-275) |
| P07 techo 1,28 Baleares, P28 Mogán | formación global | techo y exención: frase del propietario (criterio) |
| P43 canal D-66 | modelo de dos mixtos y peldaño ④ | `excepcion_d66.py` hace de guarda; quitarlo toca Deslinde y `ddd_motor2` (huella) |
| P44 copia de la exención de techo en Deslinde | `ddd_core/population_cap_exemptions.py` | tocar `ddd_core` invalida la huella M05; esperar a otra invalidación (nota de su cabecera) |
| P45 / P46 opciones de criterio y «primera partición» | una sola regla (todas) | cambia veredictos de mapas publicados: criterio del propietario |
| P60 recargo por comarca 0,3 de Aragón | ninguna (no es dead config) | cambia los mapas candidatos de Aragón: criterio del propietario |
| P31 huecos de Burgos | `entradas.normalizar_huecos` (conectada en M02) | pendiente de activar P31 (T-683c) |
| P01-P05, P12-P17, P21, P22, P25, P27, P29, P33-P42, P56, P57 | formación global | sin medir o sin solución en el presupuesto (T-666c); su retirada es una decisión de criterio |

## Se quedan (clase b)
P09 (valor 7/1/2), P10-P11, P12, P14, P17-P19, P30, P32, P47-P55: reglas reales, ya probadas.
