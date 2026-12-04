## 2026-12-03 — T-708 — La P40 se para si una provincia tiene un mapa más nuevo sin resultados

**Causa.** La simulación de P40 (run 47072121129) resolvía cada nacXX a la 00 vieja (437xxxxxxxx): `p40_resolver.ultima_valida` saltaba los runs nuevos de solo mapa (p. ej. 46998529785, `PUERTA_04_NO_VALIDADA`) y caía en el anterior; publicar habría subido los mapas antiguos en silencio. En el registro actual afecta a 30 territorios.

**Cambio.** `herramientas/p40_resolver.py` 1.2.0: si un run más nuevo que el elegido es una 00 (cualquier status) con M06 validado y sin puerta 04, para con `P40_PUERTA_04_PENDIENTE` y nombra el run. Copia anterior en `legacy/`. Sin cambios en workflows.

**Tabla de caminos del resolver que pueden caer en un producto anterior al más reciente**

| Camino | ¿Cae en uno más viejo? | Tratamiento |
|---|---|---|
| Run más nuevo SUCCESS, M06 validado, sin puerta 04 (caso real) | Sí (era el fallo) | PARA: `P40_PUERTA_04_PENDIENTE` |
| Run más nuevo con puerta 04 en verde | No (es el elegido) | Se publica |
| Run más nuevo FAILED con M06 validado y sin 04 | Sí (hay mapa nuevo) | PARA: `P40_PUERTA_04_PENDIENTE` |
| Run más nuevo FAILED sin mapa nuevo (M06 no validado, o 04 validada) | Sí, sin producto nuevo | Se salta, queda en `descartadas` y en el aviso `P40_00_DESCARTADA` |
| Run más nuevo sin M06 validado | Sí, sin mapa nuevo | Se salta, queda en `descartadas` |
| 00 «Reutilizar»: la 04 apunta a un run origen anterior | No: es el producto de ese run (`publish_run_id`) | Se publica el origen; el run de la 00 es el más nuevo |
| `resolver_cadena_publicacion` con run explícito (`RUN_IDS`) | No resuelve «el último»: valida solo ese run | Bloquea si la 04 no está validada |
| Registro ausente o duplicado | No aplica | Bloquea (`REGISTRO_00_AUSENTE`/`DUPLICADO`) |
| Sin ningún run válido | No aplica | `P40_SIN_00_VALIDA` |

**Pruebas.** `tests/test_t372_p40_equivalencia.py` 1.0.2: caso real (nac01, fixture congelado con procedencia, falla con el código anterior), caso sintético y paso del workflow; se ajustan dos tests que fijaban el comportamiento antiguo. Los 3 errores de `test_t379_3c_publicar` son `pyproj` ausente en este entorno (no relacionados).

**Riesgos.** Hasta que la 03/04 corra sobre los runs de solo mapa, la P40 de esos territorios se parará (es lo pedido). Fusionar en un hueco sin P40 en marcha.
