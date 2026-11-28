# Laboratorio L1 (mejora local) · Zaragoza (nac50) · Verificación independiente

Fecha: 2026-11-28. Rama verificada: `investigacion/2026-11-28-L1-mejora-local`, commit 3919e4dc
(`docs/ESTUDIOS/T509_LAB_MEJORA_LOCAL/`). Veredicto: **CONFIRMADO**, con una salvedad sobre la repetición.

## Lo comprobado
- **La clave es la oficial.** `mejora_local.py` decide con `Natural.clave(plan, "D8")` de `deslinde.naturalidad_clave`,
  construida con `natural_desde_m06`, igual que `competicion.juzgar`. Compara los 5 primeros términos (sin el
  desempate por huella) y solo acepta si bajan. El submodelo optimiza la frontera en milímetros, pero no decide.
- **Las reglas duras, con el evaluador del motor y sobre el plan entero**: `reglas.evaluar.evaluar` al final y
  `Natural.valido` en cada cambio aceptado.
- **El punto de partida es el ganador de hoy.** El guion llama a `competir_territorio` (D8, 10 cadenas). Lancé
  aparte la competición normal con el motor de `main`: gana el canónico, `huella_resultado` 7a1b39564b3c…, misma
  composición (sha256) que la que usa L1. Los 12 candidatos dan el mismo mapa; el exacto no aplica (K = 8).
- **Ejecución propia** (`reproducir.sh` para nac50, dos repeticiones, otro proceso y otra sesión): de 8 a 3
  demarcaciones partidas, frontera de 945,244 a 630,998 km, desvío de 11,437 % a 11,428 %, exceso sobre el 8 % de
  3,437 % a 3,428 %, reglas duras cumplidas. Mismas 8 mejoras y en el mismo orden, 123 subproblemas (10 sin cerrar),
  y `nac50_plan.csv` idéntico byte a byte al publicado. `RESUMEN.csv` cuadra; solo cambian los tiempos.
- **Juicio propio del plan publicado**, con un guion mío y las funciones del motor de `main`: clave oficial
  0 · 3,428 % · 3 · 630,998 km · 11,428 %, válido y sin violaciones, tanto sobre el plan como reescrito a un fichero
  de composición M06 y leído como lee el motor a un candidato. La población por distrito, recontada aparte, cuadra.

## Salvedad: se repite, pero no está garantizado
- Mis dos repeticiones tardaron 786 y 789 s (las publicadas, 639 y 629 s). El guion corta por reloj: 60 s por
  subproblema y 900 s en total. La última mejora me llegó a los 590 s: una máquina la mitad de rápida no llega.
- 3 de las 8 mejoras salen de subproblemas que no cerraron, con 4 hilos. T-519 mide que eso puede cambiar de una
  ejecución a otra. Aquí no cambió en 4 de 4 (2 publicadas y 2 mías).

## Precisiones y lo no comprobado
- Un paso intermedio tenía 2 demarcaciones partidas y 627,7 km. El final tiene 3 porque la clave oficial ordena
  antes el exceso sobre el 8 % (baja 0,003 puntos). Es el orden oficial, no un fallo del laboratorio.
- No es un óptimo local demostrado (lo dice el propio resumen). No he comprobado nac03, nac46 ni aut17, ni que la
  copia del modelo sea igual a `exacto.py` línea a línea (no hace falta: decide la clave oficial), ni si algún
  subproblema cortó por los 60 s de reloj, ni otra clase de máquina.
