## 2026-11-29 — T-528 — Diseño: segunda copia, bloqueo de borrado y simulacro de restauración

**Causa:** E-2 de T-509: 9,29 GB de fuentes preparadas (unos 11 GB irrepetibles) en una sola copia de R2, sin bloqueo del bucket y sin restauración probada.
**Cambio:** `docs/ESTUDIOS/T528_SEGUNDA_COPIA_BLOQUEO_Y_SIMULACRO_2026-11-29.md`: tres opciones de copia con coste mensual y fuente (precios de Backblaze, Hetzner y R2 consultados con el buscador el 29-11, no leídos en las páginas desde la nube), reglas de bloqueo por prefijo, pasos numerados del propietario, guion del simulacro y criterio de aceptación. Solo documentación; no se crea, lanza, publica ni borra nada.
**Pruebas:** ninguna de código (solo diseño); `comprobar_guardian_main.py todo` y las pruebas de gobernanza en verde.
**Riesgos:** requiere aprobación del propietario antes de implementar (D-216); el cruce de claves de `fuentes/` con la lista de borrado de D-178/D-190 es condición previa del bloqueo. PR con `no-automerge`.
