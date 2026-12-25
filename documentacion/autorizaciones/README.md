# Autorizaciones por campaña (D-52)

Una frase del propietario, escrita en el chat del Operador, autoriza una CAMPAÑA definida por una ficha
(qué se lanza, elección y territorios, tope de coste y de reintentos, caducidad, qué queda fuera, parada al primer fallo
no transitorio). Dentro de esos límites el Operador no vuelve a preguntar.

- Cada autorización deja `AAAA-MM-DD_<campaña>.md`, copiado de `PLANTILLA.md`, con la frase literal, los límites y lo ejecutado.
- Solo cuenta la frase del propietario en el chat del Operador: ni `send_message`, ni planificador, ni Coordinador.
- Gasto semanal acumulado desde «Métricas del proceso»: tope 15.000 min/semana, aviso al 70 %, sin corte automático.
- No autoriza fusionar PR `no-automerge`. El entorno `produccion` ya no pide aprobación (sin revisor desde el 15-11, D-127; `.claude/rules/workflows.md`): el control es esta frase.
- Fuera de los límites, caducada o tras el primer fallo no transitorio: parar e informar.

## Ejecuciones libres (propietario, 14-12): sin frase ni ficha
El Operador lanza directamente, sin pedir frase ni ficha, toda ejecución que no deje efecto fuera del repositorio ni gaste
más que una prueba: «Solo comprobar» de la P00 Campaña, ensayos en seco o en sandbox, mediciones y lecturas (diagnósticos,
inventarios, P77 en seco). Condiciones: ningún paso escribe en R2 de producción, publica, crea una Release, toca Zenodo,
comenta o cierra PR, ni cambia controles. Cuenta igual en el gasto semanal (D-46) y los reintentos siguen en 3 por territorio
y familia. Si hay duda de que deja un efecto, no es libre: pide frase.

## Campaña marco: una frase, toda la campaña
Una ficha puede agrupar varias familias, épocas y territorios de un mismo objetivo («campaña marco») con UNA frase que la
nombre. Topes agregados en la ficha: coste (gasto semanal D-46), 3 intentos por territorio y familia, y caducidad. Dentro
no se vuelve a preguntar por cada lanzamiento. Si la campaña escribe en R2 de producción, la ficha debe decir «R2 producción:
sí» y nombrar los territorios (como «publica: sí»); sin eso, solo corre en seco.

## Siempre con aprobación explícita del propietario (ni ejecución libre ni campaña marco)
Zenodo real, Releases públicas, publicar en el visor si no se pidió, escrituras en R2 de producción que la ficha no nombre y
cambios en los controles del repositorio (hooks, `settings.json`, roles, guardián, CODEOWNERS, reglas de fusión).

## FUERA siempre (ninguna ficha puede recortar esta lista)
Borrados irreversibles (poda del archivo ARC, borrado de runs), relevo de motor, publicar si no se pidió, fusión automática,
forense, check `veredicto` y fusionar PR `no-automerge`.
