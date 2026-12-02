## 2026-12-02 — T-682 — La P75 aparta la comunidad que no cuadra y publica las demás

**Qué pasa hoy.** La P75 («Doble vuelta desde R2») procesa los territorios uno a uno, pero cualquier fila que no sea OK/NO_APLICA (p. ej. `CUADRE_NO_OK` de Melilla) hace salir la herramienta con 1 y pone el run en rojo, y una excepción suelta en un territorio corta el bucle y deja sin procesar los siguientes. Por eso #1233 (T-676) deja aut18 y aut19 en `NO_APLICA`.

**Cambio.** `herramientas/p75_doble_vuelta_r2.py` 1.4.0: cada fila lleva `clase` = `publicable` | `apartada` | `no_aplica` | `fallo`. Apartada (el dato de ese territorio no vale: `CUADRE_NO_OK`, `VOTOS_DE_OTRO_MAPA`, `SIN_VOTOS_AUTONOMICOS`, `SIN_ELECCION_VIGENTE`, `DISTRITOS_NO_CASAN`, `COBERTURA_BAJA`, `SIN_CSV_M07`, `VARIOS_CSV_M07`): siempre con `motivo`, no genera ZIP, no se sube ni se publica. Un fallo de lectura de los datos de una comunidad (`ValueError`/`KeyError`: CSV o MANIFEST ilegible) es `DATOS_ILEGIBLES`, apartada con motivo; cualquier otra excepción (R2, red) es su fila `ERROR` y un fallo de subida `ERROR_SUBIDA` (fallo), y el bucle sigue. Regresión: una comunidad que el informe previo de R2 daba OK y ahora queda apartada sale como `::error`, sale 1 y va al resumen del job; si nunca estuvo OK, solo `::warning`. El informe cuenta `publicables` y `apartadas`; el log imprime `P75_APARTADA …` y `P75_RESUMEN publicables=N apartadas=M fallos=K`. Con #1233 ya en `main`, aut18 y aut19 salen de `NO_APLICA` (solo aut11 sigue) y `test_t427_p75_aut.py` 1.0.2 se ajusta: un cuadre roto las deja apartadas. No se toca el workflow ni otras opciones de P70 (sin `_t682.py`).

**Criterio de salida (decisión).** Verde con aviso (`::warning` por apartada y resumen en el log) si hay apartadas pero también publicables: la apartada ya queda cerrada porque no tiene ZIP ni clave en el informe, así que el rojo no añade protección y solo bloquearía el trabajo bueno. Rojo si hay un `fallo` (R2, sha256, ERROR: integridad del archivo, no del dato de una comunidad) o si no queda ningún publicable (nada que publicar y no debe parecer éxito).

**Qué recibe el propietario.** Una comunidad rota ya no impide publicar las demás; el motivo de cada apartada queda en el informe y el log.

**Qué pasa si no.** Cada comunidad con cuadre malo bloquea toda la P75 aut, o hay que dejarla en `NO_APLICA` a mano.

**Pruebas.** `tests/test_t682_p75_apartadas.py` (nuevo): aut01 que cuadra + aut02 con `cuadre.ok=false` → aut01 `publicable` con ZIP, aut02 `apartada` con motivo y sin ZIP, run con código 0; `ValueError` → apartada, `OSError` → fallo sin cortar el bucle; `main` de extremo a extremo con R2 simulado: la apartada no llega a `subir` y el run sale 0, un fallo de subida sale 1, una regresión sale 1 con `::error`; veredicto rojo sin publicables o ante `SHA_DISTINTO`. `test_t427_p75_aut` sigue igual (su error `shapely` ya está en `main`).

**Criterio de aceptación.** (1) el test con una comunidad que no cuadra y otra que sí pasa; (2) tras fusionar, aut18/aut19 pueden salir de `NO_APLICA` cuando #1233 tenga sus datos; si #1233 entra antes que esta PR, `test_t427_p75_aut.py` se ajusta en ella; si no, queda anotado ahí.

**Riesgos.** Una apartada ya no pone rojo mientras haya publicables: quien lea solo el color del run debe mirar `P75_RESUMEN`. No cambia huellas ni motor.
