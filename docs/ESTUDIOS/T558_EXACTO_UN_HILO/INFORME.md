# T-558 · ¿Se repite el exacto de Deslinde con un solo hilo?

Fecha: 2026-11-29. Código: rama `t519-repeticion-exacto` (01c7f0f6, motor igual que `main` 86141b36, Deslinde 1.2) con el
parche `hilos1.patch` (`HILOS = 1` en `paquetes/deslinde/src/deslinde/exacto.py`) aplicado solo en la copia de trabajo.
Sesión cloud, 4 núcleos; Python 3.13.18, ortools 9.14.6206. En local, con el motor real. No se ha lanzado nada, no se
ha publicado nada y el motor de `main` no cambia (decisión D-219).

## Resultado

Clave D8 del ganador: fuera de tolerancia · exceso sobre el 8 % · demarcaciones partidas · frontera · desvío máximo.
«Valores distintos» cuenta ganador, composición, `huella_resultado`, estado del exacto y etapas con su cota (1 = se repite).
Frente a T-507: clave del ganador de `docs/ESTUDIOS/T507_EXACTO_K5/RESULTADOS.json` (4 hilos).

| Territorio | Ejecuciones (1 hilo) | Valores distintos | Ganador | Clave D8 con 1 hilo | Con 4 hilos (T-519/T-507) | Frente a T-507 | Etapa que no cierra (1 hilo) | Reloj en reposo, 1 hilo / 4 hilos (s) |
|---|---|---|---|---|---|---|---|---|
| nac12 (Castellón) | 4 | todo 1 | exacto | 0 · 0 % · 3 · 196,3 km · 3,31 % | igual (2 huellas en 4) | iguala, mismo mapa | desvío (con plan) | 179 / 137 |
| nac15 (La Coruña) | 4 | todo 1 | exacto | 0 · 0 % · 6 · 483,9 km · 7,25 % | igual | iguala, mismo mapa | frontera (con plan) | 185 / 129 |
| nac20 (Guipúzcoa) | 4 | todo 1 | vigente | 0 · 0 % · 3 · 190,3 km · 7,57 % | igual | iguala, mismo mapa (huella nueva) | frontera (con plan) | 136 / 143 |
| nac41 (Sevilla) | 4 | todo 1 | exacto | 0 · 5,50 % · 6 · **787,3 km** · 13,50 % | 786,0 km | **empeora 1,3 km**, otro mapa | frontera (con plan) | 271 / 154 |
| nac43 (Tarragona) | 4 | todo 1 | exacto | 0 · 6,10 % · 6 · **452,9 km** · 14,10 % | 467,2 o 386,8 km | **mejora 14,3 km**, otro mapa | partidas (con plan) | 185 / 200 |
| nac47 (Valladolid) | 2 | todo 1 | vigente | 0 · 6,00 % · 2 · 270,5 km · 14,00 % | igual (1 ejecución) | no está en T-507 | todas cierran (óptimo) | 80 / 66 |
| nac26 (La Rioja, K = 4) | 2 | todo 1 | vigente | 0 · 0 % · 2 · 88,9 km · 7,36 % | igual (1 ejecución) | no está en T-507 | todas cierran (óptimo) | 37 / 50 |
| nac09 (Burgos, K = 4) | 2 | todo 1 | vigente | 0 · 0 % · 2 · 315,8 km · 7,84 % | igual (1 ejecución) | no está en T-507 | todas cierran (óptimo) | 203 / 110 |

- **Con un hilo se repite todo.** En las 26 ejecuciones (20 de T-519 y 6 de la ampliación), cada territorio da un
  solo valor de ganador, composición, `huella_resultado`, estado del exacto y cota de cada etapa, también con un núcleo
  y con carga. Con 4 hilos la cota cambiaba en los cinco territorios de T-519.
- **El ganador no cambia en ninguno.** El mapa cambia en dos: nac43 (mejor: 452,9 km frente a los 467,2 km de T-507)
  y nac41 (peor: 787,3 km frente a 786,0 km; mismas partidas y exceso). La huella cambia también en nac20 (la etapa
  que no cierra pasa a ser la de frontera) y en nac12 queda la de dos de las cuatro ejecuciones de T-519.
- **Tiempo.** Con un hilo la ejecución tarda casi lo mismo en reposo, con un núcleo y con carga (≤ 16 s de diferencia). Frente a 4 hilos en reposo,
  de −15 s (Tarragona) a +117 s (Sevilla); máximo 272 s, lejos de los 10 min.
- **Valladolid, La Rioja y Burgos** (el aviso del fichero) demuestran el óptimo con un hilo y con 4: mismo ganador, mapa
  y huella. El aviso de `exacto.py` («con 1 hilo, Valladolid no cerraba la etapa 2») ya no se cumple con el modelo 1.0.0.
- **`HILOS` no entra en la huella.** nac15 da la misma `huella_resultado` con 1 y con 4 hilos aunque la cota cambie, y
  nac41 cambia de mapa. Si se adopta, el cambio debería subir `MODELO` para que la huella lo diga.

### Alternativa medida: un hilo y el doble de tiempo determinista (`hilos1_t120.patch`)
`HILOS = 1` y `TIEMPO_DETERMINISTA = 120` en nac41 y nac43, una vez en reposo y otra con carga:

| Territorio | Valores distintos | Clave D8 | Frente a T-507 | Reloj (s) |
|---|---|---|---|---|
| nac41 | todo 1 | 0 · 5,50 % · 6 · 787,3 km · 13,50 % | empeora 1,3 km (igual que con 60) | 431–434 |
| nac43 | todo 1 | 0 · 6,10 % · 6 · 386,8 km · 14,10 % | mejora 80,4 km (el mejor mapa visto) | 567–599 |

Se repite, pero no arregla nac41 y lleva nac43 a casi 10 min. No compensa.

## Conclusión
1. Con `HILOS = 1` el exacto se repite: 26 de 26 ejecuciones, ocho territorios, todo a 1 (con 4 hilos, no).
2. Clave: iguala en seis, mejora en nac43 (−14,3 km de frontera) y empeora en nac41 (+1,3 km, 0,17 %). No cambia el
   ganador en ninguno. Tiempo: de −15 s a +117 s por territorio; máximo 272 s.
3. Mapa publicado: cambiaría en 2 de los 8 medidos (nac41 y nac43); la huella, en 3 (nac20, nac41 y nac43) y quizá en
   nac12. Quedan sin medir 12 de los 17 territorios donde aplica el exacto en T-507.
4. Recomendación: `HILOS = 1` con el tiempo actual (60) y `MODELO` 1.1.0, aceptando expresamente los +1,3 km de nac41
   a cambio de un motor repetible. El doble de tiempo no lo arregla y casi triplica el reloj.
5. Criterio de aceptación: `repetir.sh` con el parche sobre los 17 territorios de T-507 donde aplica el exacto y estos
   tres, en reposo y con carga, da todo a 1; la clave del ganador no empeora frente a T-507 en fuera, exceso ni
   partidas en ninguno, la frontera solo empeora en nac41 (≤ 1,3 km), y ninguna competición pasa de 10 min.

## Método
- Guion: `bash docs/ESTUDIOS/T558_EXACTO_UN_HILO/repetir.sh` (las 20 de T-519: dos en reposo a la vez, una con carga y
  una con `taskset -c 0`). Aplica el parche a las dos copias de trabajo y lo deshace al acabar. Reutiliza el entorno,
  el seccionado y las entradas de T-519 (`/tmp/t519`). Ampliación: `T558_CONDS="a1 c" … nac47 nac26 nac09`; referencia
  con 4 hilos: `T558_PARCHE=ninguno T558_CONDS=a1`; alternativa: `T558_PARCHE=…/hilos1_t120.patch`.
- `comparar.py` escribe `COMPARACION.csv` (por territorio y variante: valores distintos, clave, estado, reloj, frente a T-507).
- Ficheros: `RESULTADOS_HILOS1.json` y `TABLA_HILOS1.md` (26 ejecuciones), `RESULTADOS_HILOS4_AMPLIACION.json` (3),
  `RESULTADOS_HILOS1_T120.json` (4).

## Límites
- 4 ejecuciones por territorio en los cinco de T-519 y 2 en la ampliación; una sola clase de máquina; sin GitHub.
- La referencia con 4 hilos de Valladolid, La Rioja y Burgos es de una ejecución: en esos tres todas las etapas
  cierran, así que la repetición con 4 hilos no está en duda.
- No medidos: nac04, nac06, nac14, nac17, nac18, nac23, nac31, nac33, nac39, nac45, aut18 y aut19. En los de
  SIN_SOLUCION, un hilo podría encontrar plan o no; en los de óptimo, podría dar otro plan con la misma clave.

## Coste
Unos 100 min de reloj en local: 20 ejecuciones (46 min), ampliación (14 min) y alternativa (36 min).
