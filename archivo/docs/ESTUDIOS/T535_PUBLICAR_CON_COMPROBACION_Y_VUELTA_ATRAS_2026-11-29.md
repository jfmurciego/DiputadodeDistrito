# T-535 · Publicar con comprobación y vuelta atrás (solo diseño)

VERSIÓN: 1.1.0 · FECHA: 2026-11-30 · ESTADO: aprobado (D-232) e implementado en T-582, con el cambio D-233 (§7) · ANTERIOR: legacy/docs/ESTUDIOS/T535_PUBLICAR_CON_COMPROBACION_Y_VUELTA_ATRAS_v1.0.0_20261129.md
CAMBIOS: 1.1.0 (T-582, 30-11): §7 nueva con el cambio D-233 (la copia de la versión anterior se guarda en R2, no en artefactos de GitHub);
  donde §3 y §4 dicen «artefacto `github-pages-<intento>`» y `retention-days: 14`, manda §7.
Origen: hallazgos F-3 y F-4 de T-509 (`docs/AUDITORIAS/INVESTIGACION_2026-11-28/F_publicacion.md` en la rama `investigacion/2026-11-28`),
orden D-217, fila T-535 del informe (`INFORME.md:255`). Nada de esto se ha lanzado, publicado ni cambiado en código.

## Preguntas al propietario (responder antes de implementar)

**(a) ¿Aprobar el diseño?** (D-216: cambia publicación y CI.)
- Recomendación: **sí**. Es una sola tarea, en una PR, sin lanzar ni publicar nada hasta que el propietario dé su frase.
- **Sí:** se abre la implementación (P40 1.8.0 → 1.9.0, `publicar_doble_vuelta.py` y `version_sitio.py`), con los criterios de
  la §5 como prueba; el caso del 26-11 se para antes de tocar lo público y cada P40 dice qué versión sirve la web.
- **No:** queda como estudio; un error visible sigue costando 40 min o más y el caso del 26-11 se vuelve a detectar solo
  tras desplegar. **Solo comprobar (sin «Volver a la anterior»):** se implementan §2 y se quita §3; menos piezas, sin freno
  de emergencia.

**(b) ¿Retención de 14 días de los artefactos de Pages?** (hoy 1 día: sin esto, «Volver a la anterior» solo sirve el mismo día.)
- Recomendación: **14 días**, si Settings → Billing muestra que el plan cubre unos 5,3 GB; si no, **7 días** (unos 2,7 GB).
- **14:** se puede volver a cualquier P40 de las dos últimas semanas; unos 5,3 GB vivos, por encima de la cuota de los planes
  Free/Pro/Team (0,5–2 GB), así que habría exceso facturado salvo en Enterprise Cloud (50 GB).
- **7:** cubre errores vistos en la semana; mitad de almacén.
- **1 (hoy):** coste nulo, pero la vuelta atrás solo vale si se pide el mismo día.

**(c) ¿Que «Volver a la anterior» no restaure el registro?** (`orchestracion/publicaciones_visor.json` sigue en B.)
- Recomendación: **sí, que no lo restaure**: es un freno de emergencia y el arreglo sigue siendo una PR.
- **Sí (no restaura):** la web vuelve a A en minutos; el registro queda en B y la siguiente P40 vuelve a B salvo que se revierta
  en `main` el commit de registro de B (el resumen lo avisa).
- **No (restaura también):** web y registro coinciden, pero el workflow debe revertir un commit en `main` (más piezas, CI y
  riesgo de conflicto con otras PR) y deja de ser un solo paso.

## 1. Qué pasa hoy, por qué, qué recibe, qué pasa si no

- **Hoy (antes de publicar):** la doble vuelta se baja antes del despliegue con `publicar_doble_vuelta.py --sitio`
  (`p40-publicacion.yml:608-619`), que lee primero la copia ya promovida en `mapas/` y solo si falta mira la clave fijada en
  `interno/` (`herramientas/publicar_doble_vuelta.py:128-145`, llamada en l. 330 y 379). La promoción, en cambio, lee solo
  `interno/` (`publicar_doble_vuelta.py:505`) y corre **después** de `deploy-pages` (`p40:777-789`). Caso del 26-11 (run
  45873075949): `mapas/` traía el sha256 fijado, `interno/` no; la web se desplegó y la promoción dio `INFORME_SHA256_DISTINTO`
  con la web ya pública (F-4).
- **Hoy (después de publicar):** nadie pide la web pública. La evidencia final (`p40:791-814`) evalúa el sitio candidato local
  (`--registry /tmp/site-candidate/...`) y solo guarda `page_url`; el sitio no lleva `version.json`.
- **Hoy (vuelta atrás):** ninguna directa. El artefacto de Pages se sube sin `retention-days` (`p40:715-718`; 1 día según F-3,
  §3); `deploy-pages` toma el artefacto del propio run (`p40:743-746`). Retirar un error es revertir en `main`, CI y otra P40
  con su frase: más de 40 min (F-3, §3).
- **Recibe el propietario:** (1) el caso del 26-11 para antes de tocar lo público; (2) el log de cada P40 dice qué versión sirve
  la web y si es la publicada; (3) una opción «Volver a la anterior» en P40 que vuelve a desplegar el sitio anterior tal cual, sin
  reconstruir, en minutos.
- **Si no se hace:** un error visible sigue costando 40 min o más; un rojo tras desplegar deja la web y `mapas/` desalineados;
  retirar Pages (D-194) sigue sin la vuelta atrás que el plan de corte da por hecha (F-5, pieza 5).

## 2. Qué se comprueba antes y después de publicar

**Antes de `deploy-pages` (nuevo paso, entre «Validar sitio candidato completo» `p40:621` y `upload-pages-artifact` `p40:715`):**
- «Comprobar la promoción antes de desplegar (T-535)»: `publicar_doble_vuelta.py promover --comprobar`, nuevo modo de
  `promover` (`publicar_doble_vuelta.py:550`) que hace toda la validación de `_promover_ambito` (l. 499-…: informe fijado,
  sha256, run, ZIP OK) con `subir` nulo: no escribe nada. Un fallo para el job **antes** de lo público (salida ≠ 0, mismo
  código `INFORME_SHA256_DISTINTO`). Mismas credenciales que el paso de la doble vuelta (`p40:610-616`, `R2_BUCKET`).
- «Huella del sitio (T-535)»: `herramientas/version_sitio.py escribir` deja en la raíz del candidato `version.json`:
  `{run, intento, commit, fecha, sitio_sha256}`, donde `sitio_sha256` es el sha256 de la lista ordenada «ruta sha256» de todos
  los ficheros del sitio (sin el propio `version.json`). La lista va también en `_sitio/ficheros.sha256`.

**Después de `deploy-pages`, tras persistir y promover (nuevo paso, antes de «Registrar evidencia» `p40:791`):**
- «Comprobar lo público (T-535)»: `version_sitio.py comprobar-publico --url "$PAGE_URL" --esperado <run>.<intento>` pide
  `version.json?r=<run>` con espera creciente y tope de 10 min (tope de diseño; no se acredita desde la documentación
  oficial cuánto tarda la caché de Pages en servir lo nuevo, así que el primer run real lo mide y el tope se ajusta con ese
  dato). Imprime siempre «version.json público = <run>.<intento> (esperado <run>.<intento>)». Si no
  coincide al tope: `::error::PUBLICO_DISTINTO` y job en rojo; **no** deshace nada (la web ya está desplegada); la salida
  propone «Volver a la anterior».

## 3. Volver a la versión anterior en un paso

- **Cómo lo pide el propietario:** P40, «Qué publicar» = «Volver a la anterior» (nueva opción del `type: choice`, `p40:72-79`;
  sin parámetros técnicos, D-129/D-130). Con `simular` (por defecto, `p40:85-89`) solo dice qué run restauraría y si su
  artefacto sigue vivo.
- **Qué hace la máquina:** `resolver` toma la versión pública (`version.json` de la web) y busca el último run de P40 correcto
  desde `main`, anterior a ella, con artefacto `github-pages-<intento>` vivo. `preparar` corre solo como puerta del entorno
  `produccion` (el clic del propietario, `p40:159`), sin su commit de estado. En `publicar` se saltan todos los pasos de
  construcción y comprobación del registro (`p40:263-699`, condición `modo != volver`) y se añade «Recuperar el sitio
  anterior»: baja el ZIP del artefacto por la API (`actions: read`, ya concedido en `p40:93`), desempaqueta `artifact.tar`
  (como `subir_r2`, `p40:857-869`), recalcula la lista de sha256 y exige que coincida con el `_sitio/ficheros.sha256` y el
  `sitio_sha256` que trae ese sitio. Después, los mismos `upload-pages-artifact`, espera T-454, `deploy-pages` y
  «Comprobar lo público» con `--esperado` = el run restaurado.
- **Qué no toca:** no persiste el registro (paso `persistir` saltado), no promueve `mapas/`, no reconstruye. La web vuelve a A;
  `orchestracion/publicaciones_visor.json` sigue en B. El resumen lo dice: «web en A; registro en B: la siguiente P40 vuelve a
  B salvo que se revierta en `main` el commit de registro de B». La vuelta atrás es un freno de emergencia; el arreglo sigue
  siendo una PR.
- **R2:** `subir_r2` (`p40:826-…`) recibe el mismo artefacto restaurado y sube A con `--p40-run` = run de A. Es «escribir la
  vigente» (D-188, `PLAN.md:329`): no hace falta reabrir D-188. Las claves por versión en R2 (F-3, segunda parte) quedan fuera.
- **Retención:** `retention-days: 14` en `upload-pages-artifact` (`p40:715-718`). Unos 295 MB por run (F-9); con el ritmo de
  F-4 (18 runs en unas dos semanas) son unos 5,3 GB de artefactos vivos (18 × 295 MB). Hoy `upload-pages-artifact` retiene
  1 día (valor por defecto, `actions/upload-pages-artifact` `action.yml:13-16`), así que «Volver a la anterior» solo serviría el
  mismo día. Verificado en la documentación oficial: el almacén de artefactos de Actions tiene una cuota por plan (Free y Free
  para organizaciones 500 MB, Pro 1 GB, Team 2 GB, Enterprise Cloud 50 GB; `github/docs`
  `content/billing/reference/product-usage-included.md:24-32`), compartida con Packages, y el exceso se factura por GB-hora
  (`content/billing/concepts/product-billing/github-actions.md:43-52`). El plan de la cuenta y la tarifa no constan en el
  repositorio ni se acreditan desde la nube: los mira el propietario en Settings → Billing (pregunta b).

## 4. Qué cambia en P40 (1.8.0 → 1.9.0)

| Sitio | Cambio |
|---|---|
| `on.workflow_dispatch.inputs.que_publicar` (`p40:72-79`) | opción «Volver a la anterior» |
| `resolver` (`p40:98-…`) | salida `modo` (`publicar` / `volver`) y `run_anterior` |
| `preparar` (`p40:155-…`) | en `volver`, solo la puerta de entorno; sin commit de estado |
| `publicar` (`p40:215-…`) | paso «Comprobar la promoción antes de desplegar»; «Huella del sitio»; en `volver`, construcción saltada y «Recuperar el sitio anterior»; `retention-days: 14`; «Comprobar lo público» tras promover |
| `subir_r2` (`p40:830-831`) | condición: `registro_persistido == 'success'` **o** `modo == 'volver'` con despliegue correcto; `--p40-run` del sitio restaurado |
| Sin cambios | orden despliegue → registro → promover, concurrencia `ddd-pages-prod`, un solo job `publicar` (D-162), entornos |

Herramientas: `publicar_doble_vuelta.py` (modo `--comprobar`, sube VERSIÓN) y `herramientas/version_sitio.py` (nueva). Las
dos con copia en `legacy/` según `.claude/rules/gobernanza.md`. No toca motor, checkpoints ni huellas.

## 5. Criterio de aceptación verificable (de la implementación)

1. **26-11 antes de desplegar:** test con R2 simulado: informe en `mapas/` con el sha256 fijado e informe en `interno/` con
   otro. `promover --comprobar` sale ≠ 0 con `INFORME_SHA256_DISTINTO` y no escribe nada; y un test del YAML exige que ese
   paso esté antes de `upload-pages-artifact` y de `deploy-pages` en `publicar`. Debe fallar en `main` de hoy y pasar después.
2. **Lo público es lo publicado:** test con servidor simulado: `comprobar-publico` sale 0 cuando `version.json` coincide, ≠ 0
   con `PUBLICO_DISTINTO` cuando no, e imprime la línea «version.json público = …» en los dos casos. En la primera P40 real
   (con la frase del propietario), el log trae esa línea con el run y el intento de ese run.
3. **Vuelta atrás byte a byte, sin reconstruir:** test con dos sitios A y B empaquetados como `artifact.tar`: «recuperar»
   sobre A da un árbol cuya lista de sha256 es la de A, fichero a fichero; con un fichero alterado sale ≠ 0. Test del YAML:
   en modo `volver` ningún paso de construcción (`materializar_registro`, `preparar_visor`, `preparar_portada`,
   `publicar_doble_vuelta.py --sitio`) ni `persistir` puede correr. El tiempo real (objetivo: menos de 5 min de clic a
   «version.json público = A») se cronometra en un simulacro con la frase del propietario, no en el test.
4. Suite de P40 (`tests/test_t372_p40_equivalencia.py`, `tests/test_t510_p40_r2_publicacion.py`, `tests/test_t419_*`) en verde.

## 6. Lo que decide el propietario

- Aprobar este diseño (D-216: cambia publicación y CI).
- `retention-days: 14` (o menos) a la vista del coste del almacén de Actions.
- Que «Volver a la anterior» no restaure el registro (alternativa: que también revierta el commit de registro; más piezas).

**Objeción (D-216):** la vuelta atrás de Pages deja de servir cuando Pages se retire (D-194); para R2 sin reconstruir hacen
falta versiones guardadas, que van contra D-188. Si el corte se acerca, esa reapertura es la que decide.

## 7. Cambio D-233 (30-11): la versión anterior se guarda en R2

Decisión del propietario (D-233, «mover lo máximo a R2»), recibida por el Coordinador: el almacén de artefactos de Actions está al límite
(0,5 de 0,5 GB) y los artefactos caducan. Sustituye en §3 y §4 todo lo que dependía del artefacto de Pages:

- **Guardar:** cada P40 que despliega desde `main` (no en «Volver a la anterior») guarda el sitio desplegado en R2, bajo su propio prefijo
  `versiones-web/<run>.<intento>/`: `sitio.tar` (metadatos `sha256` y `run`, comprobados con `head-object` tras subir) y su ficha
  `version.json` (la huella del sitio de §2 más el sha256 y los bytes del tar). Paso «Guardar la versión en R2 (T-535)», tras promover.
  CLI `aws` del runner y las credenciales R2 de la doble vuelta; sin boto3 ni pip.
- **Retención:** `RETENCION_VERSIONES_WEB_DIAS: 14` en el job `publicar`, único sitio del número (el propietario puede bajarlo a 7). Tras
  guardar se borran las versiones de más de esos días, nunca las dos más recientes, solo claves del prefijo y con tope de 20 por pasada.
  El artefacto de Pages vuelve a su retención por defecto (1 día): ya no sirve para volver atrás.
- **Volver a la anterior:** `resolver` lee `version.json` de la web pública y elige en R2 la versión más reciente con run anterior y ficha
  completa; `publicar` la baja, exige el sha256 del tar de la ficha y la huella byte a byte (§3) antes de desplegarla. Nada se reconstruye.
- **Sin claves de R2:** `R2_SIN_CLAVES` y salida 3, con el nombre de las variables que faltan; el job queda en rojo.
- **Las tres respuestas del propietario no cambian:** (a) el diseño sigue aprobado; (b) los 14 días se mantienen, ahora sobre R2 (unos
  5,3 GB con el ritmo de F-4) en lugar del almacén de Actions, así que desaparece el exceso facturado de Actions que motivaba la pregunta;
  (c) la vuelta atrás sigue sin tocar `orchestracion/publicaciones_visor.json`.
- **Objeción de §6, actualizada:** guardar versiones en R2 es justo lo que D-188 evitaba («solo la vigente»); D-233 lo admite para este
  prefijo, aparte de `web/actual/` y del bucket del sitio, que siguen siendo solo la vigente. Esto también resuelve la vuelta atrás tras retirar
  Pages (D-194) sin reabrir D-188 para el resto.
