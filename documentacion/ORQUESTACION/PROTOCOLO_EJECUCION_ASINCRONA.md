# Protocolo de ejecución asíncrona DDD

**Versión:** 1.0.1  
**Estado:** vigente  
**Anterior:** archivo/legacy/docs/ORQUESTACION/PROTOCOLO_EJECUCION_ASINCRONA_v1.0.0_20261218.md  
**Cambios 1.0.1:** se retira el canal de la issue fija: ningún workflow publica ya el resultado ni menciona a nadie (el workflow de notificación de lote se retiró en T-149). Auditoría del 18-12-2026 (M-A7-15).  
**Canal de finalización:** ninguno automático; el aviso de CI que existe es el issue «Batería nocturna de main en rojo» (`documentacion/ORQUESTACION/CONFIGURACION_NOTIFICACIONES_CORREO.md`)

## Principio

GitHub Actions ejecuta; ChatGPT prepara y reanuda. Nunca se mantiene una sesión abierta esperando un cálculo.

## Ciclo de un lote

1. ChatGPT prepara un lote autocontenido: cambios, workflow, criterios de aceptación y reversibilidad.
2. Se lanza una única ejecución pesada, que incluye preflight, cálculo, validación, persistencia de evidencia y resumen.
3. ChatGPT termina inmediatamente y actualiza `PUNTO_REENGANCHE.md`.
4. (Retirado en T-149: ningún workflow de finalización publica ya el resultado ni menciona a nadie.)
5. El siguiente chat se reanuda desde el punto registrado.

## Reglas

- Un workflow debe encadenar todos los pasos deterministas del lote.
- Sólo debe detenerse ante `FAIL`, `BLOCKED` o una decisión no automatizable.
- Cada lote debe generar `RUN_SUMMARY.json` y evidencia durable.
- (Retirado en T-149: el workflow de notificación de lote ya no existe.)
- No se hace sondeo de runs desde ChatGPT salvo petición expresa del usuario.
- No se ejecutan territorios posteriores sin autorización expresa.

## Notificación por correo

Ningún workflow menciona ya a nadie en un issue al terminar. Cómo asegurar el correo de lo que sí se avisa: `documentacion/ORQUESTACION/CONFIGURACION_NOTIFICACIONES_CORREO.md`.
