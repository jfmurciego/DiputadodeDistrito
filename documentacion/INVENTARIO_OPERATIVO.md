# Inventario operativo

**Versión:** 1.4.0 — 2026-09-20
**Anterior:** versión 1.3.0 en historial Git

## Interfaces y workflows vigentes

> Nota T-383 (17-11): los workflows de este documento se migraron a P10-P90 (D-129); equivalencias en `documentacion/ARQUITECTURA/EQUIVALENCIAS_D129.md`. Lo que sigue es histórico (2026-09).

> Nota T-149 (10-11): `_reutilizable-operacion-territorial`, `producir-territorio-por-contrato`, `_reutilizable-auditoria-topologica`, `orquestacion-control` y `orquestacion-durable` se retiraron (sin llamador en `main`); copias en `archivo/legacy/workflows/`. Inventario vigente: `archivo/docs/ESTUDIOS/T149_LISTA_ACTIONS/INVENTARIO.md`.

- `.github/workflows/ejecucion-generacion-distritos.yml`: única interfaz humana
  para contratos, producción, visor, ensembles y orquestación. El formulario
  expone nombres institucionales en español, usa únicamente entradas `choice`
  y `boolean`, y resuelve internamente los IDs técnicos necesarios.
- `.github/workflows/generar-alternativas-territoriales.yml`: cadena
  reutilizable GerryChain, sintética → Aragón 10 → Aragón 50.
- `.github/workflows/desplegar-visor-publico.yml`: interfaz humana **Publicar Sitio Web**; sólo `workflow_dispatch`, sin ejecución territorial.
- `.github/workflows/_reutilizable-publicar-sitio.yml`: despliegue técnico común de GitHub Pages; sólo `workflow_call`. La producción territorial actualiza el visor mediante este componente y conserva el snapshot promovido de `datos/publicado/dashboard/`.
- `.github/workflows/pruebas-ddd.yml`: integración continua automática.

`_reutilizable-bootstrap-territorio.yml` ya no forma parte del árbol operativo:
su predecesor se conserva en
`archivo/legacy/workflows/consolidacion-interfaz/_reutilizable-bootstrap-territorio_v1.0.0.yml`.

Las interfaces humanas vigentes incluyen las operaciones de preparación, generación,
incorporación electoral y publicación web. Las puertas CI conservan sus disparadores
automáticos. El critical path manual está documentado en
`documentacion/ORQUESTACION/CRITICAL_PATH_EJECUTABLES.md`.

## Compatibilidad de la interfaz

GitHub Actions no permite definir en un `choice` una etiqueta visible distinta
del valor enviado. Por ello la interfaz principal muestra etiquetas humanas y
las traduce dentro del propio workflow a los contratos técnicos ya existentes,
incluido `Islas Baleares` → `illes_balears`. Los run IDs necesarios para
reutilización no son campos humanos: la interfaz resuelve automáticamente el
último checkpoint compatible y, cuando se solicita republicación, el último
Aragón-10 válido.

No se cambian rutas territoriales, configuraciones, geometrías, umbrales ni
motores por esta actualización documental.

## Componentes GerryChain

- `motor/ddd_core/m05_gerrychain_engine.py`: adaptador y motor alternativo.
- `motor/ddd_ensemble/`: planificación, métricas, Pareto, reanudación y galería.
- `motor/configuracion/ensemble/aragon.json`: contrato del primer piloto.
- `operacion/requirements-ensemble.lock`: entorno aislado.
- `motor/inputs/COMARCAS.csv`: relación municipal-comarcal fijada por SHA-256.

## Archivado en esta limpieza

Se conservaron sin pérdida en `archivo/legacy/`:

- `archivo/legacy/workflows/cleanup_2026-09-14/`: promoción M01–M03 sustituida,
  exportador Flourish de una sola finalidad y antiguo publicador de sitio.
- `archivo/legacy/workflows/interfaz/`: interfaces humanas sustituidas.
- `archivo/legacy/workflows/consolidacion-interfaz/`: reutilizables y regresiones
  retirados del árbol operativo durante la consolidación.
- `archivo/legacy/workflows/g10/`: workflows G10 sustituidos por la cadena actual.
- `archivo/legacy/publication/sitio_geometria/`: copias de publicación que duplicaban
  la fuente canónica de `datos/resultados/finales/`.

El archivado no cambia resultados certificados ni ejecuta territorios.
