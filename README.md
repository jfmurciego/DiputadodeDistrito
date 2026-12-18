# Diputado de Distrito

[![DOI de concepto](https://zenodo.org/badge/DOI/10.5281/zenodo.24093967.svg)](https://doi.org/10.5281/zenodo.24093967)

**¿Y si cada diputado respondiera ante una zona concreta y no ante una lista de partido?** Diputado de Distrito dibuja, con datos oficiales y de forma que cualquiera pueda comprobarla, una España dividida en distritos de un solo diputado, y muestra qué habría pasado con los votos reales de unas elecciones ya celebradas.

Es un estudio de investigación. **Los mapas no tienen valor oficial** y no son una propuesta de ningún organismo.

## Qué hay en cada carpeta

- archivo — versiones antiguas y documentos históricos; no hace falta para usar el proyecto.
- datos — los datos de entrada y los resultados: censo, votos y mapas.
- documentacion — explicación del método, decisiones y guías.
- motor — el programa que dibuja los distritos y cuenta los votos.
- operacion — lo necesario para ejecutar el programa en los servidores.
- pruebas — las comprobaciones automáticas que garantizan que todo funciona.
- web — el visor: la página donde se ven los mapas.
- .github y .claude — configuración técnica que GitHub y el asistente exigen en la raíz; no hace falta abrirlas.

En la raíz quedan además `README.md`, `LICENSE`, `CITATION.cff` y el `CLAUDE.md` de las sesiones de trabajo.

## Qué es

Hoy, en las elecciones al Congreso, cada provincia elige varios diputados a la vez y los escaños se reparten entre las listas de los partidos. Votas a una lista, no a una persona.

Este proyecto parte de otra idea: dividir cada provincia en **distritos** y que cada distrito elija **a una sola persona**. Para que la idea se pueda examinar, el proyecto hace tres cosas:

1. **Dibuja los distritos** de toda España a partir de las zonas pequeñas del censo (las secciones censales del INE), con reglas fijas y públicas.
2. **Cuenta los votos reales** de las elecciones generales de 2023 dentro de esos distritos, sin inventar ninguno.
3. **Lo publica todo** —mapas, datos y código— para que cualquiera pueda revisarlo, repetirlo o discrepar.

Un principio ordena el trabajo: **el dibujo de los distritos nunca depende de los resultados electorales.** Los votos se incorporan después, sobre un mapa que ya estaba hecho.

## Para quién es

- **Ciudadanía curiosa**: quien quiera ver cómo quedaría su provincia y quién habría ganado en su distrito. Basta con abrir el visor.
- **Periodismo y docencia**: mapas y cifras con procedencia y huella digital, para citarlos con garantías.
- **Investigación en ciencia política, geografía y ciencia de datos**: el método, las fuentes y los datos abiertos para comprobarlo o contrastarlo.
- **Quien quiera auditar el trabajo**: el código se puede leer y ejecutar para investigar y comprobar (ver «Licencia»).

## Cómo leer el visor

El visor es la web del proyecto. Tiene tres partes:

- **Comprender**: qué cambia con un diputado de distrito, con el ejemplo de Huesca y lo que este mapa no es.
- **Explorar**: el mapa de España. Eliges el ámbito (toda España o una comunidad), el sistema (el actual, proporcional, o el de distritos) y la capa que quieres ver. Pulsas una provincia para entrar en sus distritos y un distrito para ver su población, sus votos y quién gana. Hay un buscador de territorios y una tabla equivalente al mapa, pensada para quien navega con teclado.
- **Metodología**: cómo se hace este mapa, explicado con sencillez.

Qué muestra cada capa:

- **Situación actual**: los 350 diputados del Congreso de 2023, un punto por diputado, sobre cada provincia, coloreada por su partido más votado.
- **Población** y **desviación de población**: cuánta gente vive en cada distrito y cuánto se aleja de la media. Un buen mapa mantiene las poblaciones parecidas.
- **Doble vuelta**: el bloque que gana en cada distrito. Si nadie supera la mitad de los votos, pasan los dos más votados y los votos de los demás se suman al finalista de su bloque (Izquierdas, Nacionalistas o Derecha nacional). Se puede elegir entre «Tres bloques», «Dos bloques», «Sin coaliciones» y «Mayoría simple en el distrito».

Tres cosas conviene tener presentes al mirar:

- **Es una simulación.** Usa los votos de unas elecciones celebradas con el sistema actual; con otro sistema, la gente quizá habría votado de otra manera.
- **El color de una sección es el de su distrito**, no el resultado de esa sección.
- **Si falta un dato, el visor lo dice.** No se rellena con datos de otro año ni con ejemplos inventados.

## El método, sin tecnicismos

1. **Se parte de datos oficiales**: cuánta gente vive en cada zona pequeña del mapa (padrón del INE) y qué zonas son vecinas.
2. **Se reparten los distritos por provincia** según su población, con tres reglas: poblaciones parecidas, municipios enteros siempre que se pueda y cada distrito de una sola pieza.
3. **Se dibujan muchas versiones** con las mismas reglas y se elige la mejor según un criterio fijo, escrito de antemano. El mapa vigente compite también con las demás.
4. **Se comprueba cada distrito** uno por uno. Si un mapa incumple las reglas, no se publica.
5. **Se suman los votos reales** de cada mesa electoral al distrito al que pertenece.

Las versiones que se dibujan al azar (las cadenas) usan semillas derivadas de los propios datos y del código oficial del territorio; la versión de partida (el canónico) usa una semilla fija, la 12345, escrita en el fichero de configuración de cada territorio. Las dos son deterministas: quien repita el proceso con las mismas entradas obtiene el mismo resultado. El ganador es el mejor de un conjunto finito de candidatos, no un óptimo demostrado.

La explicación completa, con el ejemplo de Huesca, está en la página «Cómo se hace este mapa» de la documentación (`documentacion/documentacion_publica/`).

## Fuentes

Solo se usan datos oficiales y públicos. Ninguna cifra oficial se escribe de memoria: cada una sale de un fichero con su fuente y su huella digital (sha256).

- **Instituto Nacional de Estadística (INE)**: secciones censales, seccionado y padrón.
- **Ministerio del Interior (Infoelectoral)**: resultados electorales de 2023, mesa a mesa. Los de 2011 a 2019 vienen de una fuente de terceros (Observatorio Electoral de las Naciones) y se contrastan con el BOE, no con Interior.
- **Boletín Oficial del Estado (BOE)**: escaños y normativa electoral.

El catálogo de fuentes está en `datos/fuentes/` y cada territorio guarda la huella de las entradas que usó. Las fuentes oficiales conservan sus propias condiciones de reutilización.

## Datos abiertos

Por cada provincia se publican los distritos en GeoJSON, el ganador de cada distrito en las generales de 2023 en CSV y una ficha de cada distrito. Cada fichero lleva su huella digital en `INDEX.json`: si alguien cambia aunque sea una coma, la huella deja de coincidir. Se comprueba con `sha256sum`.

## Licencia

- **Código**: [GNU AGPL-3.0-only](https://www.gnu.org/licenses/agpl-3.0.html) (`LICENSE`), desde el 11-12-2026. Se puede leer, ejecutar, modificar y redistribuir; quien ofrezca una versión modificada como servicio debe publicar su código bajo la misma licencia. **Licencia comercial** aparte, para quien no quiera cumplir la AGPL: términos bajo consulta en diputadodedistrito.w3oan@passmail.com. Del 28-11 al 11-12-2026 rigió PolyForm Strict 1.0.0, del 14 al 28-11 una licencia propia, y lo publicado antes bajo Apache-2.0 conserva esa licencia para quien lo recibió. Avisos de terceros y demás detalles: `documentacion/AVISOS_LICENCIA.md`.
- **Datos abiertos**: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es). Se pueden copiar, redistribuir y adaptar, también con fines comerciales, citando «Diputado de Distrito» y la ejecución de procedencia que figura en `INDEX.json`.
- **Fuentes oficiales**: cada una conserva su propia licencia.

## Cómo citar

Proyecto: Jesus Murciego (Independent researcher). *Diputado de Distrito: motor reproducible de distritos uninominales*. <https://github.com/jfmurciego/DiputadodeDistrito>. La versión citable y los metadatos están en `CITATION.cff`.

Mapas: los mapas se publican como una serie de versiones en Zenodo. El DOI de la serie es [10.5281/zenodo.24093967](https://doi.org/10.5281/zenodo.24093967) y lleva siempre a la última versión; no es la cita del proyecto entero. Para citar un mapa concreto usa el DOI de su versión: la última, la 1.1.0, es [10.5281/zenodo.24983393](https://doi.org/10.5281/zenodo.24983393); la primera, el mapa de Huesca, es [10.5281/zenodo.24093968](https://doi.org/10.5281/zenodo.24093968).

<!--
README rev. 5.0.0-r9 (M-A5-10, revisión R4: «Fuentes» ya no atribuye a Interior los votos de 2011 a 2019, de una fuente de terceros contrastada con el BOE; r8: M-A3-19, auditoría del 18-12: la frase de la semilla distingue las cadenas, con semilla derivada, del canónico, con semilla fija 12345; r7: D-301: la licencia del código es AGPL-3.0-only más licencia comercial bajo consulta; r6: T-767 DOI de la serie corregido y DOI de la versión 1.1.0, T-765 guía de carpetas en lenguaje claro)
**README rev. 5.0.0-r9**
Anterior: archivo/legacy/docs/README_v5.0.0-r8.md
-->
