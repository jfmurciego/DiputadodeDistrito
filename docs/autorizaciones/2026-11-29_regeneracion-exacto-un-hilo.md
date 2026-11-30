# Autorización de campaña 2026-11-29_regeneracion-exacto-un-hilo

VERSIÓN: 1.1.0
FECHA: 2026-11-30
ESTADO: BORRADOR (sin frase del propietario; no autoriza nada)
CAMBIOS: 1.1.0 — (T-562, D-227) composición esperada de nac43 tras el pulido y tiempo esperado por territorio
  (medición local de T-562); la parada por 10 min pasa a la del tiempo esperado; pilotos de Madrid y Barcelona
  con su parada y la cota superior del pulido. 1.0.0 — ficha nueva, redactada por el Operador por encargo del Planificador vía Coordinador.
MOTIVO: regenerar con el exacto a un hilo (T-561, `MODELO` 1.1.0, #1061) y la mejora local exacta (T-562), D-223 y D-226.
ANTERIOR: legacy/docs/autorizaciones/2026-11-29_regeneracion-exacto-un-hilo_v1.0.0.md

- Decisión: D-52 (autorización por campaña). Chat del Operador: el vigente cuando se dé la frase (hoy session_01KQDtFrBdPomBp75jyMxBMm).
- Frase literal del propietario: PENDIENTE. Debe nombrar esta ficha y la fase («prueba», «ola 1», «ola 2» u «ola 3»).
- Fecha y hora de la frase (Europe/Madrid): PENDIENTE.
- Caducidad: 14 días desde la frase, o antes si cambia `MODELO`, Deslinde o la mejora local.
- Gasto semanal al autorizar: se mide al pedir la frase (D-46, 15.000 min/semana; aviso al 70 %). Los runners cuestan 0 USD (repositorio público); el reloj se mide por la duración de los jobs.

## Condición previa (todas, antes de pedir la frase)
1. T-562 (mejora local exacta) fusionada en `main` y `main` en verde (D-226).
2. Composición esperada de la prueba tomada de la **medición local de T-562**: el valor `9d20d1f3b3cd` de T-558 deja de valer si T-562 cambia el mapa. Medición local de T-562 (PR #1068, 60 unidades por etapa, D-227): nac43 gana `pulido`, composición
   `15b3f2286b60ef34aa9953d80bdfb4f9e2168de3badc29129a40ab5794ea737e` (frontera 452,9 → 384,9 km).
   Tiempo esperado de la competición (local, 4 procesos a la vez; el runner puede variar): nac43 8 min; nac50 18 min;
   nac46 19 min; nac41 4 min; nac03 3 min; nac33 1 min. Sin medir: nac28 (Madrid no se adquiere en la nube) y nac08
   (el canónico da FALLO_M04 en local). D-227: el pulido puede tardar ~25 min por territorio.
3. Resuelto el exit 44 del piloto nac04 (P30 46277444492: «No existe un producto territorial certificado y reutilizable»). Por eso la regeneración va por la 00 y no por la P30 sola.

## Límites
- **Qué se lanza:** la 00 («P00 Campaña», `ejecucion-completa-proyecto.yml`, skill `lanzar-00`) por territorio, en modo **«Generar desde fuente territorial acreditada»**. Cambian Deslinde y el modelo, así que los checkpoints M04/M06 no valen y «Reutilizar progreso existente» queda PROHIBIDO.
- **Elección y territorios, en este orden (T-561 §4):**
  1. **Prueba:** nac43 Tarragona. Pasa si la composición del runner es la de la medición local de T-562 (`15b3f2286b60…`) y la competición
     dura < 30 min.
  1b. **Pilotos sin medición local (después de la prueba y antes de la ola 1), uno cada uno:** nac28 Madrid (K = 37)
     y nac08 Barcelona (K = 32). Su pulido no está medido (Madrid no se adquiere en la nube; en local, el canónico de
     Barcelona da FALLO_M04). Parada: si el pulido pasa de 60 min en el runner o la 00 se acerca al límite del job, se
     cancela, no se relanza y se lleva al propietario la regla determinista por K (punto c de D-227).
     Cota superior con los topes del pulido (`MODELO` 1.0.0): 30·K subproblemas (Madrid 1.110, Barcelona 960), con
     hasta 5 etapas × 60 ud = 300 ud cada uno (sin el tope acumulado, 333.000 y 288.000 ud). El tope de 1.200 ud
     acumuladas se mira antes de cada subproblema, así que el máximo real es 1.200 + 300 = 1.500 ud en los dos.
     Referencia local: Zaragoza, 546 ud en ~1.030 s (~1,9 s/ud), así que 1.500 ud ≈ 47 min en local.
  2. **Ola 1 (17):** nac26, nac33, nac14, nac47, nac17, nac45, nac06, nac04, nac23, nac20, nac39, nac31, nac12, nac15, nac09, nac18, nac41. Mismo criterio de composición donde haya medición local.
  3. **Ola 2 (13):** nac01, nac02, nac10, nac13, nac16, nac19, nac21, nac22, nac24, nac25, nac27, nac32, nac37. Antes, la medición local (D-216); el tope de 10 min ya no rige para el pulido (D-227: ~25 min por territorio).
  4. **Ola 3 (21):** el resto de los publicados.
- **Mapa/ensemble:** el exacto a un hilo de `main` (`MODELO` 1.1.0) con la mejora local de T-562.
- **Publica:** NO. Cada ola se publica aparte con P40 («Territorios») y su propia frase (`publicar-visor`); D-219 fija qué se republica.
- **Tope de coste:** prueba, 1 ejecución y 120 min de reloj; cada ola, 1 ejecución por territorio y 2 h de reloj por territorio.
- **Tope de reintentos:** 0 en la prueba. En las olas, 1 por territorio y solo ante un fallo transitorio de GitHub (red, artefacto no visible, cola atascada > 15 min sin jobs).
- **FUERA:** nac12 Castellón y nac43 Tarragona en la ola 1 hasta que la prueba pase; aut18 y aut19, que van en su campaña autonómica; nac48 Vizcaya (sin medir); cualquier P75, P40, borrado en R2 o fusión.
- **Condición de parada:** el primer fallo no transitorio; una composición distinta de la esperada; una competición de más de 60 min; un tope alcanzado; la caducidad; o una orden contraria del propietario (prevalece la más reciente, como D-223 sobre la frase de las 15:15 del 29-11).

## Ejecutado
| Hora | Territorio | Workflow y modo | Run | Resultado | Ejecuciones/min acumulados | Reintento (n/R) |
|---|---|---|---|---|---|---|

## Cierre
Estado: `BORRADOR`. Último uso: —.
Una línea al Coordinador por run y al cierre; el fichero se actualiza en una PR de documentación del Operador (sin código).
