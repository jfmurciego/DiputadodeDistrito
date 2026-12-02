## 2026-12-02 — T-666 — Deslinde 1.4: formación global exacta (núcleo, fase 1)

Criterios (D-216). Qué pasa hoy: la formación por etapas fija los núcleos de cada municipio partido sin mirar a los vecinos. En 2025 se atasca en Madrid (se para: el resto de Leganés queda encerrado) y en Málaga (Fuengirola con Benalmádena, 163.644 sobre el techo de 137.324, que la optimización no arregla); hasta ahora se resolvía con parches por territorio. Por qué: D-265, D-266 y D-267 (núcleo aprobado). Qué recibe el propietario: una versión de Deslinde que decide a la vez el reparto de los municipios partidos y la agrupación de sus vecinos con las reglas de hoy, o da un certificado de infactibilidad en vez de pedir una excepción. Qué pasa si no: cada atasco sigue pidiendo un parche. Criterio de aceptación: (a) Madrid y Málaga 2025 con mapa válido o con certificado; (b) las provincias que hoy pasan, misma huella de formación y de optimización; (c) un caso imposible a propósito sale con su certificado; (d) tiempos medidos.

Causa: formación por etapas (núcleos antes que vecinos); Madrid, run 46834486074; Málaga, contrato nac29 2026 en local.
Cambio:
- `paquetes/deslinde/src/deslinde/formacion.py` (nuevo, modelo 1.0.0):
  - paso 0 con pruebas locales y certificado legible;
  - nivel 1 por municipios, con árbol padre/nivel y cota de tránsito. Es una relajación exacta y da el certificado «reparto global» con el núcleo mínimo de reglas;
  - nivel 2 por secciones: el trozo de cada municipio partido y el reparto del resto;
  - solo aplica con disciplina municipal y un mixto por municipio partido; si no, «modelo no aplicable», para que nunca haya un certificado falso;
  - determinista (1 hilo, semilla 0, tiempo determinista) y con presupuesto total.
- `TOPE_RELOJ` (5.400 s) y `TOPE_SONDA` (1.800 s) dependen de la máquina. En un runner lento pueden dar «sin solución» o conservar la formación rápida, pero nunca un certificado ni otro plan.
- Deslinde pasa a 1.4.0.
- `ddd_core/m04_formacion_global.py` (nuevo): entrada condicional.
  - Solo derivan a la global los atascos de la búsqueda (`es_atasco`); los fallos de datos o de contrato salen como hoy.
  - Si la sonda de la optimización falla o agota su tope, se conserva la formación rápida.
  - Si la carga falla, la traza queda en el log y manda la causa original.
- `modulos/04_generar_semillas.py` 7.7.0 (copia 7.6.0 en `legacy/`).
- `herramientas/huella_checkpoint_motor.py` 1.2.0 (copia 1.1.0 en `legacy/`). La capa de formación incluye `deslinde/__init__.py`, `formacion.py`, todo `deslinde/reglas/`, `exenciones.py` y `ddd_core/population_cap_exemptions.py`. La optimización que usa la sonda queda fuera, justificado en la cabecera.
- `docs/MODULOS/M04_SOLUCION_INICIAL.md`.
- Informe, comparación reproducible y página D-266 en `docs/ESTUDIOS/T666_DESLINDE_FORMACION_GLOBAL/`.

Pruebas:
- Local con las fuentes 2025 verificadas (sha256 de `fuentes_r2.json`). Madrid: mapa válido de 59 distritos, de 103.243 a 138.012; tras la optimización, `hard=0`. Málaga: mapa válido tras la optimización (`hard=0`).
- Huellas de formación y optimización, `main` frente a la rama con las mismas entradas:
  - montaje estilo T-521a (seccionado real y 65034 normalizado, desde cero frente a `main@f7249e67`): **50 de 52 iguales**, La Rioja y Toledo incluidas; solo cambian Madrid y Málaga;
  - montaje de la batería: 48 de 48.
- Las huellas de T-521a no se reproducen con ningún montaje reconstruible, tampoco con `main`: su paquete sintético no está guardado. Es una diferencia de montaje, no de código. Scripts y tablas en `comparacion/`.
- `tests/test_t666_formacion_global.py` (18):
  - factible, certificados global y local, exención declarada, determinismo, presupuesto y fuera de alcance;
  - entrada condicional y `es_atasco` con mensajes reales;
  - Málaga 2025 con fixture de procedencia acreditada: sin la exención, certificado; con ella, `formar` da un plan válido.
- Regresión certificada de la formación, huellas, motor de formación, N08 y R015: en verde.

Modo de la 00: cambia la formación, así que va «Desde el principio». Cambia `modulos/04`: los contratos con `physical_components` (Canarias, Baleares, Las Palmas y Santa Cruz de Tenerife) van con «Generar desde fuente territorial acreditada».

Riesgos: las islas con exenciones por partición siguen por la vía rápida (la global no aplica). La entrada depende de la optimización (sonda), cuya huella no entra en la capa de formación.
