---
name: revisar-pr
description: Revisión independiente de una PR de DDD antes de fusionar (sin `no-automerge` fusiona el auto-merge con `pruebas` en verde; con `no-automerge`, el propietario o el Operador con su orden). Úsala cuando pidan revisar una PR o un diff. Quien construye no certifica: revisa con el diff y la especificación, en solo lectura.
---

# Revisar una PR

Delega en el subagente `revisor` (`.claude/agents/revisor.md`, Sonnet, solo lectura): pásale el número de PR o el
diff con su SHA y devuelve su JSON. No lo corrijas ni lo suavices; si discrepas, dilo aparte. Su calibración está en
`pruebas/evals/oro/` (`python motor/herramientas/evaluar_oro.py --preparar DIR --agente revisor`, luego `--salidas … --anotar`).

Veredicto: `PASS`, `PASS_WITH_EXCEPTIONS`, `FAIL` o `BLOCKED`, ligado al SHA del HEAD revisado. Si el HEAD cambia
después, la revisión deja de valer.

Lista de comprobación (solo lo que aplique al diff):
1. CI: el job `pruebas` en verde en la PR (y `main` en verde) — sin eso, `BLOCKED`.
2. Gobernanza: cada fichero versionado cambiado sube VERSIÓN y deja copia en `archivo/legacy/` con ANTERIOR existente;
   `documentacion/MODULOS/*.md` declara la versión activa si cambia un módulo.
3. Registro: entrada nueva en `documentacion/registro/AAAA-MM-DD_<rama>.md` sin número y sin tocar
   `documentacion/REGISTRO_DE_CAMBIOS.md` (lo numera el job de `main`); sin marcas de conflicto.
4. Huellas: si toca `motor/modulos/05*`, `motor/modulos/04*` o ficheros con hash N08, ¿lo dice la PR y monta las copias
   archivadas? ¿Qué modo de 00 exige?
5. Reglas del propietario: sin cambios de suelo, techo, K ni atomicidad sin decisión registrada; sin renombrar
   `motor/modulos/*`; topónimos en español.
6. Unidades y CRS: metros en CRS proyectado (25830/3035 según contrato), grados solo en copias web WGS84.
7. Tests: hay uno que falla sin el arreglo y pasa con él (rojo/verde), no solo verdes nuevos.
8. Workflows: nombres y lista de `workflow_dispatch` fijados por los tests de diseño A; `run:` pasa `bash -n`.
9. Efectos externos: la PR no lanza, publica ni fusiona como efecto colateral.
10. Fallos silenciosos: `except` amplio, respaldo o valor por defecto que oculta un dato ausente, salida 0 tras un fallo.
11. Un test que lea un fichero vivo (contratos, catálogos, composición, índices) solo comprueba invariantes; cifras, sha256 o años de un cierre van a un fixture o con marca de foto (T-728).

Salida: el JSON del revisor (veredicto + SHA + hallazgos ordenados por gravedad, fichero:línea y fallo concreto) y
una línea de resumen. Sin comentarios en GitHub salvo que se pidan. Casos de calibración: candidato modificado tras la revisión; reparaciones agotadas
con criterio fallido.
