## 2026-12-02 — T-666b — Deslinde 1.7: escalera D-268 y modelo 2.0 con dos mixtos (PR-3 de la fase 2)

Criterios (D-216). Qué pasa hoy: cuando la formación global da un certificado, se para, y la única salida es una excepción por territorio. Además, el modelo falla cerrado si el contrato admite dos mixtos. Por qué: D-268 (escalera aprobada) y D-266 punto 3. Qué recibe el propietario: la escalera ①→④ con certificado en cada peldaño, en orden y solo en la unidad del núcleo; el modelo 2.0 con dos trozos mixtos por municipio; y cada uso registrado en el certificado y en el informe. Qué pasa si no: cada certificado sigue pidiendo una excepción a mano. Criterio de aceptación: (a) ningún territorio que hoy pasa cambia ni para con `FORMACION_GLOBAL_CERTIFICADO` (planificador); (b) un caso sintético por peldaño; (c) tabla parche → parte → test para P01-P07, P21-P29 y P43, con medición sin parche donde se pueda.

Causa: D-268.
Cambio:
- `paquetes/deslinde/src/deslinde/formacion.py` 1.2.0, modelo 2.0.0:
  - un gemelo opcional `m#2` por municipio partido que admite un segundo mixto (contrato o peldaño ④);
  - trozos disjuntos en el nivel 2; el segundo trozo es `:R2`;
  - la escalera en `formar(..., escalera=True)`. Tras un ③ elegido porque basta con su segundo mixto, viene ④ en la misma unidad;
  - `validar` acepta las relajaciones registradas, y solo esas.
  - Sin gemelos ni escalera, nada cambia.
- `ddd_core/m04_formacion_global.py` 1.3.0 (opción A): un plan con peldaños se guarda aparte (`*_m04_plan_escalera.geojson.zip`) y M04 para con el certificado y los peldaños. Que M05, M06 y el validador los acepten es T-687.
- Deslinde 1.7.0. `tests/test_t666_formacion_global.py` 1.2.0 (fuera de alcance: más de 2 mixtos). Copias de las versiones anteriores en `legacy/`; `docs/MODULOS/M04_SOLUCION_INICIAL.md`; estudio en `docs/ESTUDIOS/T666B_DESLINDE_ENTRADAS/ESCALERA.md`.

Pruebas:
- `tests/test_t666b_escalera.py` (7 tests): modelo 2.0 (certificado con un mixto, plan con dos), ①, ②, ③ seguido de ④, escalera agotada, el adaptador M04 no escribe la salida, determinismo.
- Sin parche, con la formación global forzada:
  - Fuengirola y San Fernando: ①, plan;
  - Cádiz con techo 1,15: ③ y ④ en Puerto Real, plan;
  - Mogán y Baleares con techo 1,15: plan sin escalera;
  - Cornellà y Cangas: sin solución en el presupuesto;
  - Águilas: certificado «reparto global», escalera agotada.
- Comunidades montables (aut01, aut02, aut07, aut11): 4 de 4 huellas iguales a `main`, sin certificado. Las 52: medición pendiente de repetir (relevo de la sesión).

Modo de la 00: cambia la formación, así que va «Desde el principio». Los contratos con `physical_components` van con «Generar desde fuente territorial acreditada».

Riesgos: ① solo sale de un certificado local de enclave (límite en el estudio: Murcia). ③ y ④ cuestan tiempo de CP-SAT (Cádiz, 1.650 s; Murcia, 2.455 s). Un plan con peldaños aún no es salida de M04 (T-687).
