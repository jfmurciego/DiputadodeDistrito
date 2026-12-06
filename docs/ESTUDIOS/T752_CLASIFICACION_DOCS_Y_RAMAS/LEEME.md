# T-752 — clasificación de `docs/` y lista de ramas «REVISAR»

Encargo D-293 (propietario, 06-12). Dos productos, sin mover ni borrar nada.

## A. Mapa de `docs/` para la mudanza de T-750

`mapa_docs.tsv` (363 filas = 3166 ficheros versionados en `docs/` sobre la base `e94e4ad`, sin contar esta carpeta ni el registro de T-752; una fila por fichero suelto o por carpeta de primer o segundo nivel).

| Columna | Significado |
|---|---|
| `ruta` | fichero o carpeta (`/` final) bajo `docs/` |
| `ficheros` | ficheros versionados que cubre |
| `clase` | `vigente` (la leen roles, CI, tests o es política/guía en uso) o `historico` (traspasos, auditorías, estudios y diseños de tareas cerradas) |
| `confianza` | `alta` / `media` (la clase es opinión mía; `media` pide un vistazo del propietario) |
| `estado` | `mover_con_T750` (vigente: va a `documentacion/`), `mover` (histórico sin referencias vivas: va a `archivo/`), `anclado` (histórico pero lo cita código, test, config, `.claude` o un workflow: **no moverlo sin reescribir esas citas**) |
| `destino_propuesto` | `documentacion/<ruta>` o `archivo/docs/<ruta>` |
| `anclas_por` / `ejemplos_de_referencia` | de dónde viene la cita (`workflow`, `claude`, `test`, `codigo`, `config`, `fixture`, `doc_raiz`) y hasta dos ficheros de ejemplo |

Cifras: vigente 69 filas / 978 ficheros; histórico movible 220 / 862; histórico anclado 74 / 1326 (casi todo `docs/ESTUDIOS/` y `docs/AUDITORIAS/F04_F10_*`, `CIERRE_FUENTES_*`).
Las citas de `legacy/` (copias congeladas) no cuentan como ancla.

Lo que T-750 debe saber antes de mover (no está en la tabla por filas):

1. **Workflows.** `p90-automatico.yml` filtra por `docs/`: `RUTAS_DOC`, `RUTAS_WEB`, `RUTAS_ROBOT` (`docs/registro/*.md`, `docs/REGISTRO_DE_CAMBIOS.md`) y `espejo_so` (`docs/ESTUDIOS/(.+/)?espejo_*`); el job `numeracion` escribe `docs/REGISTRO_DE_CAMBIOS.md`. Con `documentacion/` y `archivo/` una PR de solo documentación dejaría de contar como «nivel 1». `p40-publicacion.yml` lee `docs/ESTUDIOS/N08_PILOTO_PROVINCIAL_20261026/{LEON,CACERES}/*.json`; `p70-archivo.yml` y `.github/CODEOWNERS` usan `docs/ESTUDIOS/T145_PODA_R2/`; `p80` cita `T697_P80_IMAGEN`; `p50` cita `docs/zenodo/`. (`docs/index.html`, `citar.html` y `plan.html` que citan los workflows no existen en git: son salidas del sitio.)
2. **`.claude/rules/` con `paths:`** (se cargan al tocar esos ficheros): `huellas.md` → `docs/ESTUDIOS/N08_*`; `fuentes-oficiales.md` → `docs/ESTUDIOS/T683_*/**` y `T691_*/**`; `gobernanza.md` → `docs/**` y `docs/MODULOS/*.md`; `registro.md` → `docs/registro/**`, `docs/PLAN.md`. Mover sin reescribir el `paths:` las apaga en silencio.
3. **Skills y agentes** citan `docs/PLAN.md`, `docs/ESTADO.md`, `docs/ARQUITECTURA/{ESTADOS_Y_HANDOFF,FICHAS_AGENTES,referencias/META_AGENTE_…}.md`, `docs/autorizaciones/`, `docs/ESTUDIOS/T157_AUTORIZACION_CAMPANA/FICHA_CAMPANA.md` y plantillas `docs/TRASPASO_*_AAAA-MM-DD.md` (esa plantilla manda crear traspasos nuevos en `docs/`: si los traspasos pasan a `archivo/`, cambiar la skill). `.claude/hooks/rol_herramientas.py` cita `docs/PLAN.md`.
4. **Tests que leen `docs/`**: 46 filas ancladas por tests (columna `anclas_por=test`); el job `documentacion` de P90 ejecuta justo los que citan `docs/`.
5. `CLAUDE.md` y `README.md` citan `docs/PLAN.md`, `docs/ESTADO.md`, `docs/ARQUITECTURA/FRAMEWORK_AGENTES_Y_ESTRUCTURA.md`, `docs/REGISTRO_DE_CAMBIOS.md`, `docs/autorizaciones/`.
6. Los enlaces relativos entre ficheros de `docs/` (los históricos se citan entre sí y a los vigentes) no se han comprobado: pasar un comprobador de enlaces tras mover.
7. Propuesta: mover primero las 216 filas `mover` (sin ancla); dejar las `anclado` donde están hasta que T-750 reescriba las citas, o moverlas con la reescritura en la misma PR.

## B. Ramas «REVISAR» (`ramas_revisar.tsv`, `borrar_ramas_revisar.sh`)

Criterio aplicado a las 365 ramas de origen el 06-12: sin PR abierta y (prefijo `diagnostico/`, `investigacion/`, `backup/`, `archive/`; o sin PR; o con PR fusionada y commits posteriores a su cabeza). Salen **83**; el encargo habla de 93. Añado como bloque aparte 11 ramas con PR cerrada sin fusionar (entrarían en 94): decide el propietario si cuentan.

«Tiene trabajo que no está en `main`» = ficheros que la rama cambió desde su base (la cabeza de su PR fusionada, o la base común) y cuyo contenido en la punta difiere del de `main`. Si solo difieren ficheros que `main` también modificó después (copias previas a un squash), la rama se etiqueta igualmente y el motivo lo dice: es la opción prudente, una etiqueta no cuesta nada. Dos ramas sin ninguna diferencia (`BORRAR`) no se etiquetan.

Bloques: 1 prefijos (39), 2 sin PR (19), 3 fusionadas con commits posteriores (17), 4 PR cerradas sin fusionar (10), 5 retenidas (9, sin acciones).

- **Retenidas (no se ejecutan):** `lanzadores-mac` (la regla `diagnostico-local.md` y `tests/test_skills_coherencia.py` la nombran; el guion `subir_diagnostico_t02.sh` vive solo en ella) y las 8 con último commit del 3 al 6 de diciembre (pueden ser de sesiones vivas: `claude/t747b-vias-oficiales`, `claude/t747c-vias-oficiales`, `planificador/modelo-autonomia-semanal`, `planificador/espejo-mac-perl`, `coordinador/resumen-espejo-20261203`, `respaldo/t710-m05-exentos`, `t715-juntar-trabajos`, `t666c-deslinde-m01-m02-p31`).
- `diagnostico/auto` (rama, no carpeta) está en el bloque 1: los workflows publican en `diagnostico/auto/<territorio>/<run>`, que git no puede crear mientras exista una rama llamada `diagnostico/auto` (conflicto fichero/carpeta). Borrarla es inocuo y quita ese riesgo.
- Las ramas `archive/*` se etiquetarán `archive/archive/…` (regla literal del encargo). Sin colisiones entre nombres de etiqueta.
- Las ramas `investigacion/*` y `planificador/plan-*` aparecen citadas en `docs/PLAN.md` por nombre; con la etiqueta el contenido sigue recuperable.

Uso: el guion es para el **Mac del propietario** (bash y `git`, con credenciales de escritura en origen; no usa `gh api`), desde una copia del repositorio. El ensayo hace `git fetch origin --prune`, que toca las referencias locales de esa copia (no origen):

```
bash docs/ESTUDIOS/T752_CLASIFICACION_DOCS_Y_RAMAS/borrar_ramas_revisar.sh                       # ensayo: solo imprime
EJECUTAR=1 BLOQUES="1 2 3" bash docs/ESTUDIOS/T752_CLASIFICACION_DOCS_Y_RAMAS/borrar_ramas_revisar.sh
```

El guion fija la SHA que vio el inventario y salta cualquier rama que haya cambiado desde entonces; solo borra la rama tras comprobar que la etiqueta de origen apunta a esa misma SHA, y el borrado usa `--force-with-lease=<rama>:<sha>` para que falle si la rama se movió entre la comprobación y el borrado (es el único modo de «forzar» que usa, y solo borra). Recuperar: `git fetch origin tag archive/<rama> && git switch -c <rama> archive/<rama>`.
