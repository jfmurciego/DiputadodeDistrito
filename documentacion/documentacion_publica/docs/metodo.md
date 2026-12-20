---
title: Cómo se hace este mapa
hide:
  - navigation
---
<!-- VERSIÓN: 2.2.0 · FECHA: 2026-12-20 · M-A6-02: el capítulo 6 dice que el suelo de población tiene excepciones expresas y remite a «Qué garantías hay», donde se listan (texto a revisar por el propietario). ANTERIOR: archivo/legacy/documentacion_publica/docs/metodo_v2.1.2_20261220.md. 2.1.2 · 2026-12-18 · M-A5-10 (revisión R4): «Los votos» ya no atribuye a Interior los de todas las elecciones: los de 2023 son de Interior; los de 2011 a 2019 vienen de una fuente de terceros que se contrasta con el BOE (como en «Qué garantías hay»). ANTERIOR: archivo/legacy/documentacion_publica/docs/metodo_v2.1.1_20261218.md. 2.1.1 · 2026-12-18 · M-A5-07: la doble vuelta dice cómo se cuenta la mitad (votos a candidaturas), qué pasa con un partido sin bloque (se abstiene) y cómo se desempata (orden alfabético). ANTERIOR: archivo/legacy/documentacion_publica/docs/metodo_v2.1.0_20261218.md. 2.1.0 · 2026-12-12 · T-xx: frases más cortas, ejemplos cotidianos, enlace a «Qué garantías hay» y bloque «Derecha nacional» (antes «Patriotas», como en el visor). ANTERIOR: archivo/legacy/documentacion_publica/docs/metodo_v2.0.3_20261211.md. 2.0.3 · 2026-12-11 · D-301: la licencia del código es AGPL-3.0-only más licencia comercial. ANTERIOR: archivo/legacy/documentacion_publica/docs/metodo_v2.0.2_20261211.md. 2.0.2 · 2026-11-28 · T-557 (D-218): PolyForm Strict 1.0.0. 2.0.1 · 2026-11-26 · T-463: solo afirmaciones ciertas hoy (sin «miles de mapas alternativos», sin «repetirlo»). 2.0.0 · 2026-11-19 · T-423: reescrita para el público general (decisión del propietario): capítulos en español llano,
     sin jerga ni códigos internos. Ejemplo de Huesca: cifras de datos/abiertos/INDEX.json (nac22) y web/visor/v2/datos/provincias.json.
     ANTERIOR: archivo/legacy/documentacion_publica/docs/metodo_pre_t463_20261126.md -->

# Cómo se hace este mapa

Esta página cuenta, paso a paso y sin tecnicismos, cómo se dibujan los distritos de Diputado de Distrito y cómo se cuentan los votos en ellos. El ejemplo es la provincia de Huesca. Si lo que buscas es saber por qué fiarte del resultado, ve a [Qué garantías hay](garantias.html).

## 1. Qué es un diputado de distrito

Hoy, en las elecciones al Congreso, cada provincia elige varios diputados a la vez. Los escaños se reparten entre las listas de los partidos. Votas a una lista, no a una persona.

Con un **diputado de distrito**, cada provincia se divide en trozos más pequeños, los distritos. Cada distrito elige **a una sola persona**. Así sabes quién es tu representante y a quién pedir cuentas.

Este proyecto dibuja esos distritos para toda España, con datos oficiales. Después muestra qué habría pasado con los votos reales de unas elecciones ya celebradas. Es un estudio: **no tiene valor oficial**.

## 2. De dónde salen los datos

Solo usamos datos oficiales y públicos:

- **Cuánta gente vive en cada sitio**: el padrón del Instituto Nacional de Estadística (INE).
- **El mapa en trozos pequeños**: las secciones censales del INE. Una sección censal es una zona pequeña, de unos cientos a unos pocos miles de habitantes. Es la misma unidad con la que se organizan las mesas electorales.
- **Los votos**: los de 2023, los resultados oficiales del Ministerio del Interior, mesa a mesa; los de 2011 a 2019, los de una fuente de terceros (el Observatorio Electoral de las Naciones), que se contrastan con los resultados oficiales del BOE, no con Interior.
- **Los escaños de hoy**: los que publica el Boletín Oficial del Estado (BOE).

¿Por qué solo datos oficiales? Porque así cualquiera puede comprobar de dónde sale cada cifra. Nada se estima a ojo ni se copia de memoria.

## 3. Cuánta gente vive en cada trozo

Lo primero es saber cuántas personas viven en cada sección censal. El padrón del INE da ese dato.

Huesca tiene 286 secciones censales repartidas en 202 municipios. Algunas están en la ciudad de Huesca y son pequeñas en superficie. Otras abarcan varios pueblos del Pirineo.

## 4. Qué trozos se tocan entre sí

Un distrito tiene que ser una sola pieza. No puede tener un trozo aquí y otro a 50 kilómetros, sin nada que los una.

Por eso, antes de dibujar, se apunta qué secciones son vecinas, es decir, cuáles comparten frontera. Con esa lista se asegura después que cada distrito sea de una pieza.

## 5. Cómo se dibujan los distritos

Cada provincia recibe un número de distritos según su población. En toda España salen **407 distritos**. Huesca, que hoy elige 3 diputados, tendría 2 distritos.

Para dibujarlos se siguen tres reglas:

1. **Población parecida.** Todos los distritos deben tener una población similar, para que cada voto pese más o menos lo mismo.
2. **Municipios enteros siempre que se pueda.** Un pueblo no se parte entre dos distritos. Solo se reparte un municipio si es demasiado grande para caber en un distrito, o si no hay otra forma de igualar las poblaciones.
3. **Piezas unidas.** Cada distrito es un territorio continuo.

En Huesca salen dos distritos: uno de 106.342 habitantes con 74 municipios y otro de 120.536 habitantes con 128 municipios. Ningún municipio queda partido.

## 6. Cómo se mejoran y se comprueban

El primer dibujo casi nunca es el mejor. El ordenador lo va retocando: pasa secciones de un distrito a su vecino para que las poblaciones se parezcan más, sin romper ninguna regla.

Cada mapa compite con una docena de candidatos hechos con las mismas reglas. Se publica el mejor según un criterio fijo y público.

Al final se comprueba cada distrito, uno por uno: que sea de una sola pieza, que su población esté dentro de lo permitido y que respete los municipios. Si algo falla, el mapa no se publica.

El suelo de población (el mínimo de habitantes por distrito) tiene algunas excepciones expresas, decididas y fechadas. Están todas listadas en [Qué garantías hay](garantias.html).

## 7. Cómo se cuentan los votos en cada distrito

Con el mapa ya dibujado, se suman los votos reales de cada mesa electoral al distrito al que pertenece. Así se sabe cuántos votos tuvo cada partido en cada distrito.

El mapa muestra dos formas de elegir al diputado:

- **Mayoría simple en el distrito.** Gana quien tiene más votos, aunque no llegue a la mitad. No es el sistema actual, en el que los escaños se reparten de forma proporcional por listas provinciales.
- **Doble vuelta.** Si nadie supera la mitad de los votos, pasan a una segunda vuelta los dos más votados. Los votos de los demás se suman al finalista de su mismo bloque (Izquierdas, Nacionalistas o Derecha nacional). Si su bloque no tiene finalista, esos votos no cuentan en la segunda vuelta.

La doble vuelta se puede ver con tres reglas:

- **Tres bloques**: cada bloque va unido desde el principio.
- **Dos bloques**: solo Izquierdas y Derecha nacional van unidos.
- **Sin coaliciones**: cada partido va por su cuenta.

En la doble vuelta, la mitad se cuenta sobre los votos a candidaturas: los votos en blanco y los nulos no entran. Un partido que no está en ningún bloque se abstiene: sus votos no pasan a ninguno de los dos finalistas. Si hay un empate, gana la candidatura que va antes por orden alfabético del nombre con que figura en los datos; es una regla fija, no un sorteo, y el distrito queda anotado como empate.

No se inventan porcentajes de trasvase de votos: solo se suman votos reales.

## 8. Cómo puedes comprobarlo tú

Todo está publicado:

- Los distritos de cada provincia y sus resultados se pueden descargar.
- Cada fichero lleva una **huella digital**: un código que demuestra que el fichero no ha cambiado desde que se publicó. Si alguien lo modifica, aunque sea una coma, la huella deja de coincidir.
- El código del programa que dibuja los distritos se puede leer en GitHub. Se puede ejecutar, copiar y modificar según su licencia (AGPL-3.0-only). Para un uso que no quiera cumplirla existe una licencia comercial, bajo consulta con el autor.

## 9. Límites: lo que este mapa no dice

- **Es una simulación.** Usa los votos de unas elecciones celebradas con el sistema actual. Con distritos de un solo diputado, la gente quizá habría votado de otra manera.
- **La doble vuelta es una hipótesis.** Supone que quien vota a un partido apoyaría al finalista de su bloque. En la realidad, cada persona decide.
- **Las secciones no tienen resultado propio en el mapa.** Cuando el mapa colorea una sección, usa el color de su distrito. No es el resultado de esa sección.
- **La población cambia.** Los distritos se dibujan con el padrón de un año concreto y habría que actualizarlos.
- **No es una propuesta oficial** ni sustituye a los resultados oficiales de ninguna elección.
