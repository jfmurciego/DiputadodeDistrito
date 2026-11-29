# T-561 · Diseño: el exacto de Deslinde con un solo hilo (`HILOS = 1`, `MODELO` 1.1.0)

VERSIÓN: 1.0.0 · FECHA: 2026-11-29 · ANTERIOR: ninguna (fichero nuevo)

Solo diseño, para aprobación del propietario (D-216). No cambia el motor, no lanza ni publica nada.

Fuentes (todo lo que se cita sale de aquí; nada de memoria):
- **T-558**: rama `t558-exacto-un-hilo` (c75f6276): `docs/ESTUDIOS/T558_EXACTO_UN_HILO/INFORME.md` y `COMPARACION.csv`.
- **T-507**: `docs/ESTUDIOS/T507_EXACTO_K5/RESULTADOS.json` (4 hilos, Deslinde 1.2, nunca publicado).
- **Motor**: `main` 36959c8a: `paquetes/deslinde/src/deslinde/exacto.py` 1.1.0 (`HILOS = 4`, `MODELO = "1.0.0"`,
  `TIEMPO_DETERMINISTA = 60.0`) y `competicion.py` 1.6.0 (`Resultado.huella`, líneas 200-217).
- **Publicado**: `datos_abiertos/INDEX.json` (52 territorios), `territorios/<t>/evidencia/ejecuciones_completas/<run>.json`
  y `territorios/<t>/evidencia/generaciones_m06/<run de origen>.json` (campos `ganador`, `huella_resultado`, `motor`).
- **Duración de los runs**: `gh api repos/…/actions/runs/<id>` (`run_started_at`, `updated_at`) y `…/timing`.

## Qué pasa hoy
Con 4 hilos el exacto no se repite cuando una etapa no cierra: Tarragona da dos mapas y Castellón dos huellas; Badajoz y
Cantabria acaban distinto de un día a otro (T-558, tablas de la primera y la segunda parte). Con un hilo se repite
todo en los 20 territorios medidos: 50 de 50 ejecuciones, en reposo, con un núcleo y con carga (T-558, «Conclusión con
los 20 territorios», punto 1). El motor no es repetible, y el objetivo (08-11) es un motor que se ejecute miles de veces.

## 1. El cambio (una PR de motor, `no-automerge`)
- `exacto.py` 1.1.0 → 1.2.0: `HILOS = 4` → `HILOS = 1`; `TIEMPO_DETERMINISTA` se queda en 60 (T-558, alternativa con 120:
  no arregla nac41 y lleva nac43 a 567–599 s). `MODELO` "1.0.0" → "1.1.0". Cabecera: se corrige el aviso «con 1 hilo,
  Valladolid no cerraba la etapa 2», que ya no se cumple (T-558, primera parte).
- `MODELO` es lo que entra en la huella (`competicion.py`, `forma["exacto"]`): `HILOS` no entra (T-558: nac15 da la misma
  `huella_resultado` con 1 y 4 hilos). Por eso el cambio sube `MODELO`. Efecto: con D8 el bloque `exacto` está **siempre**
  en la huella, también con `NO_APLICA` (`competicion.py`, línea 209), así que `huella_resultado` cambia en todos los
  territorios D8, aunque el mapa solo pueda cambiar donde el exacto aplica.
- Test nuevo (`paquetes/deslinde/tests/test_exacto_modelo.py`): una tabla `MODELO → (HILOS, TIEMPO_DETERMINISTA)` con
  `"1.0.0": (4, 60.0)` y `"1.1.0": (1, 60.0)`; falla si `(HILOS, TIEMPO_DETERMINISTA)` no es el de `MODELO`, o si `MODELO`
  no está en la tabla. Cambiar `HILOS` sin subir `MODELO` (y sin fila nueva) rompe la CI.

## 2. Criterio de aceptación de la implementación (verificable en local, antes de fusionar)
1. `repetir.sh` de T-558 (`T558_PARCHE=ninguno`, ya con el cambio en la rama), dos ejecuciones por territorio en los 20
   medidos: mismo ganador, composición, `huella_resultado` y cota por etapa (todo a 1).
2. Composición y clave D8 iguales a las de T-558 con un hilo (`COMPARACION.csv`, variantes `hilos1` y `hilos1_parte2`):
   el cambio de `MODELO` solo cambia la huella, no el plan.
3. Ninguna competición pasa de 10 min (T-558: máximo 272 s, nac41; tope `T558_TOPE`).
4. El test del punto 1 falla con `HILOS = 4` y `MODELO = "1.1.0"`, y pasa con el cambio.

## 3. Qué mapas publicados cambian (comprobado con datos)
Los 52 mapas publicados salen de `motor2` **anterior a Deslinde 1.2**: runs de origen del 13 al 16-11 (`source_sha` en
`ejecuciones_completas/<run>.json`); Deslinde 1.2 es del 26-11 (#1035). Ninguno salió del motor que midieron T-507 y T-558.
De los 20 medidos, 18 están publicados (aut18 y aut19 no están en `INDEX.json`), y en los **18** el ganador publicado no
es el de T-558 con un hilo (`generaciones_m06/<run>.json`, campo `ganador`, frente a `COMPARACION.csv`):

| Publicado → 1 hilo | Territorios |
|---|---|
| ponderado → exacto | nac04, nac14, nac15, nac18 (Granada), nac23, nac33, nac39, nac41 (Sevilla), nac43 (Tarragona) |
| ponderado → vigente | nac17, nac20, nac26, nac31, nac45 |
| ponderado → ponderado con otra semilla | nac06 (s21827009 → s1701933260) |
| vigente → exacto | nac12 |
| exacto → vigente | nac09, nac47 (el exacto demuestra el óptimo; el vigente lo empata y puede ser el mismo mapa) |

Sevilla, Tarragona y Granada son los tres que cambian **frente a T-507** (4 hilos, Deslinde 1.2), no frente a lo
publicado. Frente a lo publicado cambian, previsiblemente, los 18; el mapa exacto se confirma con la composición al
regenerar. La parte de ese cambio que se debe a `HILOS = 1` (y no a Deslinde 1.2) es la de T-507 → T-558: nac41
(+1,3 km de frontera), nac43 (−14,3 km) y nac18 (6 → 5 partidas, −64,3 km; gana el exacto en vez del ponderado).

## 4. Qué se regenera y en qué orden (propuesta)
1. **Prueba (1 territorio)**: nac43 Tarragona (cambia de mapa, 185 s de competición en local). Pasa si la composición del
   runner es la de T-558 (`9d20d1f3b3cd`) y la competición dura menos de 10 min: misma salida en otra máquina.
2. **Ola 1 (17)**: los otros publicados de los 20 medidos, de menor a mayor reloj: nac26, nac33, nac14, nac47, nac17,
   nac45, nac06, nac04, nac23, nac20, nac39, nac31, nac12, nac15, nac09, nac18, nac41 (reloj en reposo con un hilo, T-558). Mismo criterio de composición.
3. **Ola 2 (13)**: los publicados con 2 ≤ K ≤ 4 que no se han medido con un hilo (el exacto aplica siempre): nac01, nac02,
   nac10, nac13, nac16, nac19, nac21, nac22, nac24, nac25, nac27, nac32, nac37 (`INDEX.json`, `n_distritos`).
4. **Ola 3 (resto, 21)**: los publicados donde el exacto no aplica. `HILOS` no cambia su mapa; su regeneración se debe a
   Deslinde 1.2 y a la huella, no a esta tarea, y puede ir en la campaña que el propietario decida.
aut18 y aut19 se regeneran con su campaña autonómica. Modo de la 00: lo fija el Operador con `lanzar-00` (cambia
Deslinde, así que los checkpoints M06 no valen; los runs de origen usaron «Generar desde fuente territorial acreditada»).
Cada ola, con ficha D-52 en `docs/autorizaciones/`, la frase del propietario y publicación aparte (`publicar-visor`).

## 5. Coste estimado
- **Runners**: 0 USD (repositorio público; `actions/runs/43786750220/timing`: `total_ms` 0).
- **Reloj** por territorio, de los runs de origen: Valladolid 51 min, Tarragona 52, Sevilla 67, Granada 120. Con un
  hilo la competición añade de −15 s a +178 s por territorio frente a 4 hilos (T-558).
- **Local (implementación)**: de 45 a 90 min para las 40 ejecuciones del criterio 1 (dos a la vez o en serie; las de un hilo
  duran 37–272 s según T-558, que gastó ~170 min en total con la ampliación y la alternativa).
- **Tokens**: el chat del implementador y el del Operador por ola; sin subagentes.

## 6. Cómo se vuelve atrás
- **Motor**: `git revert` de la PR (`HILOS = 4`, `MODELO = "1.0.0"`; la fila `"1.0.0"` del test sigue). La huella vuelve
  a la de 4 hilos, que no se repite: volver atrás es volver a un motor no repetible.
- **Visor**: cada publicación referencia blobs inmutables (`immutable_location` en `orchestracion/publicaciones_visor.json`);
  revertir el commit de publicación devuelve el mapa anterior sin regenerar nada.

## Qué recibe el propietario y qué pasa si no
Recibe un motor que da el mismo mapa en cada ejecución (50/50 en T-558) y la lista exacta de mapas que cambian. Si no se
aprueba, cada regeneración de Tarragona, Castellón, Badajoz o Cantabria puede dar otro mapa u otra huella, y el Gestor no
puede distinguir un cambio de código de uno de azar.

**Objeción (D-216)**: el criterio de la tarea cubre los 20 medidos; los 13 de la ola 2 (exacto aplicable, sin medir con
un hilo) quedan fuera, y con el modelo de la 1.0.0 La Rioja tardaba 379 s con un hilo (cabecera de `exacto.py`). Propongo medirlos en local (≈ 13 × 2 min)
antes de la ola 2, o aceptar el tope de 10 min como única garantía allí.
