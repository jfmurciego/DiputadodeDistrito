## 2026-12-02 — T-666 — Deslinde 1.4: formación global exacta (núcleo, fase 1)

Criterios (D-216). Qué pasa hoy: la formación por etapas fija los núcleos de cada municipio partido sin mirar a los vecinos. En 2025 se atasca en Madrid (se para: el resto de Leganés queda encerrado) y en Málaga (Fuengirola con Benalmádena, 163.644 sobre el techo de 137.324, que la optimización no arregla); hasta ahora se resolvía con parches por territorio. Por qué: D-265, D-266 y D-267 (núcleo aprobado). Qué recibe el propietario: una versión de Deslinde que decide a la vez el reparto de los municipios partidos y la agrupación de sus vecinos con las reglas de hoy, o da un certificado de infactibilidad en vez de pedir una excepción. Qué pasa si no: cada atasco sigue pidiendo un parche. Criterio de aceptación: (a) Madrid y Málaga 2025 con mapa válido o con certificado; (b) las provincias que hoy pasan, misma huella de formación y de optimización; (c) un caso imposible a propósito sale con su certificado; (d) tiempos medidos.

Causa: formación por etapas (núcleos antes que vecinos); Madrid, run 46834486074; Málaga, contrato nac29 2026 en local.
Cambio:
- `paquetes/deslinde/src/deslinde/formacion.py` (nuevo, modelo 1.0.0). Paso 0 con pruebas locales y certificado legible. Nivel 1 por municipios: árbol padre/nivel y cota de tránsito; es una relajación exacta y da el certificado «reparto global» con el núcleo mínimo de reglas. Nivel 2 por secciones: trozo de cada municipio partido y reparto del resto. Determinista (1 hilo, semilla 0, tiempo determinista) y con presupuesto total.
- Deslinde pasa a 1.4.0.
- `ddd_core/m04_formacion_global.py` (nuevo): entrada condicional y sonda de la optimización sobre una copia temporal.
- `modulos/04_generar_semillas.py` 7.7.0 (copia 7.6.0 en `legacy/`).
- `herramientas/huella_checkpoint_motor.py` 1.2.0: la capa de formación incluye Deslinde (copia 1.1.0 en `legacy/`).
- `docs/MODULOS/M04_SOLUCION_INICIAL.md`.
- Informe en `docs/ESTUDIOS/T666_DESLINDE_FORMACION_GLOBAL/INFORME.md`; página D-266 para el propietario en `PAGINA_D266.md`.

Pruebas:
- Local con las fuentes 2025 verificadas (sha256 de `fuentes_r2.json`). Madrid: mapa válido de 59 distritos, entre 103.243 y 138.012. Málaga: mapa válido tras la optimización (`hard=0`). Las 48 provincias medibles dan el mismo sha256 de formación y de optimización que `main`.
- `tests/test_t666_formacion_global.py` (12): factible, certificado global, certificado local, exención declarada, determinismo, presupuesto y entrada condicional.
- Tests de motor M04, huellas y R015 en verde.

Modo de la 00: cambia la formación, así que va «Desde el principio». Cambia `modulos/04`: los contratos con `physical_components` (Canarias, Baleares, Las Palmas y Santa Cruz de Tenerife) van con «Generar desde fuente territorial acreditada».

Riesgos: las islas con exenciones por partición siguen por la vía rápida (la global no aplica). La entrada depende de la optimización (sonda), cuya huella no entra en la capa de formación.
