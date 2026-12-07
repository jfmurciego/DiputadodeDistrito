## 2026-11-30 — T-590 — Limpieza 4: formularios de la campaña nueva, la publicación académica y la verificación del motor

- **Causa**: D-235 (diseño T-585, §3 y §E3): tres formularios llevaban opciones técnicas o con nombres poco claros. La campaña
  nueva mostraba «Inicio», «Modo» y «2026-11 (ensayo)»; la publicación académica, la casilla de la serie de DOI; la verificación
  del motor, una opción con código de módulo y versión.
- **Cambio** (sin tocar la «P00 Campaña» antigua, `activacion-por-eleccion.yml`, P90 ni los pasos internos):
  - `p00-campana.yml` 1.1.0: cinco opciones con nombre visible en castellano llano y su valor por defecto: Territorios (obligatorio),
    Elección («legislatura vigente»), Cómo empezar («Regenerar desde la fuente acreditada»), Qué hacer («Solo comprobar») y
    Publicar al terminar («no»). «2026-11 (ensayo)» ya no se ofrece. Dentro del workflow cada valor se traduce al de siempre
    (`vigente`, `Reutilizar progreso existente`, `Ejecutar desde el principio`, `comprobar y lanzar`): la prueba de humo de la PR,
    los permisos y la cadena no cambian. Antes → después: 5 opciones → 5 opciones (nombres y valores nuevos; Elección pasa de 2 valores a 1).
  - `p50-publicacion-academica.yml` 1.3.0: sale la casilla `concepto_nuevo`; el paso real recibe `CONCEPTO_NUEVO: 'false'` (su valor
    por defecto). 4 opciones → 3. Si Zenodo no admite seguir la serie de DOI, el depósito falla y deja el borrador.
  - `p80-verificacion-motor.yml` 1.1.0: la opción el motor antiguo, nombrado por código de módulo, pasa a «motor anterior» y la ayuda deja de llevar códigos de módulo
    y versión. 2 opciones → 2 (un valor renombrado); `if` del job actualizado.
  - Copia de la versión anterior en `legacy/workflows/` de cada uno; se borra la anterior a ella (regla de poda, T-588): 224 ficheros.
- **Pruebas** (sin debilitar): `test_t379_3_p00_yaml` fija descripciones, valores por defecto y opciones literales del diseño y la
  traducción de cada valor nuevo al antiguo; `test_t434_p50_retomar` y `test_t438_p50_informe_log` exigen que lo único que desaparece sea
  `concepto_nuevo` (con `default: false`) y que el paso real lo reciba fijo en `false`; `test_t369_p80_equivalencia` y
  `test_bateria_motor` fijan el valor nuevo; `test_t553_permisos_workflows`, `test_t585_lista_workflows` y
  `test_t585_poda_legacy_workflows` en verde. No hay bloques `run:` nuevos (solo expresiones).
- **Riesgos**: una ficha o un script que lance la campaña con los valores viejos (`inputs[modo]=comprobar y lanzar`, `inputs[inicio]=Reutilizar progreso existente`)
  será rechazado por GitHub; el ejemplo de la skill `lanzar-campana` se actualiza en esta PR a los valores nuevos (`Solo comprobar`, `Comprobar y lanzar`). `zenodo_deposito.py` 1.2.1 corrige el texto del error de serie de DOI (ya no manda marcar la casilla; lógica idéntica). Sin efecto en huellas ni checkpoints.
