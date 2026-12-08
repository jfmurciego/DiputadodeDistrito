---
paths:
  - "motor/modulos/04*"
  - "motor/modulos/05*"
  - "motor/ddd_core/m04*"
  - "docs/ESTUDIOS/N08_*"
  - "motor/herramientas/verificar_evidencia_n08_readonly.py"
  - "pruebas/tests/test_preflight_caceres_n08.py"
---

# Huellas M05 y evidencias N08

- La huella M05 (`huella_checkpoint_m05.engine_files`) es el cierre de imports `ddd_core` desde
  `motor/modulos/05_optimizar_distritos.py` (más `BASE_ENGINE` por ruta; T-108): tocar cualquiera, `motor/ddd_core/config.py`
  incluido, invalida los M05/M06 previos (para la 04, #346 con `--consume-certified-product`). Un import nuevo del
  motor por otra vía (subprocess, ruta no literal) lo detecta `pruebas/tests/test_huella_m05_motor_activo.py`.
- `motor/modulos/04_generar_semillas.py` entra en la evidencia pre-M04 de los contratos `physical_components` (Canarias,
  Baleares, Las Palmas, Santa Cruz de Tenerife): cambiarlo los obliga a «Generar desde fuente territorial acreditada».
- Cambiar M04 o M05 invalida los checkpoints: la P00 siguiente va con «Desde el principio».
- Las evidencias N08 (`docs/ESTUDIOS/N08_*`) fijan hashes de ficheros activos; si cambias uno, monta la copia
  archivada en `motor/herramientas/verificar_evidencia_n08_readonly.py` y en `pruebas/tests/test_preflight_caceres_n08.py`.
- El bucle de selección de checkpoints (job `resolver_interfaz` de `p20-distritos.yml`) baja de etapa (M06→M05→M04→M03) cuando el validador
  rechaza: para rehacer desde Mxx basta con rechazar. Los checkpoints caducan a los 14 días.

## Lecciones 08-11 (Coordinador)
- La huella M05 es ahora el cierre de imports desde `motor/modulos/05` (calculado, #547); antes era una lista a mano que apuntaba al v740 inactivo y no al v741. Tocar `motor/ddd_core/config.py` invalida M05/M06. La capa M04 solo mira `m04_*.py`: posible hueco igual.
- Lecciones 02-12 (T-666, T-666b; Coordinador): (1) El blob de M01/M02 entra en la identidad de la preparación previa a la
  formación (`_pre_m04_implementation_binding`): tocarlos, aunque no cambie ningún mapa, invalida la preparación de todos
  los territorios (lo detecta `test_reanudacion_m08_huerfano`, Ceuta); agrupar esos cambios en una sola PR. (2) Una línea
  base de huellas solo sirve con sus entradas (paquete, seccionado, contrato) y las versiones de GEOS/shapely/numpy: en
  otro entorno main dio huellas distintas en Badajoz y Pontevedra; comparar siempre rama frente a main en el mismo entorno
  (T-685). (3) CP-SAT: la contigüidad por flujo o cortes perezosos no cierra ni Málaga; árbol padre/nivel con etiqueta
  entera sí, y bloques de ½ cuota resuelven Madrid en 75 s; con `interleave_search` las asunciones no actúan (núcleo del
  certificado por eliminación). (4) `bateria_motor entradas --desde-fuente` usa el contrato `_2025` y deja en `motor/inputs/` el
  recorte del último territorio: para 2025 usar `_2026` y luego `motor/inputs/partes/reconstruir_fuentes.sh`. Al juzgar islas
  con Deslinde, pasar `DDD_PARTITION` o salen violaciones falsas.
- Lecciones 04-05/12 (T-687, T-689b, T-710, T-729, T-734; Coordinador): (1) Un sidecar de salida M04 se liga al plan (sha256 de pares sección→distrito), no al fichero (motor/modulos/04 reescribe el zip). En Deslinde, ③ con dos trozos mixtos necesita también ④ (Puerto Real). Medir 52 + comunidades en local ≈2 h (dos venv); Aragón (aut02) escribe M04/M05 en ejecuciones/local/. (2) El objetivo de M05 es lexicográfico (fuera de tolerancia antes que desvío): los exentos bloquean si cuentan en el primer nivel. La imagen de CI excluye motor/inputs/* y archivo/legacy/ddd_core: controles con fixtures en pruebas/tests/fixtures con su sha256; en la nube el INE falla por TLS (autonómicas 2023 desde el espejo OGC). (3) El filtro de hosts de imagenes_distritos valida también la redirección y entra en la huella (sorted(HOSTS)): cambiar un host invalida las fichas reanudables. (4) Al fusionar main no borres ni renombres legacy ajeno (lo citan ANTERIOR de otras PR); una verificación fail-closed por ruta necesita tabla de rutas y test de `acquire()` con fetcher None. (5) Al cambiar una política, busca con grep los tests que fijan la contraria; un cambio de versión no debe invalidar trabajo ya verificado por huella.
