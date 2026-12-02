## 2026-12-02 — T-666b (sucesora T-666d) — Deslinde 1.7: escalera D-268 y modelo 2.0 con dos mixtos (PR-3 de la fase 2)

Criterios (D-216). Qué pasa hoy: cuando la formación global da un certificado, se para, y la única salida es una excepción por territorio. Además, el modelo falla cerrado si el contrato admite dos mixtos. Por qué: D-268 (escalera aprobada) y D-266 punto 3. Qué recibe el propietario: la escalera ①→④ con certificado en cada peldaño, en orden y solo en la unidad del núcleo; el modelo 2.0 con dos trozos mixtos por municipio; y cada uso registrado en el certificado y en el informe. Qué pasa si no: cada certificado sigue pidiendo una excepción a mano. Criterio de aceptación: (a) ningún territorio que hoy pasa cambia ni para con `FORMACION_GLOBAL_CERTIFICADO` (planificador); (b) un caso sintético por peldaño; (c) tabla parche → parte → test para P01-P07, P21-P29 y P43, con medición sin parche donde se pueda.

Causa: D-268.
Cambio:
- `paquetes/deslinde/src/deslinde/formacion.py` 1.2.0, modelo 2.0.0:
  - un gemelo opcional `m#2` por municipio partido que admite un segundo mixto (contrato o peldaño ④);
  - trozos disjuntos en el nivel 2; el segundo trozo es `:R2`;
  - la escalera en `formar(..., escalera=True)`. Tras un ③ elegido porque basta con su segundo mixto, viene ④ en la misma unidad;
  - T-666d, criterio del planificador sobre D-268: ① y ② se aplican según lo que contiene el núcleo, no según que el certificado sea local o global. Ante un «reparto global», prueba local (`_Provincia.enclaves_conjuntos`): indivisibles bajo el suelo cuyo único vecino es el mismo indivisible y que con él pasan del techo. ① en cada hoja (la más poblada primero) y ② en el indivisible con sus hojas, en ese orden y el primero que resuelve; si no los hay o no resuelven, ③ lleva esa evidencia («① no aplicable: no hay enclave bajo el suelo», …);
  - `validar` acepta las relajaciones registradas, y solo esas.
  - Sin gemelos ni escalera, nada cambia.
- `ddd_core/m04_formacion_global.py` 1.3.0 (opción A): un plan con peldaños se guarda aparte (`*_m04_plan_escalera.geojson.zip`) y M04 para con el certificado y los peldaños. Que M05, M06 y el validador los acepten es T-687.
- Deslinde 1.7.0. `tests/test_t666_formacion_global.py` 1.2.0 (fuera de alcance: más de 2 mixtos). Copias de las versiones anteriores en `legacy/`; `docs/MODULOS/M04_SOLUCION_INICIAL.md`; estudio en `docs/ESTUDIOS/T666B_DESLINDE_ENTRADAS/ESCALERA.md`.

Pruebas:
- `tests/test_t666b_escalera.py` (10 tests): modelo 2.0 (certificado con un mixto, plan con dos), ①, ① por enclave conjunto y su caso negativo, ② antes que ③ en un núcleo global con una unidad sobre el techo, ③ con la evidencia de que ① y ② no se aplican, ②, ③ seguido de ④, escalera agotada, el adaptador M04 no escribe la salida, determinismo.
- Sin parche, con la formación global forzada:
  - Fuengirola y San Fernando: ①, plan;
  - Cádiz con techo 1,15: ③ y ④ en Puerto Real, plan;
  - Mogán y Baleares con techo 1,15: plan sin escalera;
  - Cornellà y Cangas: sin solución en el presupuesto;
  - Águilas: «reparto global» → enclave conjunto con Lorca → ① en Águilas, plan (T-666d; antes, escalera agotada).
- Comunidades montables (aut01, aut02, aut07, aut11): 4 de 4 huellas iguales a `main`, sin certificado.
- Las 52 (montaje C, T-666d, M01-M05 desde cero con la rama final e6591102, que incluye la PR-2 revisada; mismo entorno: GEOS 3.13.1, shapely 2.1.1, numpy 2.5.3, OR-Tools 9.14.6206): 52 de 52 huellas M04 y M05 iguales a `main`, todas pasan y ninguna da certificado ni falla por el reparto declarado (`huellas_rama_pr3.csv`).
- T-666d, con el código final: Águilas sin parche pasa de «escalera agotada» (2.455 s) a ① en Águilas, plan válido (902 s); Cádiz con techo 1,15 sigue en ③ y ④ en Puerto Real (2.357 s), con la evidencia de que ① y ② no se aplican.

Modo de la 00: cambia la formación, así que va «Desde el principio». Los contratos con `physical_components` van con «Generar desde fuente territorial acreditada».

Riesgos: ① ante un «reparto global» solo cubre el enclave conjunto de hojas de un mismo indivisible (T-666d); otros enclaves conjuntos más anchos siguen a ③ y ④. ③ y ④ cuestan tiempo de CP-SAT (Cádiz, 1.650 s; Murcia, 2.455 s). Un plan con peldaños aún no es salida de M04 (T-687).
