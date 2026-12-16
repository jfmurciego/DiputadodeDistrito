# Detección automática de puntos de control incompatibles · diseño (T-381)

VERSIÓN: 1.0.0 · FECHA: 2026-12-16 · ESTADO: propuesta de diseño para el propietario; sin código, workflows ni datos · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS 1.0.0: fichero nuevo.
MOTIVO: T-381 (D-139: la detección va aparte del botón P20). Hoy «empezar de cero» es un interruptor manual que sustituye a una decisión que el sistema ya sabe tomar casi entera.

## 1. Situación

- **Qué hay.** El job `resolver_interfaz` de `p20-distritos.yml` recorre los puntos de control (M06 → M05 → M04 → M03) con `seleccionar_checkpoint_productivo.py`. Cada candidato pasa por `evaluate_candidate` (fuentes, configuración M04, K y atomicidad, certificación poblacional) y por la huella de `huella_checkpoint_motor.py` (capa M04 y capa M05, más motor2; contrato y política). Si un candidato no sirve, baja de etapa; si ninguno sirve, rehace desde M01. Los puntos caducan a los 14 días.
- **Qué falta.** El rechazo existe, pero la razón no se publica de forma uniforme y `empezar_de_cero` sigue siendo un botón. Un operador que lo marca «por si acaso» tira trabajo válido; uno que no lo marca depende de que el selector no deje pasar un punto viejo (Las Palmas 41432561787, Murcia).
- **Objetivo.** Que el selector, solo con datos que ya tiene, decida entre reutilizar, reanudar desde una etapa posterior a M01, o rehacer, y diga por qué. `empezar_de_cero` pasa de interruptor a anulación opcional.

## 2. Qué es «incompatible»

Un punto de control es incompatible con el contrato vigente si cambia algo que determina su contenido y no estaba fijado cuando se creó. Se evalúa por **dimensiones**, cada una con su etapa de reinicio:

| Dimensión | Fuente de la comparación | Código de rechazo | Reinicio |
|---|---|---|---|
| Fuentes oficiales (sha256 del paquete `sources/`) | `validar_fuentes_reanudacion.py` | `CHECKPOINT_SOURCE_MISMATCH` | M01 |
| Contrato y política (secciones que gobiernan cada etapa; población, suelo, techo, K, atomicidad) | huella por capas del contrato y de `population_limits` | `CHECKPOINT_CONTRACT_MISMATCH` | M04 (K y atomicidad: M04; techo y suelo: M05) |
| Código del motor, capa M04 | `huella_checkpoint_motor` | `CHECKPOINT_ENGINE_MISMATCH` (capa M04) | M04 |
| Código del motor, capa M05 y motor2 | ídem | `CHECKPOINT_ENGINE_MISMATCH` (capa M05) | M05 |
| Sin huella (anterior a T-51) | ausencia de `compatibility/motor.json` | `CHECKPOINT_ENGINE_UNVERIFIED` | rehacer desde la etapa pedida |
| Caducidad (14 días) | fecha del run | `CHECKPOINT_EXPIRED` | M01 |
| Certificación poblacional | `_validate_population_certification` | `CHECKPOINT_POPULATION_MISMATCH` | M05 |

Los códigos nuevos (`SOURCE`, `CONTRACT`, `EXPIRED`, `POPULATION`) solo dan nombre estable a razones que hoy salen como texto libre en `reason`; el motor no cambia de criterio, cambia de forma de decirlo.

## 3. Diseño

1. **Informe de compatibilidad por candidato.** `evaluate_candidate` devuelve una lista ordenada de dimensiones evaluadas (todas, no solo la primera que falla), cada una con `estado` (`MATCH`, `MISMATCH`, `UNVERIFIED`), `codigo`, `etapa_reinicio` y, en las huellas, el componente que cambió (como ya hace `comparar`).
2. **Etapa de reinicio = la más temprana.** Entre los desajustes de un candidato, la etapa efectiva es el mínimo de sus `etapa_reinicio`. El selector prueba el punto más reciente de cada etapa y devuelve el primero compatible; el resultado es «reutiliza M06», «reanuda desde M05», «rehace desde M04» o «rehace desde M01».
3. **Decisión en la entrada, no en el botón.** `resolver_interfaz` publica el informe en su salida (JSON en el resumen del job y en el manifiesto de la ejecución) antes de gastar cómputo. Sin parámetro nuevo: `empezar_de_cero` desmarcado = automático.
4. **Fallo cerrado.** Si no se puede evaluar una dimensión (fichero ilegible, huella corrupta), cuenta como `UNVERIFIED` y fuerza rehacer desde la etapa que cubre, nunca reutilizar.
5. **Anulación.** `empezar_de_cero` marcado fuerza M01 y el informe lo anota («forzado por el operador»). Se conserva por si el criterio automático tuviera un hueco; se retira cuando haya N ejecuciones seguidas sin anulación (propuesta: 52 territorios).
6. **Sin efecto sobre resultados.** Reutilizar o rehacer produce el mismo M06 bit a bit si las dimensiones coinciden; el diseño no toca M04, M05 ni la huella (no invalida ningún punto de control existente).

## 4. Huecos conocidos que el informe debe cubrir

- La capa M04 mira `m04_*.py` y `deslinde/*`; un import nuevo por otra vía queda fuera (`huellas.md`, lección 08-11). Prueba: `test_huella_m05_motor_activo.py` ya detecta el de M05; falta el equivalente de M04.
- La preparación previa (blob de M01/M02) entra en otra identidad (`_pre_m04_implementation_binding`) y no en `motor.json`: el informe la lista como dimensión propia, `CHECKPOINT_PREPARATION_MISMATCH`, con reinicio M01.
- Un cambio de entorno (GEOS, shapely, numpy) altera huellas de resultado sin tocar el código (T-685): se anota como `UNVERIFIED` informativo, sin forzar reinicio.

## 5. Pruebas (cuando se implemente)

Tabla de verdad por dimensión: un checkpoint sintético con una sola dimensión alterada devuelve la etapa de reinicio de la tabla; con dos, la más temprana; sin huella, `UNVERIFIED`; caducado a los 14 días y un día. Control negativo: contrato idéntico y código idéntico devuelven `MATCH` y no se rehace nada. Equivalencia: con el informe vacío de desajustes, la selección coincide con la del selector actual sobre los checkpoints reales de 52 territorios (comparación por nombre de resultado).

## 6. Alternativas

- **A (propuesta).** Informe por dimensiones y etapa mínima, dentro de `evaluate_candidate`; `empezar_de_cero` pasa a anulación. Coste: pequeño (reutiliza huellas existentes), sin lanzar nada nuevo.
- **B.** Mantener el botón y solo añadir el informe como aviso. Menos riesgo, pero deja la decisión en el operador.
- **C.** Compatibilidad declarativa: cada etapa lista en un fichero las dimensiones que consume (encajaría con el ejecutor único, `EJECUTOR_UNICO.md`). Más limpio a largo plazo, depende de T-549.

## 7. Qué decide el propietario

1. Elegir A, B o C (recomendación: A ahora, C cuando exista el ejecutor único).
2. Si `empezar_de_cero` se retira tras 52 territorios sin anulación o se conserva.
3. Si `CHECKPOINT_EXPIRED` mantiene los 14 días actuales.

Fuera de alcance: cambiar suelo, techo, K o atomicidad; tocar M04/M05; lanzar ejecuciones; editar `.github/`.
