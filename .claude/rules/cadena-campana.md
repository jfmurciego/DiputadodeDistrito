---
paths:
  - ".github/workflows/p00-*.yml"
  - ".github/workflows/p10-*.yml"
  - ".github/workflows/p20-*.yml"
  - ".github/workflows/p30-*.yml"
  - "motor/herramientas/campana_registro.py"
  - "motor/herramientas/checkout_inmovil.py"
  - "motor/herramientas/*pre_m04*.py"
  - "pruebas/tests/test_t684_*.py"
  - "pruebas/tests/test_t690_*.py"
  - "pruebas/tests/test_t570_*.py"
---

# Cadena de campaña (P00 → P10 → P20 → P30)

- Reglas 02-12 (Planificador, de nac43 el 01-12 y nac08 el 02-12): (1) Ningún recorrido de la cadena se estrena en real:
  antes pasa un ensayo completo en CI con los comandos reales de los YAML (plantilla `pruebas/tests/test_t690_ensayo_campana.py`:
  extrae el `run:`, `bash -eo pipefail`, git real, `gh` de prueba, ~6 s). (2) Un fallo se arregla como regla: se buscan y
  corrigen todos los usos del mismo patrón, con tabla en la PR (T-634 arregló P26 y dejó P24). (3) La identidad (versión
  del código, estado de campaña) se responde en una función compartida (`checkout_inmovil.commit_de_codigo`), nunca
  leyendo HEAD: en campaña HEAD es el commit local del ensayo (`campana_registro.py ensayo`), no SOURCE_REF (run
  46930295861, exit 57 `PRE_M04_HANDOFF_IDENTITY`). La guarda «HEAD == GITHUB_SHA» solo vale en campaña (fuera, P11
  PENDING hace checkout de promotion_sha).
- Un job sin función de estado (`always()`/`!cancelled()`) se salta si CUALQUIER antecesor, también indirecto, se saltó:
  una ruta de un reutilizable con jobs saltados a propósito mata lo de detrás (T-684). «Solo comprobar» en verde no prueba
  el cableado. P10, P20 y P30 llamados desde la P00 comparten `github.run_id`.
- Ninguna PR que cambie la huella de implementación (motor, Deslinde, P10) se fusiona con una cadena en marcha (D-276).
- El entorno «Registro» solo admite main: una P00 desde una rama cae en P11 «Registrar fuentes»; no hay humo real desde
  rama. Cada P10 registra en dos commits y `test_t570` falla entre ellos: antes de actualizar una rama, t570 en local.
- Ningún test afirma el estado vivo de un territorio en `motor/configuracion/catalogo_preparacion.yaml`: cada cierre de campaña lo
  cambia y pone main en rojo, bloqueando la P00 (t570 con nac08, T-693; nac43, T-637). Catálogo sintético.
- GitHub llegó a entregar los `pull_request` con ~25 min de retraso: «0 check-runs» no es fallo de la PR. El clasificador
  deniega reenviar una autorización del propietario por `send_message` y dejar un bucle que fusiona solo.
