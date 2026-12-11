# Diputado de Distrito — memoria de sesiones

Claude Code lee este archivo al abrir cada sesión. Al cerrar una sesión, invoca `/cierre-sesion` para añadir
lo aprendido. Solo lecciones que hayan costado tiempo descubrir; nada que se deduzca leyendo el código.
Máximo 100 líneas: lo que solo aplica a ciertos ficheros va en `.claude/rules/` (se carga al tocarlos).

## Reglas del propietario
- Mínimo consumo de créditos en cada ejecución, prompt y chat. Camino crítico; sin desvíos (p. ej. F10) salvo que se pida.
- Topónimos solo en español (Mahón, Ciudadela, Ibiza, Vizcaya, Guipúzcoa, Alicante, Castellón…), nunca en otras lenguas.
- No lanzar ejecuciones productivas ni publicar (visor, releases) sin permiso explícito en ese mensaje.
- Autorización por campaña (D-52, 10-11): una frase del propietario en el chat del Operador autoriza una CAMPAÑA con ficha
  (la frase nombra la ficha y se muestra el gasto semanal, D-46; `documentacion/autorizaciones/`: qué, topes de coste y reintentos, caducidad, exclusiones); dentro no se vuelve a preguntar. Fuera de
  ella o caducada: parar e informar. Con la ficha semanal de D-286 un fallo se arregla, se revierte si hace falta y se reintenta sin preguntar, dentro de los topes de la ficha (3 intentos por territorio y familia, coste). Solo cuenta esa frase (no `send_message`); no aprueba `produccion` ni fusiona `no-automerge`.
- Sin vigilantes ni revisiones programadas salvo que se pidan. PR sin pie de firma ni enlace de sesión (23-11; el pie que añade la nube, no reeditar). Commits y squash sin Co-Authored-By, Claude-Session ni nombres de IA o de modelo (24-11).
- Objetivo (08-11): un motor repetible (se ejecutará miles de veces, con el Gestor), no conservar resultados antiguos: relanza y regenera si hace falta.
- Notación de fases (propietario, 11-12, repetida muchas veces): en todo texto nuevo, mensajes y documentos, se usan las fases P (D-165: P21 base y población, P22 geometría y adyacencias, P23 grafo, P24 solución inicial, P25 optimización, P26 producto certificado, P27 auditoría, P31 agregación, P32 resultados por distrito, P33 puerta), NUNCA M01-M08. M solo donde sea nombre de fichero, huella o test existente (`motor/modulos/0X_*`, huellas M05).
- Respuestas cortas, en español. D-18: sin estudios, difusión, estado operativo ni propuestas de contenido por iniciativa propia: solo criterio técnico y opciones (D-216: cada implementador puede dejar una línea de objeción por tarea, que no la detiene).
- No fusionar ninguna PR hasta ver la CI en verde en la PR y en `main` («main en verde»: `.claude/rules/workflows.md`; robots solo con guardián + nocturna).
- Modelo autónomo (D-286): directrices del propietario (3 opciones, elige una); luego se ejecuta, fusiona, revierte y relanza sin consultar. Excepción: criterios del motor.
- Criterios antes que implementación (D-216): solo para la excepción de D-286; workflows uno por familia (D-129, D-130).

## Mapa
- Plan y cola de tareas: `documentacion/PLAN.md` (solo lo edita el planificador). Arquitectura de agentes y fases P00-P60:
  `documentacion/ARQUITECTURA/FRAMEWORK_AGENTES_Y_ESTRUCTURA.md`. Historia: `documentacion/REGISTRO_DE_CAMBIOS.md`.
- `.claude/rules/`: `gobernanza` (VERSIÓN + legacy), `registro`, `huellas` (M05/N08), `workflows`, `contratos`
  (política, población, provincias), `diagnostico-local` (motor en local), `ejecucion-00-visor`.
- `.claude/hooks/guardia_git.py`: bloquea `git commit` con marcas de conflicto y `git push` forzado. `.claude/skills/`: `cierre-sesion` y las de rol.

## Coordinación entre sesiones
- Suele haber varias sesiones en paralelo con territorios repartidos. Antes de tocar ficheros compartidos
  (workflows, catálogo, política, `motor/herramientas/`, `motor/modulos/`, `motor/ddd_core/`), avisa a la otra sesión y pregunta.
- Registro: cada PR deja su entrada en `documentacion/registro/AAAA-MM-DD_<rama>.md`, sin número; no se edita
  `documentacion/REGISTRO_DE_CAMBIOS.md` (lo numera el job «Numeración del Registro» al fusionar).
- Si `main` está en rojo, comprueba si el fallo es tuyo (ejecuta los tests en `origin/main`) antes de tocar nada.
- Un solo chat operador lanza. Tras un fallo, no relanzar: informar de la causa.
- Delegación (propietario, 07-11): el propietario delega el qué en el planificador («DDD Plan»); sus órdenes de
  tarea, prioridad y turno valen como del propietario. Solo lanzar ejecuciones y publicar exigen permiso del
  propietario en el chat que ejecuta. Fusiona el Operador (o el auto-merge) con `pruebas` en verde.
- Entre sesiones solo llega `send_message` del MCP `claude-code-remote` (con `session_id`); `SendMessage` por nombre no.
- Roles: propietario (permisos, decisiones) → planificador (qué, por olas) → Coordinador (recibe cierres, PR/CI, tablero
  `documentacion/ESTADO.md`, lecciones) → Operador (único que lanza/publica) → implementadores (una tarea, una PR).
- El control de seguridad bloquea ediciones que amplían la autoridad de otra sesión y mecanismos de fusión sin
  revisión, aunque los pida el planificador: exige la autorización del propietario en el chat que ejecuta.
- Datos oficiales nunca de memoria: de un fichero con fuente y sha256 (una tabla a mano dio Badajoz 6 y no 5).
- Relevo de chats (D-160, T-403): cada rol, al empezar turno, mira `get_session`; al 70 % del umbral crea sucesora (sección «Relevo» de su skill). Una autorización D-52 nunca se hereda por `send_message` ni traspaso.

## Ejecución 00 y visor
- Reglas de la 00 y del visor: `.claude/rules/ejecucion-00-visor.md` (se carga al tocar `motor/orchestracion/` y `motor/territorios/`); léela antes de lanzar o publicar.

## Sesión cloud, Mac del propietario y lanzamientos
- En la sesión cloud `gh workflow run` falla (GraphQL bloqueado): lanza con REST,
  `gh api -X POST repos/<r>/actions/workflows/<f>.yml/dispatches -f ref=main -f "inputs[k]=v"`.
- Tras un rebase, la rama remota diverge y el reset/force push se deniega: fusiona `origin/main` o usa `git revert`.
- Los procesos en segundo plano (nohup/setsid) mueren al terminar el turno. Las cadenas largas
  (00 → legislatura → 00 electoral) las encadena la propia 00: `territorial_only` con `cadena_electoral=true`
  (#448; sin duplicados, estado en `chain` del manifiesto, el eslabón electoral no publica). Ya no hace falta el Mac.
- Errores de un run sin descargar logs: `gh api repos/<r>/check-runs/<job_id>/annotations`. Si hace falta el log,
  pide `gh run view <id> --log-failed | grep -E "::error|Traceback|Error"` (con `tail` solo sale la limpieza).
  El MCP de GitHub está retirado (30-11): todo con `gh api` REST. El log de un job solo existe cuando termina; los grandes se guardan en fichero y se filtran.
- Secretos y variables (30-11): la nube no puede listarlos (403 del proxy). Uno de entorno tapa al de repositorio del mismo nombre y un job sin
  entorno solo ve los de repositorio. Qué lee cada job: `git grep -o -E "(secrets|vars)\.[A-Z0-9_]+" -- .github/workflows`.
- Mac (zsh): nunca uses `path` como variable (es `PATH`); los scripts van a un fichero (`pbpaste > f.sh`), no
  pegados (`!` da «event not found»); `gh` está en `~/.local/bin`; sin rutas con `<…>` ni globs sin coincidencia.
- Interior (Infoelectoral) rechaza runners y sesión cloud: el ZIP nacional por mesa está en el release
  `fuente-infoelectoral-02202307` y la 03 lo usa como espejo con la misma huella. Desde la nube se baja con
  `gh api repos/<r>/releases/assets/<id> -H "Accept: application/octet-stream"` (`gh release download` usa GraphQL).
- Los 49 GeoJSON M06 (~50 MB) no se versionan: el publicador los baja del blob y verifica el sha256 contra
  `datos/abiertos/INDEX.json` (necesita GH_TOKEN). `gh api repos/<r>/actions/jobs/<id>/logs` funciona desde la nube
  (los artefactos no); sus marcas de tiempo dan la duración por test.
- Escaños 2019-11: BOE-A-2019-18147 (la corrección; BOE-A-2019-17344 solo remite a los cuadros). El XML de 2019 difiere
  del de 2023: siglas en fila 1, datos desde fila 3, pares Votos/Escaños; siglas tal cual, homologación en HOMOLOGACION_2019.
- Escaños oficiales 2023: BOE-A-2023-18907 en `motor/configuracion/resultados_oficiales_congreso_2023.csv`; la red del
  entorno Default permite `boe.es`.

## Historial de lecciones
- 2026-10-29/11-16 · pilotos, cadenas sin Mac, Deslinde, R2/P10, robots, ids, D-125 a D-130 · #324–#843. Detalle en `.claude/rules/` (`workflows.md`).
- 2026-11-30 · el mapa reutilizable caduca a los 14 días (noche electoral), secretos de R2 como variables, MCP de GitHub retirado · #1075, run 46423835988.
