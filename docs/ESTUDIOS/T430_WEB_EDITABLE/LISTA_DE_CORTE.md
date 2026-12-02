# T-534 · Lista de corte a Cloudflare (la web de GitHub Pages a R2)

VERSIÓN: 1.2.1 · FECHA: 2026-12-02 · ESTADO: puesta al día con ensayo en seco (T-601, D-241); a la espera del propietario (D1-D4 y la frase de la ficha) · ANTERIOR: `legacy/docs/ESTUDIOS/T430_WEB_EDITABLE/LISTA_DE_CORTE_v1.2.0_20261202.md` (1.1.0 y 1.0.0: `legacy/`)
CAMBIOS 1.2.1 (Coordinador, 02-12): estado de E1-E5 comprobado por el propietario y P40 «solo el sitio» antes del corte (§ «Estado de los pasos E»).
CAMBIOS 1.2.0 (T-671, #1222): precondición E6 del corte: el plan B de `explorar.js` 1.15.0 (si `datos.` falla al arrancar, el mapa usa los datos del propio sitio) no sirve en `ddd-web-sitio`, que no lleva datos propios.
CAMBIOS 1.1.0: estado real de R1-R5 contra `main` de hoy (§6), ensayo en seco sin cambiar nada, y ficha D-52 `docs/autorizaciones/2026-12-01_corte-cloudflare-preparacion.md`. La web antigua (Pages) no se apaga el día del corte (§3, §4 V3).

**Qué es.** La lista de una página que recorre el corte paso a paso: quién hace cada paso, qué se comprueba tras él y cómo se
vuelve atrás. Criterio: informe de T-509, `F_publicacion.md` §4 F-5 (rama `investigacion/2026-11-28`). Sustituye a
`REDISENO_R2.md` §3.3-§3.5 y §7 pasos 9-10 (el resto del rediseño sigue valiendo). No cambia ningún workflow ni lanza nada.

**Quién.** `P` = propietario (su cuenta de Cloudflare o de GitHub, a mano) · `O` = Operador, solo con la frase del propietario
en su chat (D-52) · `I` = implementador (PR) · `C` = Coordinador, presente en la ventana del corte.
**Cifras de Cloudflare**: nombres del panel, sintaxis de reglas y tiempos van «por verificar» (como en `REDISENO_R2.md`, cabecera):
se comprueban en el ensayo, no se dan por buenos.

## 0. Decisiones previas (propietario; recomendación entre paréntesis)

| # | Pregunta | Por qué |
|---|---|---|
| D1 | `www.`: ¿redirigir a `diputadodedistrito.es` en vez de conectarlo al bucket? **(Sí)** | `REDISENO_R2.md:142` conecta los dos: contenido doble (F-5.3) |
| D2 | `github.io`: ¿dejar Pages viva con una página que lleva al dominio, sin apagarla? **(Sí; cambia D-194, pregunta 8)** | Al retirar Pages mueren las direcciones ya citadas (`CITATION.cff:20`, `herramientas/zenodo_deposito.py:47`, `visor/v2/construir_vista_previa.py:21` y otros; nueve ficheros en total según el informe) y no se pueden redirigir desde fuera (F-5.4) |
| D3 | 404: ¿se acepta en el corte el texto técnico de R2 y se hace después un Worker (`REDISENO_R2.md` §1.3, opción B)? **(Sí)** | No hay `404.html` (F-5.2); no bloquea el corte |
| D4 | Umbrales (propuesta, a ajustar): **listo para cortar** = todo lo de §2 en verde y dos P40 seguidas con «Subida a R2 completa» (`p40-publicacion.yml:935`). **Incidencia** (reinicia las dos semanas) = un 5xx, o un 404 en las 20 direcciones del guion; el mapa sin distritos; `R2_SUBIDA_FALLIDA` (`p40:938`) en una P40 de la ventana; o una vuelta atrás | D-194 dice «dos semanas sin incidencias» sin definirla (F-5.9) |

## 1. Requisitos (antes de tocar el dominio; nada de esto cambia lo que ve el público)

| # | Quién | Qué | Se comprueba | Vuelta atrás |
|---|---|---|---|---|
| R1 | P | GitHub → Settings → Environments → `publicacion`: variables `R2_WEB_BUCKET`, `R2_SITIO_BUCKET` (y `R2_ACCOUNT_ID`, variable o secreto) y secretos `R2_WEB_ACCESS_KEY_ID`, `R2_WEB_SECRET_ACCESS_KEY`, `R2_SITIO_ACCESS_KEY_ID`, `R2_SITIO_SECRET_ACCESS_KEY` (nombres: `p40:877-897`; el job `subir_r2` ya declara el entorno, `p40:832`) | Se ve en R4: sin ellas la P40 avisa `R2_SIN_BUCKET` (`p40:930`) | Borrar las variables: la subida vuelve a «no se sube nada» y Pages no se entera |
| R2 | P | `REDISENO_R2.md` §7 pasos 1-8: buckets `ddd-web-sitio` y `ddd-web-pruebas`, dominios `pruebas.` y `nueva.`, tokens con permiso solo sobre su bucket. (Los pasos 1-7 no dependen de este documento; el 8 son las reglas del ensayo, E1.) | Cada dominio en «Active»; `curl -sI https://nueva.diputadodedistrito.es/` contesta desde R2 (aunque sea 404) | Desconectar el dominio / borrar el bucket vacío |
| R3 | I | T-533 (`PLAN.md:577`): `visor/v4/mapa/datos.json` hoy es `{"actual": ""}` (línea 1): con ese valor el mapa en R2 no encuentra datos (`explorar.js:216-218`: sin dirección usa rutas relativas, y el sitio de R2 no lleva `datos/`). Debe llevar `https://datos.diputadodedistrito.es/web/actual/actual.json` (`explorar.js:219` exige https y que acabe en `actual.json`) y una guarda que falle si queda vacío (F-2) | Prueba de la PR; en E4 el mapa pinta distritos | Revertir la PR |
| R4 | O (con frase) | Una P40 «Solo el sitio» desde `main` | Resumen del job «Subida a R2 completa (datos y sitio)» (`p40:935`); log `[sitio_r2] N ficheros; M a subir` con N>0 (`publicar_sitio_r2.py:99`); `https://nueva.diputadodedistrito.es/_sitio/actual.json` lleva `p40_run` = el id de ese run (`publicar_sitio_r2.py:92`) | Nada que deshacer: «Pages está publicada y NO se ve afectada; R2 conserva su índice anterior» (`p40:938`) |
| R5 | I | T-556 (`PLAN.md:600`): `publicar_web` de P90 con el entorno `publicacion`; hasta entonces solo una P40 completa publica la web en R2 (`p90-automatico.yml:1116`) | Un push a `main` que solo toque `visor/v4/` deja su `p40_run`/versión en `_sitio/actual.json` | Revertir la PR |

R3 y R5 son los únicos pasos de código; no los hace el propietario ni el Operador. R3 está en la cola (T-533); no se corta sin él.

## 2. Ensayo en `nueva.diputadodedistrito.es`

| # | Quién | Qué | Se comprueba | Vuelta atrás |
|---|---|---|---|---|
| E1 | P | Cloudflare → zona → Rules: «Transform Rules → URL Rewrite» «Índice de carpetas» y «Redirect Rules» «Barra final de mapa», **limitadas por ahora al nombre `nueva.diputadodedistrito.es`** (si no, tocarían ya el dominio real). Texto de trabajo (por verificar; el enviado al Planificador el 26-11, `TRASPASO_COORDINADOR_2026-11-28.md:47-48`, no está en el repositorio, F-5.1): rewrite si `ends_with(http.request.uri.path, "/")` → ruta `concat(http.request.uri.path, "index.html")`; redirect 301 si la ruta no acaba en `/` ni contiene `.` → `concat(http.request.uri.path, "/")` | Los tres casos: `/mapa/` → 200 con HTML; `/mapa` → 301 a `/mapa/`; `/docs/citar.html` → 200 (`curl -sI`). Dejar escrito aquí el texto que funcionó | Desactivar la regla |
| E2 | P | Regla de cabecera `X-Robots-Tag: noindex` solo para `nueva.` (hoy solo `pruebas.` lleva `noindex`, F-5.8) | `curl -sI` la muestra | Desactivar |
| E3 | P | CORS de `ddd-web-datos` (`DISENO.md` §4.2) | `curl -sI -H "Origin: https://nueva.diputadodedistrito.es" https://datos.diputadodedistrito.es/web/actual/actual.json` devuelve `access-control-allow-origin` y el cuerpo trae `"version_formato": 1` (`explorar.js:221`) | Corregir la política del bucket |
| E4 | P (con C) | Recorrer a mano la lista de `REDISENO_R2.md:83-84` (portada, Comprender, Explorar con datos de `datos.`, Metodología, `/docs/`, V3 congelada, redirecciones de `/v4/`, direcciones ya compartidas, móvil) | 20 de 20 direcciones con 200; el mapa pinta distritos de una provincia (F-2); la consola sin errores de huella | — |
| E5 | P (con C) | Simulacro de vuelta atrás: desconectar `nueva.` del bucket y volver a conectarlo, cronometrado | Tiempo anotado en esta lista (objetivo del informe: < 2 min; la cifra real solo sale aquí) | — |
| E6 | I (y P) | **Precondición del corte** (T-671): el sitio de R2 no lleva datos propios (`publicar_sitio_r2.py` excluye `datos/`, `data/`, `mapa/datos/`, `v2/datos/`), así que el plan B de `explorar.js` 1.15.0 (volver a los datos del sitio si `datos.` falla) allí no sirve y el mapa depende solo de E3. Antes de cortar, una de dos: (a) el sitio de R2 lleva los datos propios (cambio en `publicar_sitio_r2.py`), o (b) una prueba con `datos.` caído sobre el sitio de R2 (`nueva.`) deja constancia de qué ve el público | (a) el `_sitio/actual.json` de `nueva.` lista `v2/datos/provincias.json`; o (b) evidencia de la prueba enlazada en esta lista, con captura del mapa o del aviso | No cortar |

**Estado de los pasos E (02-12, comprobado por el propietario).** E1 hecho: `nueva./mapa/` da 200, `/mapa` da 301 a `/mapa/` y `/docs/citar.html` da 200. E3 hecho: CORS de `ddd-web-datos` configurado con los orígenes del dominio, `www.` y `nueva.` (el 02-12 su falta dejó el mapa sin cargar). E2 pendiente: la cabecera `X-Robots-Tag` todavía no aparece en `nueva.`. E4 (recorrido automático) hecho: 20 direcciones, Pages y `nueva.` iguales en 19; la única diferencia es una página inexistente (Pages da 404; `nueva.` da 301 a la misma ruta con barra por la regla de E1b y después el 404 de R2, aceptado por D3); `/auditoria-registro.html` y `/compartir-tarjeta.html` dan 404 en las dos (no se publican; no es regresión). Con la revisión a ojo de la portada y el mapa de `nueva.`, E4 completo. E5 hecho: 5 s para desconectar (pasa a 401) y 5 s para volver a 200, muy por debajo del objetivo de 2 min. E2 no bloquea el corte (`nueva.` se desconecta en C6). E6 sigue pendiente. **Antes del corte**: el Operador lanza una P40 «solo el sitio» para que R2 lleve el plan B del mapa (`explorar.js` 1.15.0) y el aviso de fuente no oficial de las autonómicas; se lanza en el hueco entre la fase de fuentes y la de mapas de la regeneración, o en paralelo si no estorba a la P00, nunca en mitad de las olas.

**Listo para cortar** (D4): R1-R5 hechos, E1-E6 en verde, dos P40 seguidas completas, D1-D4 contestadas. El guion
`herramientas/comprobar_corte.py` (informe F-5, aceptación) no existe: hasta que se haga (tarea aparte), E4 es manual.

## 3. Corte (ventana de poco tráfico; `C` presente; Pages sigue desplegada y sin tocar)

| # | Quién | Qué | Se comprueba | Vuelta atrás |
|---|---|---|---|---|
| C0 | P | Zona → DNS → Records → «Export» y guardarlo fuera de GitHub (apunta los registros del dominio y de `www.` que hoy llevan a Pages; `REDISENO_R2.md:88`) | El fichero lista el dominio y `www.` hacia `jfmurciego.github.io` | Es la información de la vuelta atrás |
| C1 | P | Ampliar las reglas de E1 al dominio real (quitar la condición del nombre `nueva.`) | `curl -sI https://diputadodedistrito.es/mapa/` sigue 200 (todavía sirve Pages; si la regla lo rompe, desactivarla ya) | Volver a limitarlas a `nueva.` |
| C2 | P | `ddd-web-sitio` → Custom Domains → conectar **solo** `diputadodedistrito.es`. Si Cloudflare no sustituye el registro de Pages, borrarlo a mano antes (por verificar, `REDISENO_R2.md:86`) | `curl -s https://diputadodedistrito.es/_sitio/actual.json` devuelve el índice con el `p40_run` de R4: ese fichero solo existe en R2, Pages no lo sirve, así que distingue quién contesta | Ver C5 |
| C3 | P (con C) | Repetir E4 contra el dominio real y las tres pruebas de carpeta de E1 | 20 de 20; mapa con distritos; la portada sigue enviando la visita al contador (su Worker vive en `contador.`, que acepta el origen del dominio: `DESPLIEGUE_CLOUDFLARE.md:19`) | Ver C5 |
| C4 | P | Si D1 es «sí»: registro `www.` (sin servidor, con proxy) y «Redirect Rule» 301 de `www.` al dominio sin `www.` | `curl -sI https://www.diputadodedistrito.es/` → 301 con `location` al dominio | Quitar la regla |
| C5 | P | **Vuelta atrás** si falla C2 o C3: desconectar el dominio del bucket y restaurar los registros de C0 | `_sitio/actual.json` en el dominio da 404 y las páginas vuelven a servirse desde Pages (que seguía desplegada, sin tocar). Anotar tiempo y causa; cuenta como incidencia (D4) | — |
| C6 | P | Desconectar `nueva.` y borrar su regla de `noindex` (`REDISENO_R2.md` §8.9) | `nueva.` ya no contesta | Volver a conectarlo |

**Cambio respecto a `REDISENO_R2.md` §7.10:** **no** se quita el dominio propio en GitHub → Settings → Pages en el corte. Quitarlo
choca con la vuelta atrás (F-5.5: sin el dominio, Pages ya no serviría en él y volver exigiría reconfigurarlo y esperar el
certificado, por verificar). Se hace en V3, y solo si D2 es «no».

## 4. Ventana de dos semanas y cierre

| # | Quién | Qué | Se comprueba | Vuelta atrás |
|---|---|---|---|---|
| V1 | I, O | Durante la ventana no se cambia P40 ni P90 para que dejen de desplegar Pages: cada publicación sigue dejando ambas al día, así volver atrás es volver a una web actual (F-5.5) | Cada P40 de la ventana trae «Subida a R2 completa» (`p40:935`) | — |
| V2 | O | Contar incidencias (D4) | Lista anotada en esta página; cada incidencia reinicia las dos semanas | — |
| V3 | P | Día 14 sin incidencias: si D2 «sí», Pages queda viva con la página puente (tarea `I`: sustituye el contenido de Pages por un aviso y un enlace al dominio); si «no», quitar el dominio propio en Pages (antiguo paso 10) y que P40 deje de desplegarla (PR de CI: la fusiona el propietario con su frase, D-194) | La dirección `github.io` lleva al dominio (D2) o deja de servir (no) | Con D2 «sí», nada que deshacer; con «no», publicar de nuevo en Pages es una P40 más |
| V4 | I | Cambiar la dirección de cita a `https://diputadodedistrito.es/` en `CITATION.cff:20` y `herramientas/zenodo_deposito.py:47` (y los demás ficheros con `github.io`; los dos históricos, no), con las cabeceras y `legacy/` que pide `gobernanza.md` y `test_t127_metadatos_zenodo` | Los tests de esos ficheros en verde | Revertir la PR |

## 5. Lo que esta lista no resuelve

- No existe `comprobar_corte.py` ni la regla de carpetas en el repositorio: E1 y E4 dependen de la mano del propietario hasta que se hagan.
- Las reglas, el tiempo de propagación del DNS, si el dominio de R2 admite lo que se supone y la compresión de `.geojson` están sin
  verificar (el informe, §6, tampoco pudo abrir Cloudflare desde la nube): los resuelve el ensayo.
- F-3 (versiones inmutables y `revertir` en R2) va contra D-188 y no está aquí: la vuelta atrás de esta lista es la de dominio
  y Pages, no la de una publicación concreta.

## 6. Ensayo en seco del 2026-12-01 (T-601; solo lectura, sin tocar DNS, Pages ni R2)

Hecho desde la sesión del Operador con `main` de hoy. Límite: la red de la nube bloquea `diputadodedistrito.es` y sus subdominios y
`github.io` (403 del proxy del entorno), y el panel de Cloudflare no se alcanza: **ninguna comprobación de dominio se pudo hacer**; son del
propietario (E1-E5, C0-C6) o de un entorno con esos hosts permitidos.

| # | Estado hoy | Cómo se sabe |
|---|---|---|
| R1 | Hecho en lo que se ve: la P40 `46423835988` (30-11, `main`) terminó en éxito con «Subida a R2 completa (datos y sitio)»; las claves de R2 funcionan. La lista de variables y secretos del entorno `publicacion` no se puede leer desde la nube (403) | Run y log de P40 |
| R2 | **Sin verificar** (paneles y dominios `nueva.`/`pruebas.`; la nube no llega) | Lo comprueba el propietario: `curl -sI https://nueva.diputadodedistrito.es/` |
| R3 | **PENDIENTE de código**: `visor/v4/mapa/datos.json` en `main` sigue siendo `{"actual": ""}` y no hay guarda que falle si queda vacío. T-533 figura HECHA (#1083) pero no cubrió este fichero (último cambio: #1082, otra cosa). Sin R3 el mapa en R2 no pinta distritos | `git show origin/main:visor/v4/mapa/datos.json` |
| R4 | Hecho una vez: P40 `46423835988` con «Subida a R2 completa» (`p40:935`). Falta la comprobación de `_sitio/actual.json` en `nueva.` (hosts bloqueados) | Run en `main` |
| R5 | Hecho: T-556 (#1072, arreglo #1104); `publicar_web` de P90 declara `environment: publicacion` | `p90-automatico.yml` 1.5.6 |
| «Dos P40 seguidas completas» (D4) | **1 de 2**: la única con «Subida a R2 completa» verificada es la del 30-11; las anteriores (hasta 29-11) son previas a las claves de R2 | Historial de P40 |
| `comprobar_corte.py` | No existe: E4 sigue manual | `ls herramientas` |
| Referencias a `github.io` (V4) | Siguen en `CITATION.cff`, `herramientas/zenodo_deposito.py`, `visor/v2/construir_vista_previa.py` y los tests/reglas que las citan; no se tocan hasta V3/V4 | `git grep github.io` |

**Falta para estar «listo para cortar»:** (1) PR de código R3 (dirección de `actual.json` y guarda); (2) una segunda P40 con «Subida a R2 completa»
(la lanza el Operador con frase aparte, o la próxima de la cadena normal); (3) R2 y E1-E5 hechos por el propietario, con D1-D4 contestadas;
(4) decidir si la tarea del guion `comprobar_corte.py` va antes del corte. El corte en sí (§3) no se ejecuta sin la frase de la ficha.
