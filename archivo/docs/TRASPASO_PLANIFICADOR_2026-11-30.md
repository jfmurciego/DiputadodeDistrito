<!--
PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Traspaso del Planificador del 30-11 (relevo D-160)
FECHA: 2026-11-30
ESTADO: TRASPASO. No es el plan; no autoriza lanzar, publicar ni fusionar
CAMBIOS: 1.0.0 — estado al 30-11 a las 18:10Z
MOTIVO: el chat del Planificador está al 94 % de su umbral de contexto y su linaje es 7 de 8
ANTERIOR: archivo/docs/TRASPASO_PLANIFICADOR_2026-11-28.md
-->

# Traspaso del Planificador — 30-11 (18:10Z)

Manda `documentacion/PLAN.md` 1.0.89: decisiones D-217 a D-238 y tareas hasta T-595. Este documento solo añade lo que no cabe en el plan.

## Dónde estamos
- **Motor:** exacto a un hilo (#1061) y mejora local «completa» (#1068) en `main`. Repetible en 33 territorios medidos.
- **Copia duradera del producto territorial:** completa (#1103, #1105, #1119). Las claves de R2 están a nivel de repositorio y la web ya se copia a R2 (publicación «solo el sitio» del 30-11, correcta).
- **Regeneración:** no lanzada. Falta T-594 en `main`; después el Operador cierra la ficha con el modo «solo los mapas» que dé el plan en seco y pide la frase. Orden: Tarragona, luego Madrid y Barcelona como pruebas propias (D-227), luego las olas.
- **Resultados del 29-11-2026:** esperan al fichero oficial por mesa de Interior, que no existe todavía. No recordárselo al propietario: él avisa.
- **Web:** publicada con lo fusionado. «Busca tu distrito» (#1095) está construido y apagado.
- **Limpieza de workflows (D-235):** hechos el diseño, el test de gobernanza y el inventario del borrado (12.514 ejecuciones de 103 procesos; ficha en #1120, frase propia del propietario). La segunda parte va después de la regeneración.

## En curso (las lleva el Coordinador, `session_01KQDtFsRapKvmmZaWddgWeF`)
- T-594 (prioridad 1), #1114 (poda), #1108 (publicar con vuelta atrás, copia en R2), #1107 (CI por niveles), limpieza 3 y 4 (T-589, T-590) sin abrir.
- Operador vigente: `session_01KQDtFu6q11dDZsn1qikKDd`. Sin autorizaciones vigentes.

## Espera al propietario
1. Órdenes de fusión que le presente el Coordinador (una sola petición ordenada).
2. Crear los dos entornos con rol (D-238) antes de fusionar #1096. El Planificador puede proponérselos con `create_environment`; los chats de Operador y Planificador se abren después en ellos.
3. Frase al Operador para el borrado de ejecuciones (#1120) y, cuando toque, para la regeneración.
4. Captura o confirmación de que las claves antiguas de R2 ya no están duplicadas en el entorno `publicacion` (se lo pidió el Operador).
5. D-96 sigue abierta: el cómputo de Actions (unos 860 USD brutos en noviembre) es gratis solo por ser público el repositorio.

## Lecciones de estos tres días
- **El plan miente si no se contrasta con el código.** 7 de 14 tareas abiertas como «vivas» ya estaban hechas. Antes de abrir una sesión: comprobar en `main` (D-229). Anexo: `archivo/docs/PLAN_VERIFICACION_2026-11-30.md`.
- **No quedarse parado esperando una respuesta.** El propietario lo reprochó tres veces. Mientras espera, el Planificador mantiene trabajo verificado en cola y dice qué está haciendo.
- **No adelantar buenas noticias de una simulación.** La «vía b» pasó el plan en seco y chocó con cuatro comprobaciones al construirla.
- **Nada de notación de módulos con el propietario** (D-230): mapa de distritos, producto territorial, resultados.
- **Una sola petición de fusiones**, ordenada por dependencia, y no pedirle dos veces lo ya decidido: citar la decisión.
- **Los artefactos de Actions caducan a los 14 días** y con ellos la posibilidad de reutilizar un mapa: por eso existe la copia duradera.
- **Modelos (D-220):** Sonnet salvo motor, CI y diseño. Sesiones Sonnet: 0,3 a 1,8 USD; Opus: 5 a 9. El límite que aprieta es la ventana de 5 horas; el 30-11 el propietario lo agotó una vez.
- **El triage y los informes de subagentes se verifican**: los del 29-11 tenían un 40 % de error en «vivas».

## Línea para abrir la sucesora
«Usa la skill planificador. Eres el relevo del Planificador (D-160). Lee `archivo/docs/TRASPASO_PLANIFICADOR_2026-11-30.md` y las decisiones D-217 a D-238 de `documentacion/PLAN.md`. Coordinador: `session_01KQDtFsRapKvmmZaWddgWeF`. Empieza por el estado de T-594 y de la cola de fusiones, y dime qué toca.»
