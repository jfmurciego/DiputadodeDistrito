# Resultados de la medición de parches (16-12)

Plan: `PLAN_MEDICION_PARCHES.md`. Ramas `claude/medicion-lote1` y `claude/medicion-lote2` (nunca a main). Runs: lote 1 = 49354867587, lote 2 = 49767531660, P00 «Solo el mapa».
Criterio de lectura: C = sin el parche, M05 no encuentra mapa o la puerta falla (regla real); A/B pendiente = M05 aceptado y sin violaciones duras, pero **el mapa no se pudo comparar** con el publicado: el registro durable (`Conservar copia durable`) lo rechazó el entorno `publicacion` y P80 «comparar con el publicado» necesita esa evidencia. Decide el propietario.

| parche | territorio | resultado | evidencia |
|---|---|---|---|
| P21 exenciones de Andalucía | aut01 | **C** (regla real) | P25 NO_FEASIBLE_REPAIR_FOUND, 4 violaciones duras (job 151943363344) |
| P22 Beniel | aut14 | **C** | P25 NO_FEASIBLE_REPAIR_FOUND, 1 violación (job 151934930419) |
| P23 Fuengirola | nac29 | M05 aceptado, sin violaciones; mapa sin comparar | P25 y P26 en verde (job 151913219769) |
| P24 Águilas | nac30 | igual | job 151914806014 |
| P25 Cornellà | nac08 | igual | job 151911857300 |
| P26 San Fernando | nac11 | igual | job 151912531944 |
| P27 Cangas | nac36 | igual | job 151911873131 |
| P28 Mogán | nac35 | igual | job 151912385678 |
| P29 gemelos congreso350 | — | no medido | sin veredicto en el lote 1 |
| P01 atomicidad 1,25 → 1,75 | aut01 | **C** | NO_FEASIBLE_REPAIR_FOUND, 1 violación (job 153362113809) |
| P02 | aut09 | **C** | 3 violaciones (job 153363936370) |
| P03 | aut16 | **C** | 2 violaciones (job 153373650316) |
| P04 | aut10 | **C** | 5 violaciones (job 153363054617) |
| P05 suelo 0,50 → 0,80 | aut19 | no medido | cayó antes, en P11 «Registrar fuentes territoriales preparadas» |
| P06 techo 1,16 → 1,15 | nac11 | **C** | M05 aceptado, pero P26: «el motor 2 no tiene ganador válido» (exit 3) |
| P07 techo 1,28 → 1,15 | nac07 | M05 aceptado; mapa sin comparar | durable rechazado por `publicacion` |
| P60 recargo de comarca 0,3 → 0 | aut02 | M05 aceptado; mapa sin comparar | igual |

Sin medir: P33-P42 (lote 3, requiere interruptores en `ddd_core`), P44-P46 (lote 0).
Los dos pasos que quedan para cerrar A/B: que el registro durable acepte las ramas `claude/medicion-*` (entorno `publicacion`) y repetir P80 «comparar con el publicado».
