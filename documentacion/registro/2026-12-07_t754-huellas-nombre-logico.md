## 2026-12-07 — T-754 — Huellas por nombre lógico (D-295, paso 1: sin mover nada)

**Causa.** D-293 fase 1 dejó 20 carpetas en la raíz porque las huellas del motor (M04, M05, motor2, reanudación) y el
verificador N08 usaban como clave la RUTA relativa de cada fichero: mover `modulos/`, `ddd_core/`… cambiaba todas las
huellas e invalidaba los checkpoints de R2.

**Cambio.**
- `herramientas/rutas_logicas.py` 1.0.0 (nuevo): `MAPA` prefijo lógico → prefijo físico (hoy, identidad para modulos,
  ddd_core, ddd_motor2, ddd_ensemble, paquetes, configuracion, territorios, orchestracion, inputs, herramientas, tests,
  legacy y visor/v2), `fisica`/`ruta`/`logico`/`glob_logico`, prefijo más largo y comprobación de invertibilidad al
  importar. No entra en ninguna huella.
- `huella_checkpoint_m05.py` 1.2.0, `huella_checkpoint_motor.py` 1.6.0, `reanudacion.py` 1.1.0: claves = nombres lógicos;
  cada fichero se lee en su ruta física. La capa motor2 se calcula en `huella_checkpoint_motor.huella_motor2` (misma
  fórmula y constantes que `ddd_motor2.produccion.huella_motor`; produccion.py no se toca porque su contenido entra en
  la huella motor2). `verificar_evidencia_n08_readonly.py` 1.2.0: árbol temporal con nombres lógicos, orígenes físicos.
- `herramientas/mudanza_base.json`: nuevo sha256 de las tres herramientas de huella (cambia su código, no las huellas);
  `reanudacion.py` sale de la lista de reescrituras mecánicas de T-750 (ahora sube VERSIÓN con copia en legacy).
- Formato de `compatibility/{m05,motor}.json`, claves de R2 (`ci-productos/reanudacion/…`), P30.json y mensajes de
  error: sin cambios (las claves siguen siendo las rutas de hoy).

**Pruebas.**
- `tests/test_t754_huellas_nombre_logico.py` (nuevo, ~60 s): los 71 territorios (nac01-52, aut01-19), todos sus
  contratos: m05.json, motor.json (m05 y motor2) y plan de reanudación idénticos byte a byte a la referencia congelada
  por ruta; con una copia del repositorio en otra disposición y el mapa ajustado, mismas huellas y `comparar` = MATCH.
- Local, worktree de `origin/main` frente a la rama: 615 salidas (123 contratos × m05, motor m05, motor motor2,
  reanudación motor2 y m05) con el mismo sha256.
- Modo de la 00: ninguno (no cambia ninguna huella; los checkpoints vigentes siguen valiendo).

**Para el paso 2.** 22 de los 154 ficheros hasheados llevan rutas literales en su código (p. ej. `ddd_motor2/vigente.py`
→ `orchestracion/`, `modulos/05` → `ddd_core/`): moverlos sin editarlos exige conservar su posición relativa; editarlos
cambia la huella. `mudanza.comprobar_huellas` también comprueba por ruta.
