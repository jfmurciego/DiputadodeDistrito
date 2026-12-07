<!--
PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Traspaso del Planificador del 01-12 (paso al entorno con rol)
FECHA: 2026-12-01
ESTADO: TRASPASO. No es el plan; no autoriza lanzar, publicar ni fusionar
CAMBIOS: 1.0.0 — estado al 01-12 a las 13:50Z
MOTIVO: D-238: el Planificador y el Operador pasan a los entornos «DDD Planificador» y «DDD Operador» antes de activar los límites por rol (#1096)
ANTERIOR: archivo/docs/TRASPASO_PLANIFICADOR_2026-11-30.md
-->

# Traspaso del Planificador — 01-12 (13:50Z)

Manda `documentacion/PLAN.md` (1.0.93 o posterior: D-239 a D-246) y el estado por temas de `documentacion/ESTADO.md`. Aquí solo va lo que no cabe en ellos.

## Cómo quiere trabajar el propietario (01-12)
- Solo temas, con semáforo: abierto, a medias, cerrado. Sin detalle técnico de CI ni de PR. Verde solo con una comprobación real que se pueda enseñar.
- Quiere verdes y progreso. Por D-243, las decisiones de alcance dentro de los frentes las toma el Planificador sin preguntar y las registra en el plan. Al propietario solo se le escribe cuando un tema cambia de color o hace falta una frase suya.
- Comprobar en `main` antes de afirmar nada. El 01-12 se dijo «encargado» como si fuera «hecho», y se le dio un verde sin prueba: lo reprochó.
- No quedarse esperando: si una tarea se para, decidir y reencargar en el mismo turno.

## Autorizaciones vigentes (no se heredan: en un chat nuevo hay que darlas otra vez)
- Coordinador: fusionar sin pedir orden, hasta el 08-12, las PR de los frentes con revisión aprobada y CI en verde.
- Operador (chat anterior): campaña «cierre de frentes» hasta el 08-12 y borrado de las ejecuciones de los workflows retirados hasta el 08-12. Pendiente: subir el callejero del INE a R2.

## Frentes y su siguiente paso
1. Regeneración: Tarragona falló cuatro veces en pasos sucesivos de las fuentes de 2025. Está en curso T-612, con la cadena completa en local antes de relanzar.
2. Workflows: quedan la 00 antigua y la Legislatura (T-613 lleva sus cuatro funciones a la P00; T-614 las renombra «en retirada»), la puerta como acción compuesta (T-591b) y el borrado de sus ejecuciones. Destino: diez (D-245).
3. Web: portada nueva (T-615, D-246, publicar en cuanto se fusione), «Busca tu distrito» (callejero en R2), corte a Cloudflare.
4. R2: T-598b, después de la regeneración.
5. Histórico por época (T-599): después de R2.
6. Roles: este traspaso; después, fusionar #1096.

## Línea para abrir la sucesora
«Usa la skill planificador. Eres el Planificador en el entorno "DDD Planificador" (D-238). Lee `archivo/docs/TRASPASO_PLANIFICADOR_2026-12-01.md`, `documentacion/ESTADO.md` y las decisiones D-239 a D-246 de `documentacion/PLAN.md`. Coordinador: `session_01KQDtFsRapKvmmZaWddgWeF`. Planificador saliente: `session_01KQDtFubnYXoMngdMLNBDHd`. Comprueba con `echo $DDD_ROL` que tu rol es planificador y díselo al Coordinador. Ninguna autorización se hereda.»
