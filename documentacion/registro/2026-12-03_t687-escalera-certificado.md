## 2026-12-03 — T-687 — M05, M06 y el validador aceptan los peldaños ②–④ de la escalera D-268 solo con certificado

Criterios (D-216, aprobados por el propietario con los del Planificador). Qué pasa hoy: cuando la escalera de Deslinde 1.7 llega a un plan con los peldaños ②, ③ o ④, M04 lo guarda aparte y para, porque M05, M06 y el validador no aceptan esas relajaciones. Qué recibe el propietario: esas relajaciones se aceptan solo si llega el certificado de Deslinde, con su clase, su peldaño y las unidades del núcleo, y solo para esas unidades. Sin certificado, rojo como hoy. Qué pasa si no: cada caso sigue pidiendo una excepción por territorio (P06, Cádiz con techo 1,16). Criterios de aceptación:
- (1) el mismo plan pasa con certificado y da rojo sin él;
- (2) un certificado que nombra unidades distintas de las relajadas da rojo;
- (3) ninguno de los territorios que hoy salen cambia su huella;
- (4) revisión independiente.

Causa: D-268 (T-666b dejó la aceptación de ②–④ para esta tarea).
Cambio:
- `ddd_core/escalera_d268.py` 1.0.0 (nuevo): la regla común de M05, M06 y el validador.
  - Lee y valida el certificado (`ddd-certificado-escalera/1`): peldaño ②–④, la clase del certificado previo que lo justifica y las unidades del núcleo.
  - Va ligado al plan M04 (sha256 de los pares sección → distrito), no al fichero, porque `modulos/04` puede reescribir el zip al normalizar `ddd_unit_id`.
  - Da las relajaciones por municipio: ② el distrito sin techo y el municipio sin R-MUN-MIN; ③ R-MUN-MAX; ④ dos mixtos.
  - No es una dispensa genérica. Contra el plan M04, cada unidad nombrada debe existir y necesitar de verdad su relajación: ② su distrito pasa del techo; ③ ocupa más distritos que su máximo; ④ tiene más mixtos que el máximo del contrato.
  - Sin certificado no relaja nada. Uno mal formado, de ①, ligado a otro plan o que exime lo que no hace falta es `EscaleraError`: falla cerrado.
  - Frontera de confianza: el repositorio y la caché del run. El certificado no va firmado; lo protegen la huella del plan y estas comprobaciones.
- `ddd_core/m04_formacion_global.py` 1.4.0. Si la escalera llega a un plan que cumple el núcleo y solo usa ②–④, ese plan es la salida de M04 y el certificado se escribe al lado (`*_m04_certificado_escalera.json`); el informe lo cita en `formation.escalera_d268`. Con ①, o con un plan que no cumple, para como en 1.3.0. Cada ejecución borra antes el certificado anterior.
- M05: `modulos/05_optimizar_distritos.py` 7.8.9 y `ddd_core/m05_opt_engine_v741.py` 7.4.6. ② deja el distrito sin techo y fuera de la reparación (como D-83); ④ da dos mixtos en la disciplina municipal.
- `modulos/06_consolidar_distritos.py` 7.2.5: ② deja el distrito sin techo (`population_cap_exempt`); el diagnóstico lleva `escalera_d268`.
- `herramientas/validar_ejecucion.py` 1.3.7: ② techo y mínimo, ③ máximo y ④ mixtos, solo en los municipios del certificado; el informe lleva `escalera_d268`.
- Sin certificado, todo es igual que antes.
- Copias de las versiones anteriores en `legacy/`; `docs/MODULOS/M04_SOLUCION_INICIAL.md`, `M05_OPTIMIZACION.md` 1.4.9 y `M06_CONSOLIDACION_TERRITORIAL.md`.

Pruebas:
- `tests/test_t687_escalera_certificado.py` (12 tests). Cadena M05 → M06 → validador sobre un caso sintético con ②, ③+④ y ④:
  - sin certificado, rojo (techo, R-MUN-MIN, máximo y mixtos);
  - con certificado, verde;
  - con un certificado que nombra otro municipio en ②, ③ o ④, rojo;
  - con uno ligado a otro plan, rojo.
- Regla común: certificado de ①, clase que no justifica el peldaño, sin unidades o sin relajaciones, todo falla cerrado. Una unidad que no está en el plan, o una relajación que el plan no necesita (②, ③ o ④), también falla, al cargarlo y al construirlo en M04.
- Empaquetado: el certificado queda dentro de `io.cache.dir` o `io.runs.dir` en todos los contratos de producción. P20 empaqueta y restaura esas carpetas enteras: en la etapa siguiente y al «Reutilizar progreso», que restaura el artefacto de otro run con el mismo paso. Un checkpoint derivado a M04 lo conserva.
- Adaptador M04: ③+④ escribe la salida y el certificado; ① sigue parando (`tests/test_t666b_escalera.py`).
- Tests de M04, M05, M06, Deslinde, gobernanza y huella M05: 203 pasan y 6 se omiten, sin fallos.
- Huellas (criterio 3), con CPython 3.11.13 exacto y `requirements.lock` (más `requirements-exacto.lock`), en dos venv limpios (A y B), cada uno con su `git worktree` de la rama (a4435c96), `PYTHONHASHSEED=0`:
  - Las 52 (montaje de T-685: `entradas2026.py` y `formacion_y_optimizacion.sh`): **52 de 52 iguales** a `LINEA_BASE.json` en A y en B. 50 tienen huella; nac26 y nac45 fallan antes de la formación, como en la línea base. Ninguna da certificado de escalera. Detalle en `docs/ESTUDIOS/T687_ESCALERA_CERTIFICADO/huellas_52.csv`.
  - Comunidades montables (aut01, aut02, aut07 y aut11; contrato `_2025` y, en Extremadura, unidades internas): **4 de 4 huellas M04 y M05 iguales** a `main` (0f1fd5a5) en el mismo entorno (`huellas_comunidades.csv`).
  - Las otras 15 comunidades usan los seccionados INE 2023 y 2024, que no se pueden bajar desde la nube (ver T-666b, INFORME): sin medir. Medidos: 56 de 71.

Huellas de implementación y de resultado:
- Cambia la huella de implementación: M04, por `herramientas/huella_checkpoint_motor.py` 1.5.0, que mete `ddd_core/escalera_d268.py` en la capa M04; y M05, por el cierre de imports de `modulos/05`. La 00 va «Desde el principio».
- Las huellas de resultado (M04 y M05) de los territorios medidos no cambian: ver Pruebas.

Límite: la estrategia GerryChain de M05 y la competición de motor2 (P30) no leen el certificado. Si un plan certificado entra en ellas, lo juzgan con las reglas del contrato sin relajar:
- el distrito de ② cuenta sobre el techo;
- en ③ y ④, R-MUN-MAX y un solo mixto.
Así que ese plan no pasa como válido por esa vía: falla cerrado (rojo), nunca acepta una relajación sin certificado. Para que esa vía lo acepte, hace falta una tarea aparte.
