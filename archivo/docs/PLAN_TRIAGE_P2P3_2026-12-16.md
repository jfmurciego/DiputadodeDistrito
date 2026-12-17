# Triage de P2/P3 de noviembre abiertas en PLAN.md (2026-12-16)

Solo lectura sobre `origin/main` (11141eed1). Las filas de PLAN.md las edita el planificador; aquí solo se propone.
Completa `PLAN_VERIFICACION_2026-12-15.md`: lo ya anotado allí como HECHA se confirma con commit y registro.

| Tarea | Veredicto | Evidencia | Siguiente paso (sin decisión del propietario) |
|---|---|---|---|
| T-203 | HECHA | a8aafb7ec (#748), registro 2026-11-14_t203-procedencia-por-eleccion | Planificador: fila a HECHA |
| T-204, T-206, T-207, T-209 | HECHA | ya marcadas HECHA en PLAN.md | Ninguno |
| T-205 | HECHA | 9e228862a (#673), registro 2026-11-10_claude-t205-competicion-d8 | Fila a HECHA (hoy REVISIÓN) |
| T-208 | HECHA | 688e42f1c (#678), registro 2026-11-10_claude-t208-bateria-actions | Fila a HECHA (hoy REVISIÓN) |
| T-233 | HECHA | 0e5a9c4e8 (#707) | Fila a HECHA |
| T-235 | HECHA, y luego retirada | 1e05bd586 (#736); D-265 retira parches (T-667) | Fila a HECHA |
| T-248 | HECHA (borrador) | 3995bbb03 (#732); el README final va con el corte | Fila a HECHA |
| T-251 | HECHA | bfded6fcd (#726), 217b56810 (#729) | Fila a HECHA (hoy EN_CURSO) |
| T-258, T-259 | HECHA | 575f16b02 (#734), 9e8e69883 (#733) | Filas a HECHA |
| T-226 | HECHA por otra tarea | T-714, 342c02b3e (#1310): `leer_muestra` incremental y estricta en M01 (Toledo pasa M01); registro 2026-12-03_t714 | Marcar HECHA (vía T-714) |
| T-227 | SUPERADA | T-666 (#1238 y siguientes; registro 2026-12-02_t666-deslinde-formacion-global): Madrid válido (hard=0, 59 distritos) y Málaga válido; huellas 52/52 iguales | Marcar OBSOLETA (cubierta por T-666) |
| T-242 | SUPERADA, explicada | Dos recibos de fuente distintos, no una discrepancia: 057a38a7... es el run 38082966768, package e02d05cf... (cierre 11-10); 253f7c0d... es el run 40946875467, package 2cfec239... (catálogo 5.0.0). Otra identidad por otro paquete regenerado | Marcar OBSOLETA; sin acción |
| T-260 | SUPERADA | T-270 cerrada sin terminar (D-110); T-297 añade el exacto D8 y T-205/T-211 ponen la clave D8 en la competición; `exhaustivo.py:74` ordena por la clave de `calidad.metricas`, no hay disparador | Marcar OBSOLETA |
| T-269 | SUPERADA | D-265: Deslinde 1.8.0 retira el canal de excepción D-66 (`excepcion_d66.py` ya no existe; certificado de infactibilidad). Queda un comentario obsoleto en `deslinde/competicion.py:28` (cita T-269) | Marcar OBSOLETA; limpiar el comentario en el próximo cambio de Deslinde (no se toca aquí) |
| T-309 | VIVA, bloqueada | 92 usos de `mismo_territorio(` en `motor/` (ddd_core: congreso_contract, electoral_contract, territory_contract; ~30 herramientas); `territorio_ids.py:213` acepta ids legacy; `LECTURAS_LEGACY` (línea 43) exige contador a cero un ciclo antes de endurecer | Tarea de inventario: clasificar los 92 usos (estricto / admite legacy) con evidencia de `LECTURAS_LEGACY` de una P00 real; el endurecimiento toca ddd_core y herramientas compartidas, no es ≤1 PR segura |

Implementación: ninguna. La única viva (T-309) no es pequeña ni segura de aislar; el resto son anotaciones de PLAN.md (solo planificador).
