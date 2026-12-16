# Seguridad (D-217/D-307): lista de verificación de GitHub y diseño de T-550, T-552 y T-554

**Versión:** 1.0.0  
**Fecha:** 2026-12-15  
**Estado:** candidato  
**Anterior:** ninguna (fichero nuevo)  
**Motivo:** T-551: convertir `GUIA_AJUSTES_GITHUB.md` en una lista corta con el estado real observado, y dejar el diseño de lo que falta de T-550, T-552 y T-554. Solo documentación: no se aplica nada.

**Fuentes.** El informe T-509 (`INVESTIGACION_2026-11-28`) no está en `main` ni en ninguna rama remota visible (la parte de seguridad se entregó en privado). Se trabaja con lo que hay: D-217, D-287, D-290, D-307, los registros de T-550/T-552/T-554 del 05-12, el código de `main` y la API REST de solo lectura (15-12). **Límite de la observación:** el proxy de la nube devuelve 403 en `environments`, `actions/permissions` y `collaborators`; esos pasos no se han podido comprobar y figuran como «sin verificar».

## 1. Lista de verificación para Jesús (10 pasos)

Detalle de cada clic: `documentacion/GUIA_AJUSTES_GITHUB.md` (sigue vigente; esta lista la resume). Orden recomendado de arriba abajo.

| N.º | Paso | Estado actual (15-12) | Enlace |
|---|---|---|---|
| 1 | Entorno `irreversible`: «Required reviewers» = jfmurciego, solo rama `main`, sin secretos | Sin verificar (403). El 06-12 lo diste por creado; P50 y P70 ya lo exigen en el código | [Environments](https://github.com/jfmurciego/DiputadodeDistrito/settings/environments) |
| 2 | Entornos `registro`, `publicacion`, `produccion`, `github-pages`: solo rama `main`; `produccion` sin revisor (D-127) | Sin verificar (403) | [Environments](https://github.com/jfmurciego/DiputadodeDistrito/settings/environments) |
| 3 | Actions: permisos de flujo de solo lectura y sin «crear y aprobar PR» | Sin verificar (403) | [Actions → General](https://github.com/jfmurciego/DiputadodeDistrito/settings/actions) |
| 4 | Actions: aprobación obligatoria para PR de colaboradores externos | Sin verificar (403) | [Actions → General](https://github.com/jfmurciego/DiputadodeDistrito/settings/actions) |
| 5 | Fusiones: dejar solo «squash» | **Pendiente.** Hoy squash, merge commit y rebase están en `true`. «Auto-merge» en `true` y `delete_branch_on_merge` en `true`: correcto | [General → Pull Requests](https://github.com/jfmurciego/DiputadodeDistrito/settings#pull-requests-heading) |
| 6 | Regla `proteger-main`: añadir «Require a pull request before merging» | **Pendiente.** Activa, con borrado prohibido, sin force push y el check `veredicto`; falta la exigencia de PR | [Rulesets](https://github.com/jfmurciego/DiputadodeDistrito/settings/rules/26311854) |
| 7 | Regla `proteger-main`: «Code Owners» y bypass de administrador a «solo PR» | **Pendiente y con decisión (apartado 2, D-A).** Hoy el bypass es «Always» para el rol de administrador y la app de registro (id 5568103) | [Rulesets](https://github.com/jfmurciego/DiputadodeDistrito/settings/rules/26311854) |
| 8 | Borrar la regla sobrante «Restrict Deletions» (desactivada desde 23-09; ya lo cubre `proteger-main`) | **Pendiente** | [Rulesets](https://github.com/jfmurciego/DiputadodeDistrito/settings/rules/23868377) |
| 9 | Seguridad de código (paso nuevo, no está en la guía): activar «Secret scanning», «Push protection» y «Dependabot security updates» (gratis en repositorio público) | **Pendiente.** Los cinco ajustes de `security_and_analysis` están `disabled` | [Advanced Security](https://github.com/jfmurciego/DiputadodeDistrito/settings/security_analysis) |
| 10 | Acceso: colaboradores, apps instaladas (conservar la de registro), 2FA y los tres tokens de R2 (lectura, escritura sin borrado, borrado) sin sustituir aún los actuales | Sin verificar (403). Los tokens son del lado de Cloudflare | [Colaboradores](https://github.com/jfmurciego/DiputadodeDistrito/settings/access) · [Apps](https://github.com/jfmurciego/DiputadodeDistrito/settings/installations) · [2FA](https://github.com/settings/security) · [R2](https://dash.cloudflare.com/?to=/:account/r2/api-tokens) |

**Comprobación tras aplicar (solo lectura, desde la nube):** `gh api repos/jfmurciego/DiputadodeDistrito --jq '{allow_squash_merge,allow_merge_commit,allow_rebase_merge,allow_auto_merge}'` debe dar `true, false, false, true`; `gh api repos/jfmurciego/DiputadodeDistrito/rulesets/26311854 --jq '[.rules[].type]'` debe incluir `pull_request`. Los pasos 1 a 4 y 10 solo se ven en la web.

**Revisión de la guía contra la realidad.** (a) La guía dice «Settings → Branches» en `CODEOWNERS`, pero el repositorio usa rulesets: ese texto de `.github/CODEOWNERS` es de otra época (fichero de autoridad: no se toca aquí). (b) El paso E de la guía (prueba con PR de documentación) sigue siendo la red de seguridad: si tras el paso 6 el Coordinador o el auto-merge no pueden fusionar, quitar solo «Require a pull request». (c) La guía no cubre el paso 9 ni el 8.

## 2. Diseño por tarea

Estado en `main` (a diferencia de lo que dice `PLAN.md`, donde las tres siguen «PENDIENTE»): lo principal de T-550, T-552 y T-554 ya está en código desde el 03-12 al 06-12. Lo que sigue es lo que falta.

### T-550 — Gobierno de las fusiones

- **Hecho.** `motor/herramientas/exigir_revision.py` (rutas protegidas = las de `decidir_auto_merge.RUTAS_PROTEGIDAS`, falla cerrado); enganche en `p90-automatico.yml` (`revisor_comprobar` y `veredicto`: revisión obligatoria con o sin etiqueta, sin el token de revisor `veredicto` falla); tests `test_t550_exigir_revision` y `test_t550_enganche_revisor`.
- **Falta.** (1) Que GitHub, y no solo el workflow, exija la PR: pasos 6 y 7 de la lista. Hoy un administrador puede empujar a `main` sin PR ni `veredicto` (bypass «Always»). (2) `.github/CODEOWNERS` solo sirve si se activa «Code Owners» en la regla. (3) Un test que compare `RUTAS_PROTEGIDAS` con `CODEOWNERS` para que no diverjan.
- **Toca autoridad (el control de seguridad lo bloqueará sin tu frase en el chat que ejecuta).** `.github/CODEOWNERS`, `motor/herramientas/decidir_auto_merge.py`, `.github/workflows/p90-automatico.yml`, la regla `proteger-main` (ajuste de GitHub). Ninguna sesión puede ampliar la autoridad de otra ni cambiar mecanismos de fusión sin revisión.
- **Decisión de Jesús.**
  - D-A: ¿exigir «Code Owners»? Hoy no revisas ni fusionas PR (11-12): con esa casilla, cada PR que toque workflows o `motor/ddd_core/` esperaría tu aprobación, salvo el bypass de administrador. Recomendación: activar solo «Require a pull request» (paso 6), dejar «Code Owners» sin activar y el bypass de administrador como está; el revisor independiente obligatorio de T-550 ya cubre las rutas protegidas.
  - D-B: ¿bypass de administrador a «solo PR»? Recomendación: sí, pero solo después de la prueba del paso 6 (la guía ya lo dice).

### T-552 — Custodia de llaves

- **Hecho.** `motor/configuracion/llaves_r2_jobs.tsv` (lista que solo encoge; 69 jobs en la entrada de registro, 77 filas hoy) y `pruebas/tests/test_t552_llaves_r2.py` (un job nuevo con llaves falla; en workflows con `pull_request`, un job con llaves debe tener entorno o excluir el evento; humo de P00 sin llaves en PR).
- **Falta.** (1) El criterio aprobado («ningún job que no publique ni archive recibe las llaves») **no se cumple**: P10, P20, P30, P80 y la cadena leen y escriben R2 con las mismas llaves; la lista solo congela el reparto. (2) Tres jobs de `p00-campana.yml` (`cierre_rama`, `resultado`, `recuperar`) están como excepciones nombradas. (3) Tres tokens de R2 por uso (lectura, escritura sin borrado, borrado) y su reparto por job: exige cambiar los workflows de la cadena (la sustitución en GitHub «va aparte», paso 10). (4) Rotación: ninguna fecha ni procedimiento escritos.
- **Diseño mínimo.** Fase 1 (tú): crear los tres tokens (paso 10). Fase 2 (implementador, un PR): columna de uso en el `.tsv` (`lectura`, `escritura`, `borrado`) y test que verifique que solo los jobs `borrado` (P70, poda) leen el token de borrado. Fase 3 (otro PR, por familia, D-129/D-130): cada workflow pasa a su token. Fase 4: retirar el token amplio y anotar la fecha de rotación en la guía.
- **Toca autoridad.** `motor/configuracion/llaves_r2_jobs.tsv` (solo crece con tu aprobación, D-287), todos los `.github/workflows/p*.yml` de la fase 3 y los secretos de GitHub (no se pueden listar desde la nube).
- **Decisión de Jesús.** D-C: ¿tres tokens por uso, o solo separar el de borrado (el que importa por ser irreversible)? Recomendación: solo separar el de borrado en la primera ola (poda P70 y nada más); lectura y escritura se quedan juntas hasta que haya incidente. Coste: un PR pequeño en vez de cambiar unos 70 jobs.

### T-554 — Revisión y operaciones irreversibles

- **Hecho.** Puerta `irreversible` (job sin secretos ni permisos) en P50 (`confirmar`: Release, Sigstore y Zenodo real) y P70 (`confirmar_poda`: poda real de R2); `pruebas/tests/test_t554_irreversibles.py` (18 pruebas). Alcance fijado por D-290: la P40 suelta no pasa por la puerta (va con la ficha D-52).
- **Falta.** (1) Confirmar que el entorno `irreversible` existe con revisor y solo `main` (paso 1): si no existiera, GitHub lo crearía sin revisor y la puerta no frenaría nada. (2) Una prueba de humo real: lanzar una poda simulada y un destino `prueba` y comprobar que no piden aprobación, y una poda real contra un cubo de pruebas que sí la pida (esto es una ejecución: exige tu frase). (3) Los tokens de borrado siguen sin moverse (depende de T-552). (4) Otros borrados irreversibles fuera de P70 (borrado de ramas, de releases, `gh release delete`): sin inventario; añadir al test una búsqueda de `release delete`, `rm`/`delete-object` y `git push --force` en workflows.
- **Toca autoridad.** `.github/workflows/p50-publicacion-academica.yml`, `p70-archivo.yml` y `p40-publicacion.yml` (si D-290 cambia), el entorno `irreversible` (ajuste de GitHub) y la excepción a D-127.
- **Decisión de Jesús.** D-D: ¿incluir la P40 suelta (publicación en el visor) en la puerta? Recomendación: no; es reversible con la vuelta atrás de T-535 y cada aprobación añadida frena el motor repetible. D-E: ¿una frase tuya autoriza la ejecución de prueba de humo del punto (2)? Recomendación: sí, con tope de un intento y cubo de pruebas.

## 3. Resumen para el planificador

- `PLAN.md` (l. 680 a 684) sigue con T-550 y T-554 «PENDIENTE» y T-552 «PENDIENTE (ventana 7)»: el código principal de las tres ya está en `main` (registros del 03 al 06-12). Propuesta de estado: T-550 y T-554 «HECHAS en código; falta el ajuste de GitHub (pasos 1, 6 y 7)»; T-552 «HECHA la lista y el test; faltan los tokens por uso». `PLAN.md` solo lo edita el planificador: aquí no se toca.
- T-551 puede pasar a «HECHA» cuando los pasos 5, 6, 8 y 9 estén aplicados y se verifiquen los demás en la web.
