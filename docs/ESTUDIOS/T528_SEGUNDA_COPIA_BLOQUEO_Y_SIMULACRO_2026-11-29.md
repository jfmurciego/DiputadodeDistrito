# T-528 · Segunda copia, bloqueo de borrado y simulacro de restauración (solo diseño)

VERSIÓN: 1.0.0 · FECHA: 2026-11-29 · ESTADO: diseño para aprobar (D-216), sin implementación · ANTERIOR: ninguna (fichero nuevo)
Origen: hallazgo E-2 de T-509 (`docs/AUDITORIAS/INVESTIGACION_2026-11-28/E_almacenamiento.md`), orden D-217. Nada de esto se ha creado, lanzado ni borrado.

## 1. Qué pasa hoy, qué recibe, qué pasa si no

- **Hoy:** unos 11 GB irrepetibles (9,29 GB de paquetes P10, 1,04 GB de fuentes con huella y lo publicado) viven en una sola copia
  en R2 (`ddd-research-archive`), de un solo proveedor, sin bloqueo de borrado en el bucket y sin restauración probada. La
  inmutabilidad de `fuentes/` (D-198) es una guarda de la herramienta, no del bucket.
- **Recibe el propietario:** (a) una segunda copia en otro proveedor, (b) reglas de bloqueo por prefijo en R2, (c) un simulacro que
  restaura 3 territorios desde la segunda copia sin usar R2 y comprueba sus sha256. Los pasos que solo puede dar el propietario están en el apartado 4.
- **Si no:** un borrado por error, un fallo del código, una llave filtrada o la pérdida de la cuenta de Cloudflare destruyen la única
  instantánea del seccionado de ese día; sin ella el mapa publicado no se puede repetir. Y el borrado de D-178/D-190 (tras el 29-11) se haría sin red.

## 2. Dónde va la segunda copia (volumen: ~11 GB; el simulacro baja <1 GB)

| Opción | Cumple «otro proveedor» | Bloqueo de borrado | Coste al mes (11 GB) | Fuente |
|---|---|---|---|---|
| **A. Backblaze B2** (recomendada) | sí | Object Lock (gobernanza o cumplimiento, 1 a 3.000 días); no se puede desactivar una vez activado | 11 GB × 6,95 USD/TB = **≈0,08 USD** (≈0,9 USD/año); descarga gratis hasta 3× lo almacenado | [precios](https://www.backblaze.com/cloud-storage/pricing), [Object Lock](https://www.backblaze.com/docs/cloud-storage-object-lock) |
| B. Hetzner Object Storage | sí | Object Lock, solo si se activa al crear el bucket | **≈6,49 EUR** fijos (incluye 1 TB; el precio por TB-hora de las fuentes difiere entre la FAQ y la nota de prensa de 2024) | [Hetzner](https://www.hetzner.com/storage/object-storage/), [Object Lock](https://docs.hetzner.com/storage/object-storage/howto-protect-objects/protect-object-lock-retention/) |
| C. Segundo bucket R2 (misma cuenta) | **no**: protege de borrados y fallos del código, no de perder la cuenta | reglas de bloqueo de R2 | 11 GB × 0,015 USD = **≈0,17 USD** (los 10 GB gratuitos ya los consume el bucket actual: 16,47 GB); Infrecuente 0,11 USD + 0,01 USD/GB al recuperar; salida gratis | [precios R2](https://developers.cloudflare.com/r2/pricing/) |

Consulta de precios: **29-11-2026**, hecha con el buscador web, que devolvió el contenido de esas páginas oficiales. **No he podido abrir
las páginas desde la nube** (el proxy da 403), así que las cifras no están leídas en la página misma: el propietario las confirma en el
panel antes de pagar (paso 1). Operaciones (unos miles de peticiones por copia) caen dentro de lo gratuito de R2 y se consideran despreciables en B2 (no comprobado).

**Recomendación:** A. Es la más barata, separa proveedor y cuenta, y su bloqueo protege también de una llave de CI comprometida. Diferencia de coste con C: unos 0,09 USD al mes.

## 3. Bloqueo de borrado y simulacro

**Bloqueo en R2 (reglas por prefijo, [documentación](https://developers.cloudflare.com/r2/buckets/bucket-locks/)).** Retención indefinida en
`fuentes/` y `fuentes-archivadas/` (D-203) y, cuando exista (E-3), en `publicado/`. Un prefijo con regla impide borrar y pisar claves; no impide subir claves nuevas. **No** se bloquean `mapas/` ni
`interno/` (P40 y P75 los reescriben). Un borrado bloqueado devuelve 409 `ObjectLockedByBucketPolicy`. Condiciones previas: (1) cruzar las claves que hoy cuelgan de `fuentes/` con la lista de borrado de D-178/D-190 (#968) —un prefijo bloqueado no se puede podar—; (2) que la subida de la herramienta salte la clave existente con el mismo sha256 en vez de reescribirla (reescribir daría 409).

**Bloqueo en la copia B (Backblaze).** Object Lock activado al crear el bucket, retención por defecto de 3.000 días (≈8,2 años, el máximo), modo gobernanza; la llave de escritura de CI no recibe permiso de borrar ni de saltarse el bloqueo (nombres exactos de capacidades: a confirmar en el panel). Prueba sin tocar datos reales: regla de R2 `centinela/` con retención de 1 día y un objeto de prueba; borrar o pisar debe dar 409.

**Copia, sin tareas programadas.** Un workflow solo manual («Copia B», lo lanza el Operador tras cada campaña que escriba paquetes o fuentes, D-52): copia lo que falta, **nunca borra**, falla si la clave existe con otro sha256, guarda el sha256 como metadato y escribe el índice `orchestracion/copia_b.json` (clave, sha256, bytes, fecha).

**Guion del simulacro** (workflow manual «Simulacro»; el periódico solo si el propietario lo pide):
1. Sorteo de 3 territorios entre los vigentes de `configuracion/catalogo_preparacion.yaml` (al menos uno de cada ámbito presente), con la semilla impresa en el log.
2. Job en el entorno de GitHub `simulacro`, que **solo** tiene la llave de lectura de B2: sin ninguna llave de R2.
3. Descarga de B de `paquete.zip` y manifiesto de cada territorio; sha256 = `package_sha256` del contrato.
4. Descarga del producto publicado de cada uno; sha256 = el de `archivo_r2.json` (el del registro del visor es de otro empaquetado y no vale).
5. Informe `orchestracion/simulacro_restauracion.json`: fecha, semilla, territorios, claves, sha256 esperado y obtenido, bytes, duración, veredicto por territorio. Salida con error si alguno es distinto.
6. Coste del simulacro: descarga de menos de 1 GB, dentro de la salida gratuita de B2 (0 USD).

## 4. Pasos del propietario (uno a uno, solo con la opción A; ninguna llave por el chat)

1. Crear cuenta en Backblaze (solo B2), activar la verificación en dos pasos y, en el panel de precios, confirmar los 6,95 USD/TB. Poner el tope y las alertas de gasto si el panel los ofrece (sugerido: 2 USD/mes).
2. Crear el bucket **privado** `ddd-copia-b`, región de la UE si se ofrece, con **Object Lock activado en la creación**. Retención por defecto: modo gobernanza, 3.000 días.
3. Crear la llave de aplicación `ddd-copia-b-escritura`, limitada a ese bucket: listar, leer y escribir; sin borrar ni saltarse el bloqueo.
4. Crear la llave `ddd-copia-b-lectura`, limitada a ese bucket: listar y leer.
5. En GitHub, entorno `publicacion`: secretos `B2_ESCRITURA_ID`, `B2_ESCRITURA_CLAVE`, `B2_ENDPOINT`, `B2_BUCKET`. Crear el entorno `simulacro` con **solo** `B2_LECTURA_ID`, `B2_LECTURA_CLAVE`, `B2_ENDPOINT`, `B2_BUCKET` (sin secretos de R2).
6. En Cloudflare, comprobar que la llave S3 que usa el CI es de «Object Read & Write» limitada a `ddd-research-archive` y no de administración (si no, crear una nueva y sustituirla). Activar la verificación en dos pasos de la cuenta: quien pueda entrar en el panel podrá quitar las reglas de bloqueo.
7. Tras aprobarse el cruce de claves del apartado 3, en Cloudflare → R2 → `ddd-research-archive` → Settings → Bucket lock rules → Add rule: `fuentes/` indefinida; `fuentes-archivadas/` indefinida; `centinela/` con 1 día. (`publicado/` cuando exista.)
8. Avisar «hecho» al Coordinador (sin claves). Los pasos 1 a 6 no tocan datos; el 7 sí actúa sobre el bucket y lo hace el propietario, no el CI.

## 5. Criterio de aceptación de la implementación

1. `orchestracion/copia_b.json` lista el 100 % de los paquetes P10 citados por contratos vigentes (120), las fuentes de `fuentes_r2.json` con huella y lo publicado de `archivo_r2.json`; cada entrada con su sha256 igual al del índice de origen.
2. «Copia B» es solo manual, idempotente, sin ninguna operación de borrado y falla ante la misma clave con otro sha256 (test con una clave sintética).
3. Bloqueo: un test con el objeto `centinela/` comprueba que borrar o pisar da 409, y la lectura de las reglas muestra `fuentes/` y `fuentes-archivadas/` indefinidas (si la API no deja leerlas con la llave de CI, captura firmada del propietario archivada por el Coordinador). Nunca se borra una clave real.
4. Simulacro: informe con 3 territorios restaurados, todos «igual» (paquete = `package_sha256`; publicado = `archivo_r2.json`), ejecutado en un entorno sin llaves de R2.
5. La poda de D-178/D-190 exige un `simulacro_restauracion.json` en verde de menos de 35 días (E-10); sin él, sale con error.

## 6. Objeción (D-216)

El «test que falla si caduca» de E-2 pondría `main` en rojo un día cualquiera sin ningún cambio y empujaría a un simulacro periódico que el propietario no ha pedido. Propongo que la caducidad de 35 días la exija solo la poda y las campañas que borran (criterio 5), no un test general.
