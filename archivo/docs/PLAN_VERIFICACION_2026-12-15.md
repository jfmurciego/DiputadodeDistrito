# Verificación del plan frente a `main` (2026-12-15)

Solo lectura. Base: `origin/main` db91d4a78 (15-12 22:29), plan 1.0.123 (12-12), registro (`documentacion/registro/`, 1.004 ficheros), `git log` completo y PR por REST.
Excluidos por estar en otros hilos: publicación del visor y Zenodo, histórico autonómico, parches del motor, nombres e imágenes de distritos, reproducción por tercero, provincias difíciles, paquetes nacionales 2025 y publicación académica.
Hallazgo general: el plan va muy por detrás de `main`. De unas 90 filas LISTA/PENDIENTE/EN CURSO/REVISIÓN revisadas, unas 70 ya están en `main` (tabla B). Solo la tabla A necesita trabajo real.

## A. Trabajo real pendiente (de más a menos valor/facilidad)

| Tarea | Estado real en main (evidencia) | Siguiente acción concreta | ¿Frase/decisión del propietario? |
|---|---|---|---|
| `main` en rojo (no es una T-xx del plan; bloquea todo) | La nocturna (run 49656392858) y `suite (6)` de toda PR caen con `FUENTE_R2_SHA256 galicia_parlamento_2024_{lugo,pontevedra,ourense}_mesas.csv`: sha esperado distinto del de R2 (Lugo `030762a3…` frente a `89afa88e…`; Pontevedra y Ourense con `000…0` o el de otro fichero). Ver T-651 (votos de Galicia desde fuente oficial). | Corregir las tres filas del índice de fuentes (o resubir el CSV) con el sha del fichero real, y comprobar `COPIA_SHA_R2_DISTINTO x/1/ddd-state-1-M0x.zip`, que pone rojos los jobs `documentacion` de #1520 y #1523. Hasta entonces nada se fusiona («main en verde»). | No (arreglo; subir a R2 es solo con las credenciales ya existentes) |
| P40 de aut08 | Run 49663099534: `P40_PUERTA_04_PENDIENTE`, la 00 49326090287 es más nueva que la última con puerta 04 y su mapa no tiene resultados electorales. | Operador: 03/04 sobre ese run y relanzar P40. | Sí, frase de lanzar/publicar |
| T-655 puerta de validación como acción compuesta | Sigue `.github/workflows/_reutilizable-puerta-validacion.yml`; T-591b (#1172) cubrió los huecos. Condición «tras las 52» ya cumplida (ESTADO: 52 con mapa 2026). | Implementador: convertirla en acción compuesta; después borrar sus ejecuciones. | Borrar ejecuciones: sí (puerta `irreversible`) |
| T-673 P10 con commit atómico | Sin PR ni registro. T-598b (#1205) ya hecha, que era su condición. | Implementador (sonnet): un solo commit de preparación y evaluación en P10. | No |
| T-759 control de gasto con facturación real de GitHub | Sin PR ni registro; existe `motor/herramientas/presupuesto_ventana.py` (T-511) pero sin facturación real. T-756 (#17a34259b) ya hecha. | Implementador: leer facturación por REST y compararla con el tope D-46. | No (D-309 ya decidió el coste) |
| T-278 / T-285 / T-302 / T-320 borrado de releases y almacenes | Quedan 9 releases borrador: 6 `almacen-m06-*` y 3 `ensemble-congreso-*` (REST). T-302 dejó lista BORRAR/CONSERVAR y script (#779); T-320 sin job de comprobación en vivo. | Operador: comprobar en vivo las 51 claves y borrar con el script. | Sí, frase del propietario (irreversible) |
| T-679 `CLAUDE.md` bajo 50 líneas | Hoy 76 líneas (regla del propio fichero: máx. 100). Sin PR. Condición «tras las 52 y nueva versión de Deslinde»: las 52 ya están. | Implementador: pasar reglas a pruebas, guardas o hooks, o borrarlas. | Sí (D-272: cambia reglas del propietario) |
| T-551 / T-677 ajustes de GitHub y llaves | Guía en `documentacion/GUIA_AJUSTES_GITHUB.md` (#1530, #1379); T-550, T-552, T-554 hechas (#1392, #1370, #1369). | Propietario aplica los ajustes con la guía; ESTADO tema 6 dice «faltan los chats nuevos y activar los límites». | Sí, lo hace el propietario |
| T-549, T-517, T-520, T-524, T-525, T-381, T-636 | Sin PR ni registro con ese id. T-549 depende del ejecutor único (diseño hecho, #1526); T-517/T-524/T-525 «tras las dos primeras semanas» (arranque 12-12). T-636 «tras las 52». | Planificador: decidir cuáles se abren ahora; T-636 y T-549 ya son abribles. | No, es del planificador |
| T-226, T-227, T-242, T-260, T-269, T-309 | Sin PR ni registro; son P2/P3 de noviembre (decodificación Toledo, diagnóstico Madrid/Málaga 2025, huellas Andalucía, función A frente a D8, relajación D-66, comparaciones con ids legacy). Superadas por T-666/T-667 y por el motor 2025. | Planificador: marcarlas OBSOLETA o reabrir con motivo. | No |
| T-514 tablero y fichas | Generador (#1367) y 16 fichas (#1512) en `main`; el plan sigue «PENDIENTE (D-272)». | Planificador: pasar a «parcial» y decidir el resto. | No |

## B. Marcadas abiertas en el plan, ya hechas en `main` (cerrar en el plan)

| Tarea | Evidencia (commit/PR/registro) | Acción |
|---|---|---|
| T-203 | a8aafb7ec, registro 2026-11-14_t203 | Pasar a HECHA |
| T-205, T-208, T-211, T-217, T-218 | 9e228862a (#673), 688e42f1c (#678), 09d44bfcc, c7642aad5 | HECHA |
| T-214, T-215, T-216 | 865ce0f0d, d66b687c4, 6dfaff24a | HECHA (corte 5.0.0 en `main`) |
| T-220 | 2026-11-14_claude-t220-renombrado-v2.md; carpetas nuevas en uso | HECHA |
| T-233, T-235, T-246, T-248, T-251 | 0e5a9c4e8, 1e05bd586, 18b6f61f4, 3995bbb03 (#732), bfded6fcd | HECHA |
| T-258, T-259, T-261, T-262, T-264, T-265 | 575f16b02, 9e8e69883 (#733), f487f0dfa, 9f2483dc2 (#730), bc8530795, aab05402e | HECHA |
| T-271, T-302 (permisos, índice, script) | f7f1f1562, 5624c12c7, 26e3195f7 (#779) | HECHA salvo el borrado (tabla A) |
| T-315, T-325, T-332, T-333, T-338 | 5f0a924a9 (#783), 7d508ece4, 5c81f7156, 3ca25902f, 3d875e57e (#808) | HECHA |
| T-323, T-347, T-660 | fc1770aff (#797), c06fb4825 (#1213) | HECHA (vigilancia de fuentes) |
| T-383, T-397, T-403, T-409, T-411, T-429 | b08f49327 (#894), 3e18a9a1d (#877), 4f3632e72 (#889), 22942b835 (#927), 3c42a85c5 (#900), 1545900bf (#949) | HECHA |
| T-513, T-532 (código), T-539, T-542, T-543, T-546 | a157560b3 (#1527), a412eb886 (#1531), 2dbce4909 (#1365), 5f007428c (#1526), fd1551a11 (#1363) | HECHA (T-532: DOI real aparte) |
| T-522, T-523, T-526, T-790, T-791 | 826f0c41e (#1550), 32a77e764 (#1540), 414eb391a (#1533), 1090e7777, 955b1eab9 (#1542) | HECHA |
| T-550, T-552, T-554 | f56523a95 (#1392), 2fe44b905 (#1370), 9fccb26c3 | HECHA |
| T-582, T-583, T-589, T-590, T-591a/b, T-598a/b, T-613b | 02892d20b (#1108), a96c76e47, e15cffb1d (#1125), b310c126e, 38bad1360 (#1183), 8cff204e2 (#1172), 3981210a3 (#1205), b65352dd2 (#1162) | HECHA |
| T-654 | `p90-automatico.yml` línea 452 corre `tests.test_t545_legacy` en el job guardian (T-707) | HECHA |
| T-541a, T-521a, T-664, T-665, T-670, T-685, T-686, T-689b, T-697, T-698, T-699 | d86f7c467, bfe8c47e0, 05a244106, e7366638d (#1218), df6a8f01e (#1221), 4730d5889, 376824fbb (#1293), 3-12_t-689b, 4e9d8e563, f4f7f54c7, 751b423f3 | HECHA |
| T-744, T-754, T-756, T-757, T-758, T-760 | 2639d3dbf, 9a8c8fb98, 17a34259b, 3c895b737, 5075528c5, 7af791c77 (#1491) | HECHA (T-760: el borrado exige puerta `irreversible`) |

## C. PR abiertas

| PR | Estado | ¿Atascada? Por qué | Acción |
|---|---|---|---|
| #1422 T-753 cargador de resultados 2026 | Borrador, `no-automerge`, base 06-12, `pruebas` rojo | Sí. Espera el fichero oficial por mesa (ESTADO tema 5) y su base está vieja y hereda el rojo de Galicia | Mantener en borrador; fusionar `main` cuando haya dato oficial |
| #1575 T-461b nomenclátor de partidos judiciales | Abierta, 987 líneas, `suite (2)` y `(4)` rojas | Sí. Rojo por el sha de Galicia de `main` (no por su diff, que no toca fuentes); nombres de distrito en otro hilo | Reintentar tras arreglar `main` |
| #1582 histórico autonómico, ensayo en seco | `pruebas` verde, revisor `PASS_WITH_EXCEPTIONS` | Sí. Toca `p00-campana.yml` (ruta protegida): no se fusiona sola; hallazgo menor: `ANTERIOR` de la 1.5.8 apunta a la copia de la 1.5.6 | Corregir `ANTERIOR`, fusionar con el Operador |
| #1588 validación P00 49354867587 | Borrador, `no-automerge`, 10.428 líneas | Sí, por diseño: «no se fusiona» (D-147 §10); es solo diferencia | Cerrar (el clasificador deniega cerrar: dejar en borrador) |
| #1589 dependabot claude-code-action 1.0.295 a 1.0.297 | `suite (6)` roja | Sí. Rojo de `main` (Galicia); además toca un flujo con acción de Claude | Fusionar tras `main` en verde y revisión |
| #1520 estado de licencia (D-301) | Borrador, `documentacion` rojo (`COPIA_SHA_R2_DISTINTO`, patrón PI) | Sí. Rojo de documentación ajeno al diff de 5 líneas | Sacar de borrador y fusionar tras arreglar `main` |
| #1523 experiencia 2026-12-11 | `documentacion` rojo (`COPIA_SHA_R2_DISTINTO x/1/ddd-state-1-M07.zip`) | Sí. Mismo rojo, 4 días parada | Igual que #1520 |
