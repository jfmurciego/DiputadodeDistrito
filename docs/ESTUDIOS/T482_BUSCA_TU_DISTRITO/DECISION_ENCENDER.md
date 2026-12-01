# «Busca tu distrito»: ¿lo encendemos? (T-602, 01-12-2026)

VERSIÓN: 1.0.0 · FECHA: 2026-12-01 · ESTADO: a la espera del propietario · ANTERIOR: ninguna (fichero nuevo)

Para el propietario. Una página. Hoy el buscador está construido y apagado; no se enciende nada con este documento.

## 1. Qué permite la licencia del INE

Releído hoy en la web del INE (la red lo permite). Aviso legal: `https://www.ine.es/ss/Satellite?L=es_ES&c=Page&cid=1254735849170&p=1254735849170&pagename=MetodologiaYEstandares%2FINELayout`, apartado «Reutilización de la información contenida en este sitio web». El texto coincide con el acreditado el 30-11:

> «El INE solo autoriza la reutilización de aquélla cuya fuente original sea el propio INE. Esta reutilización podrá tener objeto comercial o no comercial […]: Se prohíbe expresamente desnaturalizar el sentido de la información. Debe citarse la fuente […]: *Elaboración propia con datos extraídos del sitio web del INE: www.ine.es* en caso de que se realice tratamiento de los datos. Debe mencionarse la fecha de la última actualización […]. No se podrá indicar, insinuar o sugerir que el INE participa, patrocina o apoya la reutilización.»

En llano: podemos usar y redistribuir el callejero, también con fin comercial, si citamos al INE con esa frase y la fecha (30-06-2023), no cambiamos el sentido y no decimos que el INE nos apoya. El buscador ya muestra esa cita. **No hay ninguna cláusula de «compartir igual».**

**La tensión, mirada de nuevo.** El pie de la web del INE es ambiguo: el enlace y los iconos apuntan a CC BY 4.0 (sin «compartir igual»), pero el texto emergente dice «CC BY-SA 4.0». Es una licencia general del sitio; el aviso legal es la regla específica de reutilización de sus datos y es la que cumplimos. Si valiera BY-SA, el índice de calles (obra derivada) tendría que publicarse también con BY-SA, y hoy nuestros datos abiertos van con CC BY 4.0.

## 2. «Verdad externa»: qué se ha comprobado

- Fuente: Callejero del Censo Electoral del INE, 30-06-2023 (huella sha256 `1f17e473…c5bda3`), unido al mapa publicado; la unión coincide con lo publicado en población exacta por distrito.
- Los 200.988 tramos con calle de los 47 municipios repartidos entre varios distritos dan, por el buscador, el mismo distrito que una lectura independiente del fichero del INE: **0 diferencias**.
- El 99,886 % de los 202.427 tramos llega a un distrito. En **125 tramos (0,06 %)** el INE reparte un mismo número entre dos distritos: el buscador lo dice, no adivina.

Esto prueba que el buscador **repite fielmente el fichero del INE**; no prueba que el fichero acierte con el domicilio real de una persona.

**Falta comprobar:** (a) 50-100 direcciones reales contra una fuente independiente del INE (no se alcanza desde la nube; hay que hacerlo en un runner o a mano); (b) que el runner de publicación pueda bajar el ZIP del INE (por probar); (c) solo cubre los 47 municipios repartidos; el resto (el 64 % de la población) se resuelve por municipio y aún no está construido. Hasta que (a) se haga, la web dice solo «según el callejero del INE de 30-06-2023» y que es el distrito del mapa publicado, no el de una circunscripción real.

## 3. La pregunta (sí o no)

**¿Encendemos «Busca tu distrito» citando al INE con la fórmula de su aviso legal, sin ponerle a su índice ninguna licencia propia ni afirmar «compartir igual»?**

**Recomendación: sí.** Motivo: el aviso legal es el texto específico y permite el uso comercial citando la fuente, que ya cumplimos; la ambigüedad del pie del INE afecta a su web, no a la reutilización de sus datos; y la afirmación pública («según el callejero del INE») es cierta con lo comprobado. Si luego se viera que manda BY-SA, se apaga con una sola bandera. De paso se puede preguntar al INE por su formulario de consultas; no bloquea nada.

## 4. Qué haría falta para encenderlo (sin hacerlo aquí)

1. **Paso de la publicación (P40):** uno nuevo, entre «Doble vuelta de los territorios del Congreso para la V4» y «Validar sitio candidato completo», que baje el ZIP del INE comprobando su huella, construya el índice con el mapa publicado y deje los 47 ficheros de calles, la lista de municipios y el manifiesto en la carpeta de datos del sitio (el paso «Datos de la web en R2» ya los subiría). Es un workflow compartido: pide turno al planificador.
2. **Texto en la web:** añadir en la página «Fuentes» la línea del callejero (fecha 30-06-2023, enlace al aviso legal y la frase de cita) y el aviso «el INE no participa ni apoya este servicio». La cita ya aparece en el propio buscador.
3. **Indicador:** pasar `BUSCA_TU_DISTRITO` de `false` a `true` en `visor/v4/mapa/explorar.js` (versión nueva y copia anterior en `legacy/`), con el test de peso en verde.
4. **Publicar:** con permiso explícito del propietario en el chat que ejecuta, y solo después de 1 y 2.
