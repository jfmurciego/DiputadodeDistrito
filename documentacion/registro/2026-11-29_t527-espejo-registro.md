## 2026-11-29 — T-527 — Espejo anclado de los productos del registro del visor

**Causa (E-1 de T-509):** P40 sube cada producto con `POST git/blobs` y guarda solo el sha: los blobs del registro no cuelgan de
ningún árbol ni referencia y GitHub no promete conservarlos.

**Cambio:** `herramientas/espejo_registro_productos.py` 1.0.0 (fichero nuevo): lee `orchestracion/publicaciones_visor.json`, cuenta N,
comprueba cada `blob_sha` con `git cat-file -e` y construye un árbol plano (nombre = `id`) y un commit sin padres, determinista. Por defecto es
ensayo (sin referencia); `--ref refs/ddd/productos` crea la referencia local; `--traer` baja con `gh api` los ausentes y verifica sha256 y sha git.
Nunca empuja. Sin cambios en workflows, P40 ni el registro.

**N:** 481 = 245 M06 + 234 M08 + 2 estáticos (`static-aragon`, `static-castilla_y_leon`), todos con `blob_sha` único. El informe dice 479 porque no cuenta
los 2 estáticos; la orden dice 481, que es el registro.

**Pruebas:** `tests/test_t527_espejo_registro.py` (7): N desde el registro real; ensayo N de N en un repositorio con los blobs, determinista y sin
referencia; falla y nombra el objeto si falta uno (control negativo); `--ref` solo bajo `refs/ddd/`; ids o blobs repetidos rechazados; `--traer` repone
y rechaza otro sha256. En el clon superficial del repositorio el ensayo real da 2 de 481 presentes y sale 1: hace falta `--traer` (lo ejecuta el Operador).

**Riesgos / efectos:** ninguno en datos ni huellas (no toca M04/M05/política). El push de la referencia y el cambio de P40 que la mantenga quedan fuera
(Operador, con frase del propietario).
