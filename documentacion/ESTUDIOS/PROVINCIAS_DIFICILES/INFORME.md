# Provincias difíciles del motor (Madrid, Málaga, Alicante, Barcelona, Murcia)

Estudio sin cambio de motor. Datos: `motor/datos/composicion/congreso_<prov>.csv` (mapas vigentes) y el grafo real de Málaga
(`pruebas/tests/fixtures/t666_malaga_2025`). Scripts de esta carpeta. Rama sin fusionar.

## 1. Qué hace hoy el motor
Ningún municipio que cabe bajo el techo (1,15 de la media) está partido: la regla de «no partir lo que cabe» ya se cumple en las cinco.
Lo difícil es la fracción sobrante de los municipios grandes y los enclaves.

| Provincia | K | Municipios partidos | Distritos con fragmento mezclado | Fuera de banda (exentos) |
|---|---|---|---|---|
| Madrid | 59 | 8 | 5 | ninguno |
| Málaga | 15 | 2 | 2 | Fuengirola −27 % |
| Alicante | 17 | 2 | 2 | ninguno |
| Barcelona | 50 | 5 | 3 | 08073 −22 % |
| Murcia | 13 | 2 | 2 | Águilas −69 % |

## 2. Dónde un reparto «en torno a los municipios grandes» mejoraría el mapa
Se mira si el municipio admite n distritos puros (n·0,85·media ≤ población ≤ n·1,15·media):
- **Elche (03065, 2,07 distritos):** admite 2 puros de ~119.000 (+3,6 %) y hoy va en 3 (97.819 + 97.773 + 42.693 mezclado con otros). Es el único caso claro.
- **Málaga ciudad (29067, 5,02):** hoy 4 núcleos a +13…+15 % y un resto de 63.162 mezclado con Rincón de la Victoria; el reparto en 5 de ~117.400 sería perfecto sobre el papel, pero depende de que los vecinos cierren (ver 3).
- **Madrid ciudad (28,68):** 28 núcleos y un resto de 44.600 que completa a Pozuelo (88.504). Hacerla en 29 puros dejaría a Pozuelo sin pareja (D-261): el resto es necesario.
- **Sin reparto puro posible** (la mezcla es inevitable con suelo 0,85 y techo 1,15): Móstoles-Alcorcón-Leganés-Getafe-Fuenlabrada-Pozuelo del grupo 1,48 a 1,64 de Madrid, Sabadell 08101 (2,39) en Barcelona, Marbella 29069 (1,34).
- Barcelona ciudad (14,28) y Murcia ciudad (3,92) ya salen en núcleos casi iguales.

## 3. Medido en Málaga (grafo real, 1.092 secciones)
- Fuengirola (84.857) linda solo con Benalmádena (78.787) y Mijas (94.320), indivisibles; el certificado «enclave bajo el suelo» se mantiene aunque se permitan 2 distritos mezclados por municipio partido (0 s).
- Bajar el suelo a 0,70 sin exención: sin solución en 533 s (presupuesto, no certificado).
- El mapa de hoy y la escalera no terminaron en 9 min con 4 procesos en paralelo; no hay medida de calidad propia todavía.
- Alicante, Madrid, Barcelona y Murcia: el grafo no está en el repo (solo en R2); no se ha podido repetir la prueba.

## 4. Elección para el propietario (cambia criterio del motor)
1. **Dejarlo como está.** Exenciones declaradas por la escalera (Fuengirola, Águilas, 08073). Coste cero, mapas válidos.
2. **Preferir núcleos puros equilibrados** (recomendada): como objetivo de calidad, no regla dura. Si un municipio admite n distritos puros, la formación los prefiere a un fragmento mezclado. Ganancia medida: Elche pasa de 3 a 2 distritos; Málaga a verificar. No cambia suelo, techo, K ni atomicidad. Hay que medir con los grafos de R2 antes de fusionar.
3. **Permitir partir el municipio indivisible más pequeño del enclave** (peldaño ③) en vez de exentar de suelo: elimina las tres exenciones de suelo, pero parte Benalmádena o Mijas, que hoy caben enteros. Contradice «no partir lo que cabe».
