# T-558 · ¿Se repite el exacto de Deslinde con un solo hilo?

Fecha: 2026-11-29. Código: rama `t519-repeticion-exacto` (01c7f0f6, motor igual que `main` 86141b36, Deslinde 1.2) con el
parche `hilos1.patch` (`HILOS = 1` en `paquetes/deslinde/src/deslinde/exacto.py`) aplicado solo en la copia de trabajo.
Sesión cloud, 4 núcleos; Python 3.13.18, ortools 9.14.6206. En local, con el motor real. No se ha lanzado nada, no se
ha publicado nada y el motor de `main` no cambia (decisión D-219).

## Resultado
(Primera parte, 8 territorios. Los 12 restantes y la conclusión sobre los 20, en «Segunda parte», al final.)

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

## Segunda parte: los 12 que faltaban
Mismo método y mismo código (`hilos1.patch` solo en la copia de trabajo): por territorio, una ejecución en reposo y otra
con carga (`T558_CONDS="a1 c"`), con tope de 10 min por competición (`T558_TOPE`, nuevo en `repetir.sh` 1.2.0; no saltó
en ninguna). Referencia del mismo día con 4 hilos: una ejecución en reposo (`T558_PARCHE=ninguno T558_CONDS=a1`).
Ficheros: `RESULTADOS_PARTE2.json`, `TABLA_PARTE2.md`, `RESULTADOS_HILOS4_PARTE2.json`; `COMPARACION.csv` regenerado
con todas las variantes y una columna nueva, `mapa_T507` (huella del plan ganador frente a la de T-507).

| Territorio | Valores distintos (2 ejec.) | Ganador (1 hilo) | Clave D8 con 1 hilo | Frente a T-507 | Exacto con 1 hilo: estado · etapa que no cierra (cota) | Composición / `huella_resultado` | Huella frente a 4 hilos hoy | Reloj reposo / carga, 1 hilo · 4 hilos (s) |
|---|---|---|---|---|---|---|---|---|
| nac33 (Asturias) | todo 1 | exacto | 0 · 5,49 % · 5 · 385,4 km · 13,49 % | iguala, mismo mapa | óptimo · todas cierran | `ccd96e483de4` / `3a9941433a19` | igual | 45 / 45 · 50 |
| aut19 (Melilla) | todo 1 | ponderado | 6 · 42,00 % · 1 · 38,5 km · 74,99 % | iguala, mismo mapa | óptimo · todas cierran | `f30f6e2b6a47` / `2d87e9dee004` | igual | 61 / 61 · 60 |
| nac14 (Córdoba) | todo 1 | exacto | 0 · 0 % · 5 · 621,2 km · 7,14 % | iguala, mismo mapa | óptimo · todas cierran | `a5ff15187be4` / `f99e17a9d19c` | igual | 63 / 61 · 50 |
| nac45 (Toledo) | todo 1 | vigente | 0 · 0 % · 7 · 584,4 km · 6,58 % | iguala, mismo mapa | sin solución · fuera (cota 0) | `dfb35a3b9490` / `35579ef31cbd` | igual | 108 / 112 · 68 |
| nac17 (Gerona) | todo 1 | vigente | 0 · 0 % · 7 · 434,1 km · 6,65 % | iguala, mismo mapa | sin solución · fuera (cota 0) | `b2e9821f5406` / `7c2d5eaf0cd9` | igual | 107 / 111 · 70 |
| nac06 (Badajoz) | todo 1 | ponderado | 0 · 0 % · 6 · 635,8 km · 7,90 % | iguala, mismo mapa | sin solución · fuera (cota 0) | `d3a663bf4957` / `6c09cfe51a19` | **otra** (con 4 hilos el exacto halló plan: mejor válido, exceso sin cerrar) | 109 / 110 · 94 |
| nac04 (Almería) | todo 1 | exacto | 0 · 0 % · 4 · 363,9 km · 7,31 % | iguala, mismo mapa | óptimo · todas cierran | `946f5ff273ca` / `ab1c9652ec5d` | igual | 116 / 116 · 71 |
| nac23 (Jaén) | todo 1 | exacto | 0 · 0 % · 5 · 524,2 km · 7,51 % | iguala, mismo mapa | óptimo · todas cierran | `aa9211552549` / `fcc5d6211389` | igual | 118 / 119 · 71 |
| nac39 (Cantabria) | todo 1 | exacto | 0 · 0 % · 4 · 139,5 km · 7,86 % | iguala, mismo mapa | óptimo · todas cierran | `cb3f782af3d7` / `0f5dd101a1f3` | **otra** (con 4 hilos, sin solución y gana el vigente: 147,3 km) | 137 / 145 · 45 |
| nac31 (Navarra) | todo 1 | vigente | 0 · 0 % · 5 · 290,2 km · 7,93 % | iguala, mismo mapa | sin solución · fuera (cota 0) | `feaa0f02abe9` / `eba679517756` | igual | 141 / 154 · 100 |
| aut18 (Ceuta) | todo 1 | canónico | 12 · 3,59 % · 1 · 36,8 km · 29,53 % | iguala, mismo mapa | óptimo · todas cierran | `14b86d4cc27f` / `252c988b8bd7` | igual | 236 / 241 · 235 |
| nac18 (Granada) | todo 1 | **exacto** | 0 · 0 % · **5** · **400,0 km** · 7,35 % | **mejora**: 1 partida menos y −64,3 km (T-507: ponderado, 6 · 464,3 km · 5,17 %) | mejor válido · frontera (cota 145,3 km) | `4459fabdf539` / `c920e5e72aa3` | **otra** (con 4 hilos, sin solución, como en T-507) | 241 / 240 · 63 |

- **Se repite en los 12.** Cada territorio da un solo ganador, composición, `huella_resultado`, estado y cota por etapa
  en reposo y con carga (24 de 24). Con 4 hilos, el mismo día, nac39 y nac06 acaban distinto que en T-507.
- **Los cinco sin solución en T-507.** Con un hilo, nac06, nac17, nac31 y nac45 siguen sin solución: la primera etapa
  (fuera de tolerancia) acaba UNKNOWN, sin plan, con cota 0; ganan los mismos que en T-507. nac18 sí encuentra plan:
  cierra fuera, exceso y partidas, deja abierta la frontera (cota 145,3 km) y gana el exacto.
- **Tiempo.** Máximo 241 s (nac18, aut18); reposo y carga difieren ≤ 13 s. Frente a 4 hilos: de −5 s (nac33) a +178 s (nac18).

### Conclusión con los 20 territorios
1. **Se repite en los 20**: 50 de 50 ejecuciones con un hilo dan todo a 1 (26 en la primera parte, 24 en esta).
2. **Mapa publicado (frente a T-507, 17 territorios)**: cambia en 3, nac41, nac43 y nac18; el ganador solo en nac18
   (del ponderado al exacto). Los otros 14 conservan el mapa.
3. **Huella**: frente a 4 hilos cambia en 6 de 20 (nac20, nac41, nac43, nac06, nac18, nac39) y quizá nac12. Con 4 hilos
   la referencia no es fija (nac39 y nac06 salen hoy distinto que en T-507): la huella con un hilo es la estable.
4. **Clave**: empeora solo en nac41 (+1,3 km de frontera, 0,17 %; mismas partidas y exceso). Mejora en nac43 (−14,3 km)
   y nac18 (6 → 5 partidas, −64,3 km). Iguala en el resto.
5. **Ninguna pasa de 10 min**: máximo 272 s (nac41); en esta parte, 241 s.
6. El criterio de aceptación de la primera parte se cumple en los 20 (en reposo y con carga). La recomendación no cambia:
   `HILOS = 1` con el tiempo actual y `MODELO` 1.1.0.

Coste de la segunda parte: unos 70 min de reloj en local (24 ejecuciones con un hilo, 12 con 4 y la adquisición de entradas).
