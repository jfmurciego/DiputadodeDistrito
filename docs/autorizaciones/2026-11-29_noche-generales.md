# Autorización de campaña 2026-11-29_noche-generales

VERSIÓN: 1.0.0
FECHA: 2026-11-29
ESTADO: BORRADOR (sin frase del propietario; no autoriza nada)
CAMBIOS: ficha nueva, redactada por el Operador por encargo del Planificador vía Coordinador (T-564).
MOTIVO: preparación electoral de las 52 provincias con los resultados del Congreso del 29-11-2026 (`docs/NOCHE_29-11_HOJA_OPERADOR.md`, apartado E).
ANTERIOR: ninguna (fichero nuevo)

- Decisión: D-52 (autorización por campaña). Chat del Operador: el vigente cuando se dé la frase (hoy session_01KQDtFrBdPomBp75jyMxBMm).
- Frase literal del propietario: PENDIENTE. Debe ser: «Autorizo 2026-11-29_noche-generales tal como figura en la ficha (gasto semanal N %).»
- Fecha y hora de la frase (Europe/Madrid): PENDIENTE.
- Caducidad: 2026-12-02 23:59 (Europe/Madrid).
- Gasto semanal al autorizar: el Operador lo mide antes de pedir la frase y pone N % (D-46: 15.000 min/semana; aviso al 70 %). Los runners cuestan 0 USD (repositorio público); cuenta el reloj de los jobs.

## Condición previa (todas, antes de pedir la frase)
1. **A:** el release `fuente-infoelectoral-02202611` existe con el ZIP de Interior por mesa, sin modificar, y la URL oficial anotada. A las 23:40Z del 29-11 aún NO existía.
2. **B:** los 52 contratos 2026 válidos, fusionados en `configuracion/contratos_infoelectoral.yaml` y con `main` en verde.
3. **C:** las siglas resueltas (código 0 del generador, o la homologación decidida por el propietario y fusionada).
4. **D:** la #1067 (opción A, legislatura vigente 2026) fusionada en `main` y `main` en verde: sin ella, `eleccion=vigente` sigue leyendo 2023.

## Límites
- **Qué se lanza:** P10 Fuentes (`p10-fuentes.yml`), tipo «P12 electorales», `eleccion=vigente` (ya en 2026), `regenerar` según la hoja; **un territorio por ejecución**. Después, M07/M08 y la puerta 04, tal como los encadena el propio flujo.
- **Elección y territorios:** Congreso 2026-11-29, nac01…nac52. Primero un piloto (nac22 Huesca, el probado en local); si pasa, el resto en tandas de 10 como máximo.
- **Mapa/ensemble:** los mapas vigentes publicados, con la tabla de equivalencia 2026→2023 (D-65/D-99: la sección partida va entera al distrito de más población).
- **Publica:** NO. La P40 lleva una frase propia del propietario esa noche (D-99).
- **Tope de coste:** 52 ejecuciones en total, una por territorio, y 60 min de reloj por ejecución. Si se pasa, se para.
- **Tope de reintentos:** 1 por territorio y solo ante un fallo transitorio de GitHub (red, artefacto no visible, cola sin jobs > 15 min); 5 reintentos en toda la campaña.
- **FUERA:** autonómicas (aut*), P30/00 de regeneración (ficha `2026-11-29_regeneracion-exacto-un-hilo`), P40/P50/P75, borrados en R2, fusiones, retocar el ZIP de Interior (si el formato no encaja, apartado F).
- **Condición de parada:** el primer fallo no transitorio (D-52); `FORMATO_NO_ENCAJA`; un tope alcanzado; la caducidad; o una orden contraria del propietario (prevalece la más reciente).

## Ejecutado
| Hora | Territorio | Workflow y modo | Run | Resultado | Ejecuciones/min acumulados | Reintento (n/R) |
|---|---|---|---|---|---|---|

## Cierre
Estado: `BORRADOR`. Último uso: —.
Una línea al Coordinador por run y al cierre; el fichero se actualiza en una PR de documentación del Operador (sin código).
