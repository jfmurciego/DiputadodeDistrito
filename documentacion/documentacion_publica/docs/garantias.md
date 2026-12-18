---
title: Qué garantías hay
hide:
  - navigation
---
<!-- VERSIÓN: 1.0.1 · FECHA: 2026-12-18 · CAMBIOS: punto 2: los votos del Ministerio del Interior son solo los de 2023; los de 2011 a 2019 vienen de una fuente de terceros contrastada con el BOE (M-A5-10; texto a revisar por el propietario). 1.0.0 (2026-12-12): página nueva en lenguaje llano; aprobada por el propietario el 2026-12-12. Solo afirma lo que ya dicen metodo.md, datos-abiertos.md y el README. · ANTERIOR: archivo/legacy/documentacion_publica/docs/garantias_v1.0.0_20261218.md -->

# Qué garantías hay

Esta página responde, sin tecnicismos, a una pregunta: **¿por qué te puedes fiar de este mapa?** La respuesta no es «porque lo decimos nosotros», sino «porque puedes comprobarlo tú». Si quieres ver cómo se dibuja paso a paso, lee antes [Cómo se hace este mapa](metodo.html).

## 1. Los distritos se dibujan sin mirar los votos

El mapa se hace primero y los votos se suman después. El dibujo **nunca depende de los resultados electorales**: el programa no sabe qué partido gana dónde cuando traza las fronteras. Por eso nadie puede acusarnos de haber dibujado un distrito para favorecer a un partido.

## 2. Los datos son oficiales y de fuente conocida

Población del INE y escaños del BOE. Los votos de 2023 son del Ministerio del Interior; los de 2011 a 2019 vienen de una fuente de terceros (el Observatorio Electoral de las Naciones) y se contrastan con los resultados oficiales del BOE, no con Interior. Ninguna cifra oficial se escribe de memoria ni se estima a ojo: cada una sale de un fichero que indica de dónde viene y lleva su huella digital.

## 3. Las reglas están escritas antes de dibujar

Para todos los territorios valen las mismas reglas, públicas y fijas:

- poblaciones parecidas entre distritos;
- municipios enteros siempre que se pueda;
- cada distrito, de una sola pieza.

El criterio para elegir el mejor de los mapas candidatos también se fija de antemano. No se retoca un mapa «a mano» cuando el resultado no gusta.

## 4. No hay semilla elegida a mano

Los programas que dibujan mapas usan números al azar. Aquí ese número no lo elige nadie: se deriva de los propios datos. Quien repita el proceso con las mismas entradas debe obtener el mismo resultado.

## 5. Cada distrito se comprueba uno por uno

Antes de publicar se verifica que cada distrito sea de una sola pieza, que su población esté dentro de lo permitido y que respete los municipios. **Si un mapa incumple las reglas, no se publica.**

## 6. Cada fichero lleva una huella digital

Cada fichero publicado (distritos, ganadores, fichas) lleva un código, su huella, anotado en un índice (`INDEX.json`). Si alguien cambia aunque sea una coma, la huella deja de coincidir. Puedes comprobarlo con la herramienta `sha256sum`, que viene en la mayoría de ordenadores.

## 7. Todo es público y se puede revisar

El código está en GitHub, los datos se pueden descargar y los datos abiertos se publican con licencia CC BY 4.0. Cualquiera puede leer lo que hace el programa, discrepar y proponer cambios.

## 8. Si falta un dato, se dice

El visor no rellena un hueco con datos de otro año ni con ejemplos inventados. Si algo no está, lo indica.

## Lo que no garantizamos

Ser honestos también es una garantía:

- **No es un óptimo demostrado.** El mapa publicado es el mejor de un conjunto finito de candidatos según un criterio fijo, no «el mejor mapa posible».
- **Es una simulación.** Con otro sistema de voto, la gente quizá habría votado de otra manera.
- **Otras decisiones legítimas darían otros mapas.** Por ejemplo, cuántos distritos tiene cada provincia o cuánta diferencia de población se admite. Estas decisiones están declaradas y se pueden discutir.
- **No tiene valor oficial.** Es un estudio de investigación, no una propuesta de ningún organismo.

## Preguntas habituales

**¿Quién decide dónde van las fronteras?** Unas reglas fijas aplicadas por un programa, no una persona. Las reglas, sí, las decidimos nosotros, y están a la vista.

**¿Puedo repetirlo yo?** El código y los datos son públicos, y el proceso está pensado para dar el mismo resultado con las mismas entradas. Repetirlo exige conocimientos técnicos.

**¿Y si encuentro un error?** Escríbenos o abre una incidencia en [GitHub](https://github.com/jfmurciego/DiputadodeDistrito). Un error corregido se anota en el registro de cambios.
