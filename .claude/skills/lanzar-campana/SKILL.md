---
name: lanzar-campana
description: Procedimiento para lanzar una campaña (legislatura vigente o generales históricas; nacional, autonómicas, una comunidad o provincias) con la P00 nueva («P00 Campaña», p00-campana.yml: solo comprobar, comprobar y lanzar). El Gestor (gestor-campanas.yml) se retiró en T-591a-2. Úsala solo en el chat operador; «Comprobar y lanzar» exige permiso explícito del propietario en ese mensaje.
---

# Lanzar una campaña de la legislatura vigente

Lee antes `.claude/rules/ejecucion-00-visor.md` (no se carga sola: el Operador lanza por API). La 00 antigua y su
skill `lanzar-00` se retiraron en T-591a-3c: toda campaña va por P00 Campaña.

Fuente de la legislatura vigente: `configuracion/legislatura_vigente.yaml` (71 territorios: 52 provincias del Congreso
2023-07-23 y 19 autonómicas), generado con `herramientas/legislatura_vigente.py generar` (la suite comprueba que coincide).
Si cambia una elección, se regenera; nunca se edita a mano.

El Gestor (`gestor-campanas.yml`) se retiró en T-591a-2: sus campañas vigentes e históricas van por la P00 nueva. Hasta
T-591a-3, `herramientas/guion_lanzar.py --workflow gestor` sale 64 y la P00 se lanza con el `gh api` de abajo, comprobando a
mano lo que hacía el guion: ficha vigente, territorios dentro de su alcance y frase del propietario que nombra la ficha.

## P00 Campaña (`p00-campana.yml`)
Una campaña = una ejecución (D-130). Botón: territorios (`todos`, `congreso`, `autonómicas` o códigos `nac22, aut11`),
elección («legislatura vigente» o, desde T-591a-1, «generales 2019-11», «2019-04», «2016», «2015», «2011»: solo provincias del Congreso, sin publicar; un plan del histórico y el paso A por provincia, prueba primero y el resto de 3 en 3), cómo empezar (por defecto «Regenerar desde la fuente acreditada»; «Reutilizar lo ya hecho»;
«Desde el principio»), qué hacer («Solo comprobar» por defecto | «Comprobar y lanzar»), publicar al terminar (T-590).
1. Siempre primero «Solo comprobar» (sin efectos salvo el issue «P00 Campaña · <run>»): semáforo y gasto semanal (D-46)
   en el resumen y en el issue. Con eso, la ficha D-52 y la frase del propietario; luego «Comprobar y lanzar».
   ```
   gh api -X POST repos/jfmurciego/DiputadodeDistrito/actions/workflows/p00-campana.yml/dispatches -f ref=main \
     -f "inputs[territorios]=nac22, aut11" -f "inputs[modo]=Solo comprobar"
   ```
2. Si hay otra P00 viva (también un «solo comprobar» o una en `waiting`), la nueva sale en rojo con `CAMPANA_EN_CURSO`
   y el run que bloquea; no se encola. Cancelarla exige frase del propietario.
3. Un territorio apartado no para a los demás; la parada sistémica (≥3 con la misma causa o ≥20 % con mínimo 3) es
   PEGAJOSA: no se levanta en esa campaña, ni re-ejecutando. Se sale con otra campaña.
4. Re-ejecutar «jobs fallidos» en la misma ejecución solo para `SIN_RESULTADO`/transitorios y para el cierre; un
   apartado no transitorio sale «no re-ejecutable». El job `resultado` en rojo abre la IA de cierre de P90.
