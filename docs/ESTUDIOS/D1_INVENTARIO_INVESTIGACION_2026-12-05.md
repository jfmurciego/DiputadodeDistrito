<!--
PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Inventario de las acciones pendientes del plan de mejora de la investigación del 28-11 (tema 15, D1)
FECHA: 2026-12-05
ESTADO: informe de solo lectura; no autoriza lanzar, publicar ni fusionar
CAMBIOS: 1.0.0 — fichero nuevo
MOTIVO: D1 (D-286): ESTADO.md da 18 de 44 acciones hechas y `docs/PLAN.md` (que solo edita el planificador) va por detrás del registro
ANTERIOR: ninguna (fichero nuevo)
-->

# D1 · Inventario de las acciones pendientes del plan del 28-11

Fuente de los criterios: `docs/AUDITORIAS/INVESTIGACION_2026-11-28/INFORME.md`, apartado 4 (solo en la rama `investigacion/2026-11-28`, commit c0853ba5c; no está en `main`).
Estado: contrastado el 05-12 con `origin/main` @ 3ff200cb (registro, tests y herramientas), no con la prosa del plan. Las filas de `docs/PLAN.md` de T-518, T-535, T-545, T-547 y T-532 están desfasadas respecto al registro.
Las 44 son T-511 a T-554. Hechas (18): T-511, 512, 515, 516, 519, 527–531, 533, 534, 536–538, 544, 553. Pendientes: las 26 siguientes más T-548 (parte de inventario hecha), que ESTADO cuenta como hecha o no según el criterio: 27 filas.

## Resumen por clase

| Clase | Acciones | Qué hace el implementador |
|---|---|---|
| A. Ya en `main`; solo falta cerrar o medir | T-518, T-535, T-545, T-547, T-532 (sandbox), T-541 (parte a) | Nada de código; avisar al planificador de que cierre o reetiquete la fila |
| B. Implementable sin decisión nueva | T-548 (código sin cita, aserciones de texto) | Lotes D1 |
| C. Motor: cambia huellas o criterio | T-520, T-521, T-524, T-525 | **No se hacen**; aviso al Coordinador |
| D. Pide decisión o frase del propietario | T-513, T-514, T-546 (D-272, tras las 52 y Deslinde nuevo), T-540, T-543, T-549 (D-143), T-551 (ajustes de GitHub), T-532 (Zenodo real) | Esperar |
| E. Criterio privado | T-550, T-552, T-554 (parte pública hecha en T-677) | Pedir el resumen privado |
| F. Estudio (D-18: sí expreso; gasto de cómputo) | T-522, T-523, T-526 | Esperar el sí; no cambian el criterio del motor |
| G. Depende de una medida o de una campaña | T-539, T-542, T-517 | Medir con el fichero de métricas / esperar |

## Inventario (27 filas)

Riesgo: B = bajo (docs o un test), M = medio (CI o publicación), A = alto (motor, huellas, workflows en el tope 225).

| Tarea | Criterio de aceptación (informe T-509) | Estado verificado en `main` | Riesgo | Clase y siguiente paso |
|---|---|---|---|---|
| T-513 Coordinación efímera | El guion del libro de costes falla si un chat pasa de 200.000 tokens o de linaje 6; coordinación < 15 % | `herramientas/libro_costes.py` existe (#1041) sin esa guarda | B | D: cambia D-160 y D-272 la aparca hasta tras las 52 y la nueva versión de Deslinde |
| T-514 Plan en fichas y tablero generado | `docs/PLAN.md` < 20.000 bytes (hoy ~210 KB); test que falla sin ficha con criterio; CI falla si el tablero difiere | Sin fichas ni test | M | D: formato de fichas a decidir; D-272 la aparca; el plan lo edita solo el planificador |
| T-517 Evaluaciones por rol | ≥ 15 escenarios (3 por rol) y un resultado por agente y modelo posterior al último cambio de reglas | Sin rastro | M (gasto: ejecutar agentes) | G: el informe la pone tras las dos primeras semanas; los resultados cuestan; pedir permiso de gasto |
| T-518 Límites de rol por entorno | 4 tests en `test_t78_rol_herramientas` | Hecha: hook 1.1.0 y tests (registro 30-11); el hook ya me bloquea editar el plan sin rol | B | A: queda la condición de D-238 (dos entornos de rol del propietario); fila `RETENIDA` desfasada |
| T-520 Una sola regla entera y etapas completas | 200 instancias iguales a la enumeración | Sin rastro; depende del diagnóstico de nac06, nac17, nac18, nac31, nac45 (T-519) | A | C: motor, cambia huellas. **No se hace** |
| T-521 Motor repetible sin condiciones | Batería con código 6 sin la variable; CI con una instancia versionada en óptimo | `HILOS=1` hecho (T-561, #1061); repetibilidad medida (`T521A_REPETIBILIDAD`); falta la guarda y la instancia en CI | A | C: motor y CI. **No se hace**; aviso |
| T-522 Laboratorio de búsqueda | Mejora local óptima en ≥ 6 de 7 y ráfagas en ≥ 2 de 3, nunca peor que la base | Mejora local implementada (T-562, #1068); falta el estudio completo (aut17, aut06, aut03, ráfagas) | M (cómputo) | F: estudio; esperar el sí expreso (D-18) |
| T-523 Cota y certificado | Cota ≤ óptimo en 4 territorios; certificado de Sevilla con segundo resolutor | Sin rastro | M | F: estudio interno mientras D-92 no cambie |
| T-524 Exacto por circunscripción | Tabla de tamaños de los 9 contratos; nac38 deja de dar «no aplica» | `exacto.py` con `TAMANO_MAX` 2.000, sin modo por circunscripción; depende de T-520 | A | C: motor. **No se hace** |
| T-525 Certificados guardados | Segunda competición de nac41 ≤ 40 s con la misma huella; grafo leído ≤ 2 veces | Sin rastro; depende de T-520 | A | C: motor. **No se hace** |
| T-526 Estudios de método | Tablas de 3 filas en 4 territorios y distritos fuera de tolerancia con población de 4 años antes | Sin rastro | M | F: estudio; esperar el sí |
| T-532 Versiones publicadas y fuentes con DOI | Todo sha256 responde en `publicado/<sha256>`; paquete de fuentes por DOI | Parte hecha: DOI por versión en sandbox (T-678, D-271); `publicado/<sha256>` y fuentes con DOI sin hacer | M | D: reabrir D-188 y D-146; Zenodo real exige la frase del propietario |
| T-535 Publicar con comprobación y vuelta atrás | Test del caso 26-11 falla antes de desplegar; el log imprime la versión servida; «volver a la anterior» | Hecha en código: P40 1.9.0 (T-582, 30-11); la medida del tiempo espera la primera P40 real con dos versiones en R2 | M | A: cerrar fila cuando haya dos P40 con la 1.9.0 |
| T-539 Imagen construida una vez | Entorno ≤ 25 % del run (hoy 56–57 %); misma composición en 3 territorios | P80 y P26 ya corren en la imagen de producción (T-697, T-704B); la medida del 25 % no existe | M | G: medir con `metricas_proceso.json` tras la campaña de las 52 |
| T-540 Un job para M01–M06 y bases de T-379 | Tramo P20 ≤ 12 min; reloj ≤ 30 min por territorio | Sin rastro; T-379 (2a, 2b, 3, 3b, 3c) está en `main` | A | D: reabrir D-143 |
| T-541 Reanudar por clave y huella única | Relanzar sin cambios ejecuta 0 etapas; un byte de M02 invalida de M02 en adelante | Parte a hecha: `herramientas/reanudacion.py` 1.0.0 y su test (T-541a, D-262), sin enganche | A | C: el enganche cambia P20 y huellas; no se hace sin orden |
| T-542 Estado fuera de main | ≤ 2 commits de robot por campaña; ≤ 3 ficheros de evidencia por territorio | T-379 en `main`; el cierre de la campaña 47272988089 es un solo commit del robot (12 ficheros) | M | G: medir sobre las 52 ya cerradas antes de implementar nada |
| T-543 Diseño del ejecutor único | Documento con etapas, migración en sombra y fecha de retirada; sin tocar `.github/` | Solo existe el diseño de limpieza de workflows T-585 (aprobado, D-235), que no es este | B (solo diseño) | D: reabrir D-143 |
| T-545 Gobernanza ligera de `legacy/` | 0 copias nuevas del registro; huella M05 igual | Hecha (T-642, D-258): el registro ya no se copia y se retiraron 1.709 ficheros; `legacy/` tiene 1.220 y el «< 550» se descartó como criterio | B | A: fila desfasada |
| T-546 Binarios y copias fuera del árbol | Árbol < 600 MB (hoy 987 MB sin `.git`) | Sin hacer | M | D: D-272 la aparca |
| T-547 CI por niveles y reparto al día | PR solo de `docs/` < 3 min; −30 % de minutos por PR fusionada | Hecha en código: P90 1.6.0 y tiempos al día (T-583, D-232, 30-11); las dos medidas no se han reportado | M | A: medir con la API REST de Actions y cerrar la fila |
| T-548 Tests clasificados y código sin uso | Aserciones de texto < 10 % (hoy 18,6 %); 0 ficheros de código sin cita ni motivo (hoy 104 de 398) | Solo inventario (#1089) | B | **B: lotes D1** |
| T-549 Workflows sin bloques repetidos | < 8.000 líneas (hoy 12.048 en 11 ficheros) | Sin hacer; depende de T-543; hay topes de líneas y de legacy | A | D: espera T-543 |
| T-550 Seguridad 1: gobierno de las fusiones | Criterio en el resumen privado | Parte hecha: rutas protegidas en la fusión automática y revisor sobre `main` (T-677, `decidir_auto_merge` 1.2.0) | M | E: pedir el criterio privado |
| T-551 Seguridad 2: ajustes de GitHub | Criterio privado; lo aplica el propietario | `docs/GUIA_AJUSTES_GITHUB.md` 1.0.0 (T-677) | B | D: lo hace el propietario |
| T-552 Seguridad 3: custodia de llaves | Criterio privado | Parte hecha: P00 Campaña sin claves de R2 en la prueba de humo (T-677) | M | E: pedir el criterio privado |
| T-554 Seguridad 5: revisión e irreversibles | Criterio privado; pide excepciones a D-127 y T-293 | Parte hecha: permisos por job en P40 (T-677) | M | E: pedir el criterio privado; las excepciones, del propietario |

## Orden de los lotes D1

- **Lote 1 (B, sin decisión nueva):** T-548a, el código sin cita pasa a tener cita o motivo escrito, con un test que falla si aparece un fichero de código sin ninguna de las dos. Sin tocar código ni `modulos/`, `ddd_core/`, política ni catálogo.
- **Lote 2 (B):** T-548b, aserciones de texto de los tests con más peso, sustituidas por comprobaciones de comportamiento donde el valor esperado sea independiente; hasta < 10 % o hasta donde alcance sin debilitar un test.
- **Medidas sin código (A y G):** T-547, T-542 y T-539 se miden con la API de Actions y los ficheros de métricas; el resultado va en el registro de la PR de medida.
- **Sin lote:** clases C, D, E y F esperan una decisión, el criterio privado o un sí expreso; ver la línea al Coordinador.
- Objeción (D-216): el plan del 28-11 ya no sirve como cola; conviene que el planificador reetiquete T-518, T-535, T-545, T-547 y T-532 antes de repartir más trabajo.
