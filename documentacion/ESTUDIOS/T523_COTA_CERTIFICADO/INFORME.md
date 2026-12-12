# T-523 · Cota y certificado (estudio interno, D-92)

Fecha: 2026-12-11. Criterio (informe T-509, apartado 4): «cota ≤ óptimo en 4 territorios; certificado de Sevilla con un segundo resolutor».
No toca el motor ni las huellas. Sin lanzar nada ni publicar. Cálculo en local (sesión cloud, 4 núcleos), `main` en 5b67e4dd.

## Qué se midió

- **Óptimo de referencia:** CP-SAT 9.14 con el modelo de T-296 (`optimo_d8.py`), clave D8 por etapas, sobre las entradas de hoy
  (población y seccionado 2025, reconstruidas con `bateria_motor.entradas_uno`).
- **Cota:** número de demarcaciones (partido judicial o comarca agraria) cuya población supera el techo de un distrito: no
  pueden quedar enteras en ningún plan válido, luego son una cota inferior de las partidas (E3). No usa resolutor
  (`cota_t523.py`).
- **Segundo resolutor:** HiGHS 1.16 con otra formulación (contigüidad por flujo de un producto en lugar de árbol padre/nivel;
  rotura de simetría por posición de la raíz). Etapa E3, con E1 = 0 y el tope de desvío de E2 fijados al valor de CP-SAT
  (`certificar_t523.py`). La relajación lineal de HiGHS vale 0 en todos: no sirve de cota.

## Resultado (partidas, E3)

| Territorio | K | Átomos | Cota combinatoria | Óptimo CP-SAT | HiGHS | Cota ≤ óptimo |
|---|---|---|---|---|---|---|
| Burgos (nac09) | 3 | 372 | 2 | 2 | **2, óptimo (102 s)** | sí, ajustada |
| Valladolid (nac47) | 4 | 226 | 2 | 2 | **2, óptimo (241 s)** | sí, ajustada |
| Lugo (nac27) | 3 | 67 | 2 | 3 | **3, óptimo (70 s)** | sí |
| Sevilla (nac41) | 16 | 112 | 5 | 9 | **sin cerrar** en 25 min | sí (5 ≤ 9) |

- **Cota ≤ óptimo: cumplido en los cuatro** (en Burgos y Valladolid la cota coincide con el óptimo).
- **Certificado con segundo resolutor: cumplido en Burgos, Valladolid y Lugo; NO en Sevilla.** HiGHS (2 hilos, 1.500 s) no
  encuentra ningún plan y su cota dual llega a 3; sin contigüidad (relajación, 4 hilos, 500 s) halla 12 y su cota dual sigue en 3.
  La brecha entre 5 (cota) y 9 (CP-SAT) queda sin cerrar por un segundo resolutor.
- Sevilla en CP-SAT: E1, E2 y E3 (partidas = 9) son OPTIMAL; E4 (frontera) no cierra en 120 s (mejor 796,9 km, cota 576,8 km).
  Deslinde (ganador «pulido») ya iguala las 9 partidas del óptimo.

## Desviaciones respecto al criterio y de T-466

- **La Rioja (nac26) no entra:** la puerta de geometría actual la bloquea (`GEOMETRY_INVALID_AUDITED`, solapes de 1,8 m² entre
  secciones 2611701002 y 2603603007). Se sustituye por Lugo (nac27), que sí construye.
- **Sevilla ya no es la de T-466:** con las entradas de hoy hay 112 átomos y 277 aristas (T-466: 111 y 274) y el óptimo es
  **9** partidas (T-466: 6). El 6 del piloto no se reproduce con estas fuentes; el test T-502 conserva el 6 literal y conviene
  revisarlo (no se toca aquí). Burgos (2) y Valladolid (2) coinciden en partidas con T-466.

## Para cerrar el certificado de Sevilla (si se quiere)

Exigiría un resolutor más potente o un modelo con cortes (p. ej. límite inferior por demarcación y por distrito) y varias
horas de cómputo; HiGHS con esta formulación no basta. Alternativa más barata: segundo CP-SAT con otra formulación
(flujo) y otra semilla, que no es un «segundo resolutor» en sentido estricto.

## Reproducir

```
PYTHONPATH=motor:motor/herramientas python documentacion/ESTUDIOS/T523_COTA_CERTIFICADO/cota_t523.py --out B --salida R nac41 nac09 nac47 nac27
PYTHONPATH=motor:motor/herramientas python documentacion/ESTUDIOS/T523_COTA_CERTIFICADO/certificar_t523.py --out B --cpsat EX --salida R --tiempo 1500 nac41
```
(`B`: batería con `entradas` y `competir`; `EX`: salida de `optimo_d8.py`; en este árbol `optimo_d8.py` necesita `motor/herramientas`
en `PYTHONPATH`.) Los JSON de salida están en la carpeta hermana «salidas».
