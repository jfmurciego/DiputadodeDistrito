# Traspaso del Coordinador · 2026-12-05

Predecesora: session_01KQDtFsRapKvmmZaWddgWeF (relevo por contexto, D-160).

## Estado
- `main` en verde (última fusión #1346, 2068a28). Cola de PR vacía a las 09:00Z.
- Fusionadas el 04-12 y el 05-12: #1337, #1339, #1316, #1311, #1336, #1338, #1340, #1286, #1291, #1342, #1287, #1343, #1301, #1341, #1335, #1315, #1293, #1205, #1344, #1346.
- Las 52 nacionales están cerradas con mapa. Tema 1 en 🟢 (T-733).
- Tema 12: la hoja de imágenes se cerró con 284 de 295 (run 47322369735).

## Sesiones vivas
- Planificador: session_01KQDtFuBM7Kxew2LPVtwRbb.
- Operador: session_01KQDtFu9x2BwY1fd5PTwrSV.
- T-735: session_01KQDtFvCT7qEL3ikG3JZvr2. Amplía RUTAS_ROBOT a aut01-aut19 (frase del propietario ya dada en su chat). Cuando suba la PR: revisor, CI y fusión, y avisar al Operador para rehacer Ceuta y Melilla (P00 «Desde el principio» y P40).
- T-715: session_01KQDtFsMD8ftJW5zcu8bTuR, inactiva y sin PR.

## Pendientes
- ESTADO: poner al día los temas 2, 6 y 12. Lo que entró ayer: R2 con identidad (#1205), P80/P26 en la imagen (#1287, #1344), escalera (#1291), exentos (#1301), imágenes 284/295.
- Avisos de huella: tras #1291, #1301 y #1344, la próxima P00 va «Desde el principio» y puede cambiar ganadores (motor/herramientas/comparar_ganadores_p30.py).
- legacy/workflows está en el tope: 204 visibles y 225 en total. La próxima subida de versión de un workflow debe podar antes, con su fila en INDICE_RETIRADOS.
- Pendientes del propietario: la regla de 14 días de R2 en ci-productos/territorial/, el CONTACTO del User-Agent de Wikimedia (imagenes_distritos.py) y borrar la rama respaldo/t710-m05-exentos.
- Sin abrir: T-711c (guiones T-683/T-691 y RESUMEN del espejo; cambia el sha256 de los guiones del propietario), T-687b (test de contratos de producción) y T-730 (lista de pendientes del guardián T-728, que caduca el 2027-01-15).
- Lecciones: el anexo de abajo va a CLAUDE.md o .claude/rules con /cierre-sesion.

## Anexo: lecciones de los implementadores (04-12 y 05-12)
- T-727: un test no fija package_sha256 ni cifras del contrato vivo (cada cierre lo cambia): compara con el propio contrato o una copia congelada. Para reproducir, corre el test viejo de origin/main contra el estado actual.
- T-598b: volumen R2 medido 1,45 GB/territorio (~103 GB/campaña de 71); ci-productos/territorial/ no caduca → decisión del propietario (regla de ciclo de vida 14 días recomendada).
- T-729: el filtro de hosts de imagenes_distritos también valida la redirección y entra en la huella (sorted(HOSTS)): cambiar un host invalida las fichas reanudables.
- T-711: los tests de `indexar` parten de una copia del índice con ediciones en null, no del vivo; sha256_normalizado lo calcula indexar sobre ficheros (el RESUMEN no es la huella). Cada merge de main exige regenerar catálogo vivo (--nuevos, >2 min). unittest va por nombre de módulo, no por ruta; no encadenar commit/push tras comandos largos con | tail.
- T-728: guardián estático por función: seguir helpers del módulo y variables locales solo si su valor es literal directo (si no, 156 falsos positivos). Lista de excepciones: clave con literales exactos, tarea, caducidad y control de tope que simule entradas nuevas sobre la lista real. Conflicto en catalogo_vivo_modulos.json: tomar «theirs» y regenerar con --nuevos tras cada edición de test.
- T-731: no insertar clases entre un decorador (@SIN_PIL) y su clase. Tests con servidor HTTP local: parchear ESQUEMAS/HOSTS/_dormir y serve_forever(poll_interval=0.01) (si no, 0,5 s por shutdown).
- T-689b: al fusionar main no borres ni renombres legacy ajeno (lo citan ANTERIOR de otras PR). Si choca un fichero compartido, pon la función nueva en tu módulo importando la canonización. Una verificación fail-closed por ruta necesita tabla de rutas y test de acquire() con fetcher None.
- revisar-pr: un cambio de versión no debe invalidar trabajo ya verificado por huella (T-731→T-734).
- T-687: un sidecar de una salida M04 se liga al plan (sha256 de pares sección→distrito), no al fichero (motor/modulos/04 reescribe el zip). En Deslinde, ③ con dos trozos mixtos necesita también ④ (Puerto Real). Medir 52 + comunidades en local ≈2 h (dos venv en paralelo); Aragón (aut02) escribe M04/M05 en ejecuciones/local/: el script de huellas lee la ruta del contrato.
- T-734: al cambiar una política, busca los tests que fijan la contraria (grep del literal). El hook rol_herramientas bloquea comandos que nombran el fichero del plan aunque solo lean: llamadas separadas o Grep.
- T-710: el objetivo de M05 es lexicográfico (fuera de tolerancia antes que desvío): los exentos bloquean si cuentan en el primer nivel. La imagen de CI excluye motor/inputs/* y legacy/ddd_core: controles con fixtures en tests/fixtures generados en local con su sha256. En la nube el INE falla por TLS: autonómicas 2023 desde el espejo OGC.
- T-733: CI en Python 3.11: sin barras invertidas dentro de expresiones de f-string (comprobar con ast.parse(feature_version=(3,11))). ZIP sintéticos con ZipInfo de fecha fija. Los mínimos M06 de campaña están en archivo_r2.json bajo interno/estados/nacionales/<prov>/ultimo/minimo-m06.zip; se buscan por artefacto y su sha256_estado_original coincide con artifact_digest (52/52).
- T-721: un envoltorio en un `run:` probado con cwd temporal y PATH fijo necesita PYTHONPATH y el Python real (en la imagen de CI está en /usr/local/bin). `>/dev/null 2>&1` dentro de `if !`/`||` convierte un 75 (cuota) en «candidato no válido»: que 75 y 45 paren. Tope de reintentos acumulado por job (RUNNER_TEMP). Tras tocar la cabecera de un workflow, regenerar las vistas de P10 y el catálogo vivo después del último cambio.
- T-716: en p20, cada PR que sube versión obliga a re-fusionar main y re-encadenar su deshacer en _t379_3b (más legacy, catalogo_vivo, tiempos_ci, skips e INDICE_RETIRADOS): fijar el orden de la cola p20 al principio. En campaña el territorio llega a P20 como NOMBRE: id con lookup antes de la vista. Pendiente: _reutilizable-puerta-validacion lee contract_path de main (T-655).
- T-598b: tras fusionar main, PyYAML se queda con la última clave repetida: «deshacer == main» no detecta env duplicados; pasar test_gestor_campanas_2 (yaml.compose) en cada fusión. Si se toca un workflow, grep -l <workflow> tests/test_*.py para todos sus tests (set -u necesita GITHUB_REPOSITORY y python3 real). Al cambiar un consumidor, leer también sus lecturas antiguas (P72 salía siempre 44 desde T-695).
- T-704: el parche de intérprete se saca del log del job («Successfully set up CPython»), no de memoria. Al mover un paso a la imagen, buscar en tests/ el nombre y el texto del paso viejo (un ERROR local no siempre es geopandas). El deshacer del cambio nuevo va en _t598a.deshacer_auto ANTES de _t598b; las fixtures congeladas, sin cabecera de comentarios. Cada subida de versión de workflow cuenta contra los 225 de legacy: mirar el recuento antes de fusionar main.
