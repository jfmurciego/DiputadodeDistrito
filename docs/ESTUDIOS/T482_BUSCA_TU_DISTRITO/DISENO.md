# T-482 · Diseño de «Busca tu distrito» por calle (2026-11-29)

VERSIÓN: 1.0.0 · ESTADO: propuesta, a la espera del propietario · Solo diseño (D-214): no hay prueba de concepto del visor.
Lo único ejecutado es una medición de solo lectura (`medir_callejero.py`, en esta carpeta) sobre datos oficiales del INE.

## 1. Criterios (D-216)

- **Qué pasa hoy.** El visor deja buscar provincia o comunidad (`#search`), no la calle de una persona. Para saber su distrito tiene que
  localizar su casa en el mapa a ojo.
- **Por qué.** La respuesta a «¿en qué distrito vivo?» es lo que mueve a compartir el mapa (auditoría 25-11, bloque I).
- **Qué recibe.** Municipio → (calle → número) → «tu distrito es el 7 de Madrid» y el botón que abre ese distrito con el enlace de T-536.
  La dirección no sale del navegador. Sin servicios de terceros.
- **Qué pasa si no.** El mapa sigue siendo para quien ya sabe moverse por él.
- **Criterio de aceptación** (verificable, detalle en §6): (1) el índice responde igual que una lectura independiente del fichero del INE
  en **todos** los tramos, no en una muestra; (2) peso: la carga inicial del mapa no sube (test de T-537 en verde) y cada fichero de calles
  ≤ 120 KB comprimidos; (3) ninguna petición de red lleva la calle ni el número (prueba en navegador); (4) el resultado abre
  `?t=…&d=…&regla=…` de T-536; (5) los casos sin respuesta única se dicen, no se adivinan.

**Objeción (D-216, una línea).** El «99 % en una muestra de 1.000 tramos» de la ficha mide coherencia con el propio fichero, no verdad:
propongo comprobar todos los tramos y dejar la verdad externa (direcciones reales) como punto abierto (§7).

## 2. Fuentes: licencia, huella y qué se alcanza desde la nube

| Fuente | Estado | Datos |
|---|---|---|
| INE · Callejero del Censo Electoral, 30-06-2023 | **Alcanzada** (`www.ine.es`) | `https://www.ine.es/prodyser/callejero/caj_esp/caj_esp_072023.zip`, 42.701.280 B, sha256 `1f17e473ae5b0e16f8c4eb8ed3205a1a5cebde1d9cacf00d4efccae118c5bda3` |
| INE · Callejero, 30-06-2026 | **Alcanzada** | `…/caj_esp_072026.zip`, 49.804.674 B, sha256 `b2e4522a8870558f7300a44b4575ec32b45d2c19f60b8324dd5c951609a3cac6` (también 01-2022 … 01-2026: HEAD 200) |
| INE · diseño de registro | **Alcanzada** | `https://www.ine.es/prodyser/callejero/dis_registro.pdf`, 87.504 B, sha256 `cb48fcabf559712915151cc8a26c35f467918a8c2267ff593ea2850b43492ab9` (documenta VIAS y PSEU; el de TRAM se tomó del decodificador de F10 y se comprobó contra las líneas reales de 2023 y 2026) |
| IGN CartoCiudad, CNIG, Catastro, Nominatim (OSM), Overpass, datos.gob.es | **No alcanzadas** desde la nube (el proxy rechaza el host) | No se leyó su licencia ni sus condiciones: no se evalúan |

- `ine.es` sin «www» también se rechaza desde la nube; las URL de F10 (`ine.es/prodyser/…`) hay que escribirlas con `www.`.
- **Licencia: pendiente de confirmar.** El pie de la página del callejero enlaza `creativecommons.org/licenses/by/4.0`, pero no se pudo leer el
  texto de reutilización del INE. Antes de publicar hay que confirmarlo; la atribución prevista es «Fuente: INE, Callejero del Censo Electoral,
  30-06-2023».
- El ZIP de 2023 es nacional: cinco ficheros ASCII, el de tramos de 412 MB sin comprimir. Se baja solo al construir (runner), no se sirve.

## 3. Qué dicen los datos (medido; `medir_callejero.py` sobre 07-2023 y las composiciones sección→distrito de las 52 provincias, 407 distritos)

| Cifra | Valor |
|---|---|
| Registros de tramo / vías con tramos / municipios con vías | 1.499.111 / 748.259 / 8.108 |
| Registros de tramo sin código de vía (pseudovías: urbanizaciones, diseminados) | 68.356 (4,6 %) |
| Secciones del callejero / de la composición / de la composición ausentes del callejero | 36.107 / 36.462 / 401 (1,1 %) |
| Vías en más de una sección / en más de un **distrito** | 63.363 (8,5 %) / **5.808 (0,78 %)** |
| Vías sin ningún distrito conocido | 1.040 (0,14 %) |
| Pares de tramos de la misma vía y paridad con rangos que se pisan y secciones distintas | 9.057 |
| Municipios / municipios que caen **enteros en un distrito** | 8.131 / **8.084 (99,4 %)**, con el 64,3 % de la población |
| Municipios repartidos entre varios distritos | **47**, con el 35,7 % de la población y 84.902 vías |
| Códigos postales / con un solo distrito / con varios | 10.842 / 9.876 (91,1 %) / 963 (8,9 %) (3 sin sección conocida) |
| Índice completo, gzip | 6,74 MB (provincia mayor: Barcelona, 513 KB; municipio mayor: 109 KB; mediana 491 B) |
| **Índice solo de los 47 municipios repartidos, gzip** | **1,02 MB en total; mayor 109 KB** |

Dos hallazgos mandan en el diseño:

1. **La calle solo hace falta en 47 municipios.** En los otros 8.084 basta el municipio. En los 47, el 99,2 % de las vías se contesta solo con el
   nombre; el número solo se pide en las 5.808 que cruzan distritos.
2. **La época del callejero debe ser la del mapa.** Con el callejero de 07-2026 contra las composiciones de 2023, las vías sin distrito pasan de
   1.040 a 10.010 (1,3 %) y 488 secciones del callejero no existen en la composición. Un mapa nuevo (seccionado 2025/2026) exige el callejero
   de su época; las tablas `equivalencia_seccionado_*` solo valen para secciones 1:1 o contenidas (las partidas son ambiguas).

Aviso sobre la unión sección→distrito: `datos/composicion/congreso_*.csv` **no coincide** con lo publicado en `datos_abiertos/INDEX.json`:
solo 11 de 52 provincias tienen las mismas poblaciones por distrito y en ninguna coincide la numeración (la composición lleva el `district_id`
interno; lo publicado, 1..K). Las cifras de arriba son válidas para dimensionar, pero **el índice real se construye del M06 del mismo run
que se publica**, con la validación de `composicion_m06.validar` (nº de distritos y población por distrito) y la renumeración 1..K de la publicación.

## 4. Opciones

| | A · Tramos del INE, en el navegador (**recomendada**) | B · Geocodificador + punto en polígono | C · Solo municipio y código postal |
|---|---|---|---|
| Privacidad | La calle no sale del navegador | La dirección va a un tercero | Igual que A |
| Terceros / licencia | Ninguno; INE (confirmar texto) | Sí; licencias y límites sin leer, hosts inalcanzables desde la nube | Ninguno |
| Cobertura | Calle y número, también pseudovías | Depende del geocodificador | 64,3 % de la población por municipio; CP: 91 % sin ambigüedad |
| Coste | Un constructor + un buscador perezoso | Servicio externo, cuotas | El más barato |
| Peso | ~1 MB en 47 ficheros, a demanda | — | Lista de municipios, ~100 KB (estimación) |

Recomendación: A en dos entregas dentro de la misma tarea: primero municipio y código postal (cubre ya el 64 % de la población sin ningún fichero
de calles); después calle y número para los 47 municipios. B no se recomienda por privacidad y porque no se pudo evaluar.

## 5. Diseño de A

**Construcción** (en la publicación P40, con el run publicado; no a mano): `herramientas/construir_indice_calles.py` (nuevo) lee el ZIP del INE de la
época del mapa (huella en el manifiesto), la composición del M06 vigente y emite, por territorio:
- `calles/municipios.json`: `{cod5, nombre, distrito | null}` de los 8.131 municipios; `null` = repartido, hay fichero de calles. Los nombres, en
  español (regla del propietario): del catálogo del visor, no del callejero del INE, que trae formas cooficiales.
- `calles/<cod5>.json` solo para los municipios repartidos: vías `[tipo, nombre, distrito]` si cruzan un solo distrito o
  `[tipo, nombre, [[paridad, desde, hasta, distrito]…]]` si cruzan varios. Pseudovías (fichero PSEU) como vías sin número. Nombres sin acentos ni
  mayúsculas para comparar; el INE publica en latin-1.
- `calles/codigos_postales.json`: CP → distritos (uno o varios).
- Un manifiesto con el sha256 del ZIP del INE, de cada fichero y la época del callejero; el visor comprueba cada sha256 como ya hace con los datos.

**Navegador.** Un `buscar.js` que se carga al enfocar el cuadro (no se enlaza en `index.html`, así que no cuenta en la carga inicial). Flujo: elegir
municipio (lista, ya con distrito si no está repartido) → si está repartido, pedir `<cod5>.json` → vía (comparación sin acentos ni tipo) → número solo si
la vía cruza distritos → resultado: «Distrito N de <provincia>» con el botón que fija `?t=nacNN&d=N&regla=…` y reutiliza `abrirEnlace()` de T-536. La
dirección **nunca** va en la URL. El único dato que ve el servidor es el municipio cuyo fichero se pide (igual que ya revela elegir una provincia);
se dice en el texto de ayuda.

**Peso (T-537).** La carga inicial mide hoy 465.737 B y el techo es 470.000 B: caben ~4 KB. Solo entran en `explorar.js` el cuadro y el gancho que carga
`buscar.js` (<1 KB comprimido, a medir). `buscar.js` y los datos van fuera de la carga inicial, y el techo no los ve: por eso se añade en la misma PR un
segundo techo (`buscar.js` ≤ 8 KB comprimidos; cada fichero de calles ≤ 120 KB; `municipios.json` ≤ 120 KB, estimación a medir) para que no
crezcan sin que lo note ninguna prueba. El techo de la carga inicial no se sube (D-192).

**Casos que se dicen, no se adivinan.** Número fuera de los tramos; vía sin número (0000S) en varios distritos; calificadores (bis, duplicado);
vía o sección ausente del callejero (1,1 % de secciones, 0,14 % de vías): «no consta en el callejero del INE de 30-06-2023»; código postal con
varios distritos (8,9 %): se listan todos, sin ponderar. Texto fijo: el distrito es el del mapa 2023, no el de una circunscripción real.

## 6. Aceptación verificable

1. **Fidelidad.** Un test lee el ZIP con un lector independiente (otro código; no comparte analizador con el constructor) y compara, para **cada**
   tramo (≈1,5 M) y cada municipio, distrito del índice = distrito esperado. Tolerancia: 0.
2. **Cobertura publicada.** El constructor imprime y guarda: vías con distrito único, que piden número, sin distrito (hoy 0,14 %); falla si las sin
   distrito superan el 0,5 % o si la validación de población por distrito contra lo publicado no es exacta.
3. **Peso.** Los techos del §5; `tests/test_visor_v4_peso.py` en verde sin cambiar su constante.
4. **Privacidad.** Prueba en navegador (Playwright, como las del visor): al buscar «Calle X, 12» en Madrid, ninguna petición contiene «calle», el nombre ni
   el número; solo GET de ficheros estáticos por código de municipio.
5. **Enlace.** El resultado deja `?t=nacNN&d=N&regla=…` y el enlace abre el mismo distrito (prueba de T-536 reutilizada).
6. **Ejemplos fijos** (valor esperado de fuente independiente, no recalculado): 20 direcciones con distrito conocido por el seccionado oficial,
   a elegir en la implementación con su fuente anotada.

## 7. Abierto y riesgos

- **Verdad externa:** no hay desde la nube una fuente independiente de dirección→sección (el geocodificador no es alcanzable). Opciones: comprobarla desde un runner
  (por probar) o con 50-100 direcciones reales a mano. Hasta entonces, la afirmación pública es «según el callejero del censo electoral del INE».
- **Licencia del INE:** confirmar el texto de reutilización antes de publicar (§2).
- **Unión sección→distrito:** depende de reconstruirla del run publicado (§3, aviso); si la regeneración del 29-11 cambia distritos, el índice se regenera con ella.
- **Pseudovías:** 4,6 % de los registros de tramo no tienen código de vía; se resuelven por el fichero PSEU y su cobertura se mide en la implementación.
- **Orden de escritores en `explorar.js`:** T-482 va tras T-486 y T-485 y antes de T-483 (D-214); el cambio en `explorar.js` es mínimo.
- **Tamaños estimados no medidos:** `municipios.json` (~100 KB), compresión Brotli (gzip es el límite superior: el módulo no estaba instalado).

## 8. Efectos

Solo documentación y un script de medición de solo lectura. No toca el visor, el motor, las huellas ni lo publicado; no hace falta 00. La implementación
(constructor, `buscar.js`, tests y los techos) es una tarea aparte que pide el criterio de aceptación de §1 al propietario y, por tocar la publicación
(P40) y `explorar.js`, el turno del planificador.
