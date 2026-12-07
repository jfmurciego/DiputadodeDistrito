# T-316 · Diseño: fondo de mapa propio servido desde Cloudflare (D-104)

VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ESTADO: propuesta, a la espera de aprobación del propietario (D-216) · ANTERIOR: ninguna (fichero nuevo)

Solo diseño: no cambia código, workflows ni publicación. Comprobado en `main` (b84abad9) que no existe ya: `docs/PLAN.md` solo
tiene la fila T-316 «PENDIENTE (después del 29-11)» y D-104; no hay entrada en `docs/registro/`, ni documento en `docs/`, ni PR abierta
o cerrada que la cumpla (las PR #781 y #815 solo declaran y sirven maplibre; #513 es el visor nacional con teselas OSM).

## 1. Qué pasa hoy
- **V1** (`visor/app.js`), **nacional** (`visor/nacional/nacional.js`) y **Congreso** (`visor/congreso/congreso.js`) piden un mapa de
  fondo raster a `https://tile.openstreetmap.org/{z}/{x}/{y}.png`. OpenStreetMap ve la IP de cada visitante. D-104 lo aceptó y lo
  declara en el pie; `tests/test_visor_sin_terceros.py` fija ese único host (`DINAMICAS_PENDIENTES`).
- **V4 (la versión oficial, D-184) no carga ningún fondo**: `visor/v4/mapa/explorar.js` usa un estilo sin fuentes, solo un color de
  fondo (`styleInit()`: `sources:{}`, capa `background` `#eef3f7`) y `attributionControl:false`. Dibuja únicamente las geometrías
  propias (provincias, distritos, secciones). No toca ningún tercero de mapa.
- V3 es archivo congelado (D-186); V1, nacional y Congreso siguen en el sitio (`p40-publicacion.yml` los copia) pero no son la web.
- La política de OSM sobre uso de sus teselas limita el uso intensivo (ya anotado en `docs/ESTUDIOS/T156_VISOR_USO/INFORME.md` punto 12).
  No se pudo releer su texto oficial desde la nube (host bloqueado, ver §6): no se cita de memoria.

## 2. Por qué cambiarlo
1. Privacidad: el único tercero que aún ve la IP del visitante en los visores es el servidor de teselas (D-104; D-101 ya quitó
   unpkg y la analítica de terceros).
2. Dependencia: el fondo depende de un servicio gratuito ajeno, con política de uso y sin garantía de disponibilidad.
3. Coherencia: Cloudflare ya sirve `datos.` y `media.` (D-199) y R2 aloja los mapas (D-186, D-193).
4. **Matiz importante**: como la V4 no lleva fondo, este cambio solo tiene sentido si (a) se quieren retirar los tres visores antiguos
   con OSM, o (b) el propietario quiere que la V4 gane un fondo de contexto (costa, carreteras, nombres de municipios) que hoy no tiene.
   Si ninguna de las dos es deseada, la opción 0 (§4) es la correcta.

## 3. Qué recibe el propietario
- Opción A/B (fondo propio): ningún visitante contacta con un tercero para pintar el mapa; el pie deja de mencionar a OpenStreetMap
  como servidor del fondo (sigue obligada la atribución «© OpenStreetMap» de los datos); el test de «sin terceros» queda con lista
  vacía; el texto de transparencia (T-315) se simplifica.
- Opción 0: cero trabajo, cero coste; la V4 ya cumple; se retiran (o se dejan declarados) V1, nacional y Congreso.

## 4. Opciones
Costes de R2 tomados de D-191 de este repositorio (el bucket ya excede los 10 GB gratuitos: unos 0,04 USD/mes por los ~2,3 GB de
exceso; la salida de datos de R2 no se cobra). No se pudo releer la tabla oficial de Cloudflare desde la nube: el implementador la
comprobará antes de aprobar (§6).

| Opción | Qué es | Licencia (fichero oficial) | Tamaño (a medir, §5) | Coste | Riesgo |
|---|---|---|---|---|---|
| **0. Sin fondo propio** | Mantener la V4 como está; retirar V1/nacional/Congreso o dejar su excepción declarada (D-104) | n/a | 0 | 0 | La V4 sigue sin contexto cartográfico |
| **A. PMTiles vectorial propio, recorte de España, build Protomaps** | `java -jar ... --area=<recorte>` con el perfil de `protomaps/basemaps` sobre OSM + Natural Earth; un solo `.pmtiles` en R2; estilo MapLibre en tema claro y etiquetas en español | Código BSD-3 («All code is BSD-3»); diseño visual CC0; teselas = «Produced Work» de OSM bajo ODbL: atribución visible «© OpenStreetMap» obligatoria. Fuente: https://raw.githubusercontent.com/protomaps/basemaps/main/README.md y `LICENSE.md` de ese repositorio | decenas a pocos cientos de MB para España a z≤12; se mide | ≈ el exceso de R2 (céntimos/mes); generación puntual, 2-3 h en una máquina modesta según su README | Hay que añadir la librería `pmtiles` (JS) vendorizada con SRI a los visores; peticiones HTTP Range sobre el bucket (CORS) |
| **B. Mismo PMTiles, esquema OpenMapTiles con planetiler** | Generar con `onthegomap/planetiler` (Apache-2.0) el esquema OpenMapTiles desde el PBF de España | Planetiler: Apache-2.0 (https://raw.githubusercontent.com/onthegomap/planetiler/main/LICENSE). OpenMapTiles: código BSD-3, diseño CC-BY 4.0 (exige atribuir «© OpenMapTiles»), datos ODbL (https://raw.githubusercontent.com/openmaptiles/openmaptiles/master/LICENSE.md) | similar a A | similar a A | Una atribución más; estilos ajenos que adaptar |
| **C. Fondo raster prerenderizado (z/x/y en R2)** | Imágenes PNG/WebP por tesela | ODbL de los datos; atribución OSM | Mayor que A por mucho a igual zoom | Muchos objetos (cobro por operación de escritura), sin Worker | Sin etiquetas en español ni estilos; no recomendado |
| **D. Servicio alojado de terceros (OpenFreeMap, MapTiler…)** | Mismo problema que hoy con otro proveedor | No verificada | 0 | 0 o de pago | **Descartada**: no cumple «sin terceros» (D-104) |

**Recomendación:** si el propietario quiere el fondo, la opción **A**: una sola fuente con diseño CC0, un solo fichero, sin servidor
nuevo, y el mismo bucket y el mismo dominio ya contratados. Para V4 se añade como capa por debajo de las geometrías, apagada por
defecto en móvil (D-192: tope de 100 KB en la primera vista). Si el propietario no quiere fondo en la V4, la opción **0**.

## 5. Tamaño y medición
No se afirma ninguna cifra de memoria. El primer paso de la implementación mide, con el guion de la PR de implementación:
1. tamaño del `.pmtiles` de España a z0-12 (y z0-10 como mínimo viable) con el recorte por caja que incluya península, Baleares, Canarias, Ceuta y Melilla;
2. bytes transferidos en una primera vista de V4 y en una vista de provincia (la V4 móvil tiene tope de 100 KB comprimidos, D-192; el fondo no lo entra en la primera vista);
3. peso añadido por la librería `pmtiles` JS (referencia: `maplibre-gl.js` vendorizado pesa hoy 939.369 B sin comprimir y 248.093 B con gzip).
Cota de presupuesto: el fichero cabe en el bucket de mapas sin pasar de los ~0,1 USD/mes del exceso actual de R2 (D-191); si lo supera, se informa antes de subir.

## 6. Lo que no se pudo verificar (honestidad de fuentes)
Desde la nube el proxy bloquea (403) docs.protomaps.com, openstreetmap.org, geofabrik.de, naturalearthdata.com, ign.es/scne.es y
developers.cloudflare.com. Por tanto, **antes de aprobar**: (a) leer la política oficial de teselas de OSM y los términos de Natural
Earth; (b) bajar el PBF de España del origen elegido (Geofabrik u otro) con su sha256 y su licencia ODbL; (c) confirmar el precio actual
de R2 (almacenamiento y operaciones Clase A/B). Una fuente oficial española (IGN/CNIG, CC BY 4.0) queda como alternativa **no verificada**
y no se propone mientras no se lea su licencia.

## 7. Impacto en el visor V4
- Hoy: ninguno; no hay fondo ni petición externa.
- Con A: en `visor/v4/mapa/explorar.js` `styleInit()` pasa de `sources:{}` a una fuente `pmtiles://` propia y capas de fondo bajo las
  geometrías; la atribución «© OpenStreetMap» se muestra (hoy `attributionControl:false`); `visor/v4/mapa/index.html` carga `pmtiles.js`
  con SRI desde el propio sitio; `tests/test_visor_sin_terceros.py` deja `DINAMICAS_PENDIENTES` vacío y un test fija que ninguna URL
  `tile.openstreetmap.org` queda en `visor/`; `.claude/rules/contratos.md` y la nota de transparencia se actualizan.
- Los visores V1, nacional y Congreso se pasan al mismo fondo o se retiran (decisión del propietario); el contador y `RUTAS` del Worker no cambian.
- No toca el motor, las huellas (`huellas.md`), ni la geometría publicada; no requiere ninguna 00. Publicación: con P40, con permiso explícito del propietario.

## 8. Qué pasa si no se hace
La V4 sigue igual (sin fondo, sin terceros). V1, nacional y Congreso siguen mandando la IP a OpenStreetMap, declarado en su pie, sujetos
a la política de uso de OSM; si OSM bloquea o limita el tráfico del dominio, esos tres mapas quedan sin fondo.

## 9. Criterio de aceptación (verificable)
1. En cada visor que se decida mantener, un test de red (Playwright con todas las peticiones registradas) comprueba que, al cargar la
   vista inicial y acercar hasta z10, **todas** las peticiones van a `diputadodedistrito.es` y subdominios propios: ninguna a `*.openstreetmap.org` ni a otro host de mapa.
2. `tests/test_visor_sin_terceros.py` con `DINAMICAS_PENDIENTES` vacío pasa en la CI.
3. El `.pmtiles` publicado tiene sha256 registrado en el índice de R2 (D-186) y su licencia y atribución («© OpenStreetMap» y, si aplica, «Protomaps») visibles en el mapa y en `NOTICE.md`.
4. Tamaño y transferencia medidos (§5) dentro de lo aprobado por el propietario; sin superar el tope de D-192 en la primera vista móvil.
5. Si el propietario elige la opción 0: la fila T-316 del plan se cierra como «DESCARTADA (D-xxx)» y el texto de D-104 pasa a decir que la V4 no usa fondo.

## 10. Decisión que se pide al propietario
(1) ¿Quiere fondo en la V4? (2) ¿Se mantienen V1, nacional y Congreso? Con «no» y «se retiran» → opción 0; con «sí» → opción A, con la
implementación como tarea nueva (medición primero, §5). La objeción técnica del implementador: no hay urgencia si V1/nacional/Congreso se retiran.
