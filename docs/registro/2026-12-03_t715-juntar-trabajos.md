## 2026-12-03 — T-715 — P20: los cuatro trabajos de cabecera en uno

- Causa: en la P00 de campaña del lote 2 (run 47096278205, 15 provincias) cada provincia pagaba 22-23 trabajos, con el 57-72 % de
  su tiempo de máquina en preparación y unos 39 min de cola por el tope de 20 trabajos a la vez, frente a ~10 min de trabajo
  útil en serie (pared ~64 min). Cuatro de ellos, en cada una de las dos llamadas a P20 (`acreditar` y `p20`), eran la
  cabecera: «P20 Territorio y modo» (4 s), «Preparar contrato y reanudación» (52 s), «Entrada del motor» (4 s) y «Resolver
  contrato y tramo» (22 s), cada uno con su arranque y hasta 72 s de cola.
- Cambio: `p20-distritos.yml` 1.0.13 junta esos cuatro en un trabajo, `resolve` («P20 Preparar contrato y tramo»), con los
  mismos pasos, comandos, artefactos y códigos de salida en el mismo orden. Los `if` de job pasan a los pasos, el `env` de job
  de `resolve` a sus pasos, hay una sola descarga del código y las salidas de `entrada` salen como `entrada_<clave>`. El paso
  final «Motivo del fallo» deja un `::error` `P20_FALLO_<ID>` con el paso y el trabajo de la 1.0.12 al que pertenecía.
  Son 6 trabajos menos por provincia en la P00 (3 en cada llamada). El grupo de concurrencia territorial se queda: es por
  provincia (P10 y P20 del mismo territorio, T-375) y no cruza provincias. La espera de «P24 Acreditar evidencia» (3-12 s)
  viene del entorno `registro`, no de un grupo.
- Pruebas: `tests/test_t715_cabecera_p20.py` (equivalencia exacta con la 1.0.12 congelada y controles negativos; rutas
  «generar», botón, «acreditar» y ninguna; fallo provocado en un paso interno con su código y el de «Motivo del fallo»);
  `tests/_t715.deshacer` encadenado en `tests/_t379_3b` para las equivalencias anteriores; tests que leen P20.
  Ensayo en CI (`tests/test_t715_ensayo_cabecera.py`): el trabajo combinado corre entero paso a paso (`tests/_t715.ejecutar_trabajo`)
  en las dos llamadas de la cadena con su `with:` real, para tres territorios de la misma P00 en los tres estados de T-698
  (habilitado, pendiente, sin preparar), con P11 y P24 reales entre medias; el mismo recorrido con los cuatro trabajos de la
  1.0.12 da los mismos pasos, resultados, errores, salidas y artefactos. Sustituidos en las dos versiones: instalar/verificar
  el entorno geoespacial, bajar el ZIP del paquete por REST y la admisión de contrato de producción.
- Hallazgo (sin cambiar, igual en la 1.0.12): en la ruta «generar» el paso «Resolver territorio, edición y recorrido
  necesario» lee el catálogo de main y no el de la campaña; un territorio no habilitado en main y sin producto previo
  (pendiente o sin preparar) se para ahí. El ensayo lo fija.
- Riesgos: cambia la cadena; no se fusiona hasta después de las 52 (`no-automerge`). Un consumidor externo de los nombres de
  los trabajos viejos dejaría de encontrarlos (`metricas_proceso.JOBS_PLANIFICAR` sigue casando por «P20 Preparar contrato»).
  Las opciones B (P11/P12) y C (p00-cadena) esperan a #1309 y #1305. La D (que `p20` reanude desde el M03 de `acreditar`)
  queda como hallazgo para el propietario.
