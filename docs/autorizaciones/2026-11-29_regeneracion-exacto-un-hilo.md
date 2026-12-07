# Autorización de campaña 2026-11-29_regeneracion-exacto-un-hilo

VERSIÓN: 2.0.1
FECHA: 2026-12-01
ESTADO: BORRADOR (sin frase del propietario; no autoriza nada)
CAMBIOS: 2.0.1 — T-591a-2: el Gestor (`gestor-campanas.yml`) se retira; la condición 4 y el plan en seco de «Qué se lanza» ya no lo citan como camino de lanzamiento. Nada más cambia. 2.0.0 — D-236 y T-594: la regeneración es «solo los mapas» con población y seccionado de 2025, desde «P00 Campaña» (`p00-campana.yml`, «Generar desde fuente territorial acreditada»); los resultados de 2026 se incorporan después, reutilizando la copia durable. Condiciones 1 a 5 cumplidas (T-562, T-573 con #1103 y #1105, T-586, T-594 #1116 en `main`). Esta versión pide la frase solo para la fase «prueba» (Tarragona); Madrid y Barcelona y cada ola llevan su propia frase. Se retira la dependencia de las fichas A–D2 de la noche. 
MOTIVO: orden del Coordinador del 01-12 (Planificador): plan en seco «solo los mapas» de Tarragona, ficha cerrada con ese modo y frase en el chat del Operador.
  1.1.0 — (T-562, D-227) composición esperada de nac43 tras el pulido y tiempo esperado por territorio
  (medición local de T-562); la parada por 10 min pasa a la del tiempo esperado; pilotos de Madrid y Barcelona
  con su parada y la cota superior del pulido. 1.0.0 — ficha nueva, redactada por el Operador por encargo del Planificador vía Coordinador.
MOTIVO: 1.3.0: orden del Coordinador del 30-11 (T-573): sin la copia durable, cada producto territorial regenerado vuelve a caducar a los 14 días. Regenerar con el exacto a un hilo (T-561, `MODELO` 1.1.0, #1061) y la mejora local exacta (T-562), D-223 y D-226. 1.2.0: orden del Planificador del 30-11, porque las provincias sin M06 localizable reciben aquí sus resultados de 2026.
ANTERIOR: legacy/docs/autorizaciones/2026-11-29_regeneracion-exacto-un-hilo_v2.0.0.md

- Decisión: D-52 (autorización por campaña). Chat del Operador: el vigente cuando se dé la frase (hoy session_01KQDtFtZAFmbMHyrYt5nvU2).
- Frase literal del propietario: PENDIENTE. Debe nombrar esta ficha y la fase. Esta versión se pide solo para la fase «prueba» (nac43 Tarragona).
- Fecha y hora de la frase (Europe/Madrid): PENDIENTE.
- Caducidad: 14 días desde la frase, o antes si cambia `MODELO`, Deslinde o la mejora local.
- Gasto semanal al autorizar: medido el 2026-12-01 00:36Z, semana 2026-W49: 5.112 de 15.000 min (34,1 %); previsto de la prueba: hasta 120 min (0,8 %), acumulado resultante ≈ 35 % (sin aviso). Regla: se mide al pedir la frase (D-46, 15.000 min/semana; aviso al 70 %). Los runners cuestan 0 USD (repositorio público); el reloj se mide por la duración de los jobs.

## Condición previa (todas, antes de pedir la frase)
1. T-562 (mejora local exacta) fusionada en `main` y `main` en verde (D-226).
2. Composición esperada de la prueba tomada de la **medición local de T-562**: el valor `9d20d1f3b3cd` de T-558 deja de valer si T-562 cambia el mapa. Medición local de T-562 (PR #1068, 60 unidades por etapa, D-227): nac43 gana `pulido`, composición
   `15b3f2286b60ef34aa9953d80bdfb4f9e2168de3badc29129a40ab5794ea737e` (frontera 452,9 → 384,9 km).
   Tiempo esperado de la competición (local, 4 procesos a la vez; el runner puede variar): nac43 8 min; nac50 18 min;
   nac46 19 min; nac41 4 min; nac03 3 min; nac33 1 min. Sin medir: nac28 (Madrid no se adquiere en la nube) y nac08
   (el canónico da FALLO_M04 en local). D-227: el pulido puede tardar ~25 min por territorio.
3. Resuelto el exit 44 del piloto nac04 (P30 46277444492: «No existe un producto territorial certificado y reutilizable»). Por eso la regeneración va por la 00 y no por la P30 sola.
4. Ninguna fase se lanza con el Gestor: se retiró en T-591a-2. Cada fase va por «P00 Campaña» con «Cómo empezar» explícito («Regenerar desde la fuente acreditada», que nunca reutiliza), y su «Solo comprobar» (semáforo por territorio) se cita en esta ficha antes de pedir la frase. Antecedente, plan en seco del Gestor en local del 30-11 (`main` 0112f360, con T-572, registro 2026 simulado): `inicio=aprovechar fuentes` da «aprovechar_fuentes» para las 52; `inicio=reutilizar progreso` da «reutilizar» para las 52, que esta ficha prohíbe.
5. T-573: la PR-1 (herramientas para guardar en R2 el producto territorial completo y su auditoría, y leerlos desde el localizador) y la PR-2 (el paso de la 00 que los guarda al cerrar) fusionadas en `main` y `main` en verde. Sin ellas, la 00 de la campaña no deja copia durable y su producto territorial caduca a los 14 días.

## Límites
- **Qué se lanza (2.0.0):** «P00 Campaña» (`p00-campana.yml`) con `territorios=nac43`, `eleccion=vigente`, `inicio=Generar desde fuente territorial acreditada`, `modo=comprobar y lanzar`, `publicar=no`. Plan en seco del 01-12 sobre `main` 17cf4c90 con la herramienta del Gestor (`gestor_campanas_2.py plan`, que sigue en `motor/herramientas/`; el workflow se retiró en T-591a-2): `nac43` «solo_mapas», no publica, estado PENDIENTE_DATOS_OFICIALES; la 00 resuelve población y seccionado 2025, prepara el territorio, genera y la puerta lo permite. «Solo los mapas»: no carga resultados de 2026. La 00 antigua queda sin uso. Cambian Deslinde, el modelo y el año de la fuente (2025), así que los checkpoints M04/M06 no valen y «Reutilizar progreso existente» queda PROHIBIDO.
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
- **Qué elección carga:** la vigente en `main` al lanzar. Para que cada 00 cargue los resultados del 29-11-2026 hacen falta las condiciones A, B, C y D2 de la ficha `2026-11-29_noche-generales`; antes de D2 carga 2023. Las provincias que esa ficha deja FUERA por no tener M06 localizable reciben aquí sus resultados de 2026. Plan en seco de nac43 con el registro 2026 y este modo: `run_generate=true`, `run_prepare_electoral=true`, `run_incorporate=true`.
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
Estado: `BORRADOR` (lista para pedir la frase de la fase «prueba»). Último uso: —.
Una línea al Coordinador por run y al cierre; el fichero se actualiza en una PR de documentación del Operador (sin código).
