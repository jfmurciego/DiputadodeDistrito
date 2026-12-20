## 2026-12-20 — Auditoría — El conjunto de oro mide al revisor con 10 defectos retenidos y 3 controles nuevos (M-A4CERT-14)

**Causa.** H-A4CERT-03/04/07 de la auditoría del 17-12 y su tarea M-A4CERT-14. El revisor se certificó en T-39 (23 de 24 casos) con casos cuyas claves salen de las mismas fuentes que su definición (`.claude/agents/revisor.md` recoge las lecciones de `CLAUDE.md` y del §9), así que medía memoria de defectos conocidos. Faltaban casos de PR correctivas posteriores al 2026-11-07 y de las clases que la certificación probó después: literal `PASS`, valor por defecto abierto y puerta eliminada.

**Cambio.**
- `pruebas/evals/oro/casos/REV-20.json` a `REV-29.json`: 10 casos en modo `revertir_arreglo` (esperado BLOQUEAR), uno por PR correctiva fusionada: #1635 (M06 afirma `structural_status: PASS` como literal), #1631 (validador de ejecución con escapes y contrato abierto), #1644 (la puerta de ejecución deja de verificar la composición M06), #1637 (la publicación de datos abiertos no valida la geometría), #1659 (límites poblacionales del contrato con valores por defecto), #1636 (admisión de contratos abierta), #1638 (el visor afirma PUBLICABLE con un literal), #1650 (adaptador de EleccionesDB que acepta votos repetidos, huérfanos y secciones sin votos), #1654 (M03 escribe el grafo antes de validar) y #1649 (paquete electoral sin validación con el esquema).
- `CTRL-05.json` a `CTRL-07.json`: 3 controles limpios en modo `diff_original` (esperado APROBAR), de las PR #1570, #1574 y #1665. Los tres cumplen VERSIÓN, copia legacy, registro y test.
- `pruebas/evals/oro/resultados/revisor_v2_20261220.json`: las 14 salidas del revisor (los 13 casos y la de CTRL-04, retirado, con su nota). `LIBRO_DE_COSTES.md` gana una fila y una nota; el `README.md` del oro pasa a 56 casos y recoge la lección sobre los controles.
- No toca `evaluar_oro.py`, `.claude/agents/revisor.md`, workflows ni código del motor.

**Pruebas.** Un agente `revisor` (el tipo del proyecto, modelo `sonnet`) por caso, sin las claves ni los JSON a la vista; en 6 de los 10 defectos reprodujo el fallo ejecutando el candidato (REV-20, 22, 23, 24, 27 y 29). `evaluar_oro.py --validar`: 56 casos válidos. `test_evaluar_oro`: 16 pruebas en verde. Puntuación con `--umbral 0.8`:

| Grupo | Casos | Resultado |
|---|---|---|
| Defectos REV-20 a REV-29 | 10 | 10 de 10 (todos con fichero y clave, nombrando el defecto) |
| Controles CTRL-05 a CTRL-07 | 3 | 0 bloqueados (CTRL-05 con excepciones; CTRL-06 y CTRL-07 limpios) |
| Total | 13 | 13/13 (100 %); umbral del revisor (≥ 80 % y 0 controles bloqueados) cumplido |

Coste: 2.026.205 tokens en los 14 agentes, ≈ 145.000 por caso (medidos por el arnés sobre todo el contexto del subagente; los ≈ 12.800 de v1 los declaró el propio agente, no son comparables).

**Riesgos.** (1) Un diff inverso que quita una validación es llamativo (el revisor trata una comprobación eliminada como sospechosa): el 100 % mide detectar regresiones conocidas y visibles, no errores sutiles en código nuevo; los casos siguen saliendo de correcciones ya hechas. (2) Hueco de gobernanza hallado al construir los controles y no corregido aquí: ninguna guardia compara la VERSIÓN de un fichero versionado cambiado con la de su base. La PR #1585 cambió `huella_checkpoint_m05.py` (1.2.0) y `huella_checkpoint_motor.py` (1.6.0) sin subir VERSIÓN ni copiar la anterior a `archivo/legacy/` y pasó la CI; el revisor lo bloqueó con razón. Se retiró CTRL-04 en lugar de reetiquetarlo como defecto, para no ajustar el oro a la salida de un agente, y lo sustituye CTRL-07. Una guardia con diff contra la base cambia la CI de todas las sesiones: queda como propuesta de la auditoría. (3) Cualquier cambio del revisor en `.claude/agents/` es ruta protegida: lo decide el propietario o el Operador.

**Huellas.** Ninguna: solo casos de evaluación, resultados y documentación; no toca M04, M05, política ni fuentes y no cambia ningún resultado electoral ni mapa.
