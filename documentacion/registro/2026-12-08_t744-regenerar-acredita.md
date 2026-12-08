## 2026-12-08 — T-744 — «Regenerar desde la fuente acreditada» planifica la acreditación pre-M04

- **Causa.** En «Regenerar» el plan se hace antes de P11 y lee `main`, donde la evidencia M03U seguía válida: `acreditar=false` y el job de acreditación se saltaba. P11 registra después una evaluación PENDING en la campaña y P20 caía siempre en `CAP_PRE_M04_EVIDENCE` (aut02, aut07 y aut12 tras #1358).
- **Cambio.** `motor/herramientas/p00_funciones.py` 1.1.0 (copia 1.0.0 en `legacy/herramientas/`): con `catalog_source` el plan marca `acreditar` y `pre_m04_accreditation_planned` en true, de modo que corre el job de acreditación existente dentro de la campaña y P20 recibe la M03U nueva. «Desde el principio» y «Reutilizar» planifican igual que antes. Decisión del Planificador (opción 2, D-282).
- **Coste.** «Regenerar» añade el job `acreditar` (un job) a todo territorio en ese modo, no solo a aut02, aut07 y aut12.
- **No toca.** Motor, huellas, la acreditación en sí ni `p00-cadena.yml`.
- **Pruebas.** `tests/test_t613_funciones_p00.py`: Regenerar con evidencia válida da acreditar=true y pre_m04_accreditation_planned=true; los otros dos modos, sin cambio. `ManifiestoTerritorial::test_argumentos_del_manifiesto` falla igual en `main` en local (entorno sin geopandas).
- **Riesgo.** Falta la prueba real: el Operador prueba Regenerar con aut12 dentro de la ficha.
