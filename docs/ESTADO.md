# Estado por temas

Fecha: 2026-12-02 (actualizado por el Coordinador) · Sustituye al tablero anterior, del 28-11 (copia en `legacy/docs/ESTADO_v_20261128.md`). Abarca los temas de las dos últimas semanas (17-11 a 01-12), comprobados contra `main` y no contra el plan.

**Semáforo.** 🟢 cerrado: hay una comprobación real que se puede enseñar. 🟡 a medias: hay trabajo hecho y queda algo concreto. 🔴 abierto: sin empezar o parado sin motivo. ⚪ espera algo externo. Ningún tema pasa a verde solo porque esté hecho el código.

**Mantenimiento.** Lo actualiza el Coordinador cada vez que un tema cambia de estado; el Planificador lo revisa al empezar cada turno. Sin identificadores de tarea ni de PR: solo temas.

## Resumen

| # | Tema | Semáforo | En una línea |
|---|---|---|---|
| 1 | Regeneración de los mapas de 2026 | 🟡 | Tarragona en verde; ola 0 (Barcelona) con fuentes preparadas, a la espera de que la batería de `main` vuelva a verde; Madrid y Málaga esperan al motor general |
| 2 | Motor de mapas | 🟡 | Tarragona salió bien en real y el mapa se repite igual en 46 de 46 provincias; Madrid y Málaga no caben con el método de hoy: se diseña un motor general sin parches |
| 3 | Resultados del 29-11-2026 | ⚪ | Esperan el fichero oficial por mesa de Interior |
| 4 | Web pública | 🟡 | Publicada; el 02-12 el mapa no cargaba por un permiso del almacén de datos (arreglado por el propietario); falta que el mapa siga si ese almacén falla, Cloudflare y «Busca tu distrito» |
| 5 | Workflows: uno por número y PAUT | 🟡 | Quitado «Elección» y limpios los formularios; faltan la P00 antigua, el Gestor, la Legislatura, PAUT y dos pasos internos |
| 6 | R2 y almacenamiento | 🟡 | La copia de mapas y de la web, hecha; los artefactos siguen subiendo a GitHub |
| 7 | Borrado de ejecuciones antiguas | 🟢 | A cero todo lo retirado cuyo fichero ya salió de `main` (confirmado por el Operador el 02-12) |
| 8 | Histórico: votos sobre los distritos actuales | 🟢 | Las seis generales de 2011 a 2023 se ven en la web sobre los distritos actuales (comprobado por el propietario el 02-12) |
| 9 | Histórico: mapas por época | 🔴 | Solo el diseño y una prueba de 2019; parado desde el 17-11 |
| 10 | Roles y permisos | 🟡 | Entornos creados; faltan los chats nuevos y activar los límites |
| 11 | Coste de la CI | 🟡 | Unos 860 USD brutos en noviembre, gratis por ser público; decisión abierta |
| 12 | Nombres e imágenes de los distritos | 🟡 | Primera parte hecha; la segunda espera una ejecución del Operador |
| 13 | Autonómicas (19) | 🟡 | 14 de 19 en verde; el aviso de fuente no oficial de Castilla-La Mancha ya se ve en la web; faltan Ceuta, Melilla, Asturias y Extremadura |
| 14 | Licencia del proyecto | 🟢 | PolyForm Strict 1.0.0 en `LICENSE` |
| 15 | Plan de mejora de la investigación del 28-11 | 🟡 | 18 de 44 acciones hechas; el resto, por ventanas |

## Detalle

### 1. Regeneración de los mapas de 2026 · 🟡
- **Estado.** Tarragona salió en verde en una ejecución real (02-12). El propietario autorizó la campaña por olas: las fuentes de Barcelona (ola 0) ya están preparadas y se preparan las del resto en tandas de 10. La campaña está parada porque, tras preparar las fuentes de una provincia, una prueba de la batería de `main` daba por error el estado normal «fuentes nuevas, mapa pendiente»; el arreglo de esa prueba está encargado con prioridad 0.
- **Acciones.** (1) Arreglar la prueba y volver a verde. (2) Operador: comprobar y lanzar Barcelona, y después las olas 1 a 5. (3) Madrid y Málaga esperan al motor general (tema 2).
- **Verde cuando.** Las 52 regeneradas con 2025, con su copia en R2.

### 2. Motor de mapas · 🟡
- **Estado.** Tarragona salió bien en una ejecución real. Con datos de 2025, el mapa se repite idéntico en 5 ejecuciones en 46 de 46 provincias medidas (Lérida, Las Palmas y Valladolid fallan antes y se comprobarán con las fuentes reales). Madrid y Málaga no caben con el método de hoy; en Málaga, el cálculo exacto ya demuestra que es imposible con las reglas actuales. El propietario decidió no poner más parches por provincia: se diseña un motor general que resuelve de forma exacta o certifica que no hay solución, y hay un inventario de los 60 parches actuales.
- **Acciones.** (1) Propietario: aprobar el diseño de una página del motor general. (2) Implementarlo y medirlo en las 52.
- **Verde cuando.** Madrid y Málaga salen con mapa válido o con certificado de imposibilidad, las provincias que hoy pasan dan el mismo mapa, y no quedan en el motor parches de los que absorbe el motor general pendientes de retirar.

### 3. Resultados del 29-11-2026 · ⚪
- **Estado.** La cadena para cargarlos sobre los distritos vigentes está preparada; el fichero oficial por mesa de Interior aún no existe.
- **Acciones.** Ninguna hasta que el propietario avise de que está publicado.
- **Verde cuando.** Los resultados de las 52 provincias, cargados y publicados.

### 4. Web pública · 🟡
- **Estado.** Publicada desde GitHub con lo fusionado; la web se copia a R2 y la publicación tiene vuelta atrás. El 02-12 el mapa no cargaba: lee un índice del almacén de datos y ese almacén no tenía el permiso de lectura desde la web; el propietario lo configuró y el mapa volvió. Regla nueva: ningún cambio de la web puede depender de un paso manual pendiente o de un servicio externo sin plan B, y se prueba con la dependencia caída. Paso a Cloudflare: de los pasos de ensayo del propietario, el de las reglas de carpetas y el del permiso del almacén de datos están hechos y comprobados; el recorrido automático de 20 direcciones da lo mismo que la web actual (la única diferencia, una página inexistente, está aceptada); la revisión a ojo y el simulacro de vuelta atrás (5 s en cada sentido) también están hechos; falta que el sitio de R2 lleve sus propios datos y una publicación «solo el sitio» antes del corte (la cabecera que impide indexar la web de ensayo no bloquea). «Busca tu distrito» está construido y apagado; el propietario dijo sí, con la condición de verlo antes en imagen.
- **Acciones.** (1) Plan B del mapa si el almacén de datos falla, con su prueba (encargado). (2) Capturas de «Busca tu distrito» en escritorio y móvil para el propietario. (3) Propietario: comprobaciones de los dominios y frase del corte.
- **Verde cuando.** La web servida desde Cloudflare y «Busca tu distrito» encendido y comprobado.

### 5. Workflows: uno por número y PAUT · 🟡
- **Estado.** Hechos: la retirada de «Elección», los formularios limpios, la poda de las copias antiguas y el test de gobernanza. Comprobado el 01-12 que la regeneración no usa la P00 antigua, el Gestor ni la Legislatura, así que se retiran ya. La unión de los automáticos en PAUT está revisada y espera la orden.
- **Acciones.** (1) Retirar la P00 antigua, el Gestor y la Legislatura, con prueba de que no se pierde ninguna opción usada. (2) Propietario: orden de fusión de PAUT; después, retirar los ficheros viejos. (3) Tras la regeneración, meter la cadena y la puerta dentro de su número. (4) Propietario: frase para borrar las ejecuciones de lo retirado, porque GitHub sigue mostrándolos mientras tengan ejecuciones.
- **Verde cuando.** La lista de Actions muestra P00, P10, P20, P30, P40, P50, P70, P80 y PAUT, y nada más.

### 6. R2 y almacenamiento · 🟡
- **Estado.** La copia duradera de los mapas al generarse y la copia de la web, hechas. Hoy 12 workflows suben artefactos a GitHub, cuyo almacenamiento está al límite (0,5 de 0,5 GB). Las credenciales de R2 están en el repositorio; no hacen falta secretos nuevos.
- **Acciones.** (1) Ya: publicación, publicación académica, archivo y verificación del motor guardan en R2, comprobado con una ejecución real de la verificación del motor (frase del propietario). (2) Tras la regeneración: fuentes, distritos, resultados, la cadena y PAUT. (3) Fuentes del histórico: de diez piezas solo faltan dos del Censo 2011 (por sección y su cartografía); se subirán desde GitHub con una opción nueva del archivo, sin claves en el ordenador del propietario.
- **Verde cuando.** Ningún workflow guarda en GitHub y una ejecución real de cada familia deja su producto en R2.

### 7. Borrado de ejecuciones antiguas · 🟢
- **Estado.** A cero todas las ejecuciones de los procesos retirados cuyo fichero ya salió de `main`; las 2 últimas, de la «Activación por elección», las borró el Operador el 02-12 con la frase del propietario. Quedan las 26 de la puerta de validación interna, cuyo fichero sigue en `main`: se borrarán cuando se retire, después de las 52.
- **Acciones.** Ninguna ahora.
- **Verde cuando.** Hecho.

### 8. Histórico: votos sobre los distritos actuales · 🟢
- **Estado.** Las seis generales de 2011 a 2023, recalculadas sobre los distritos actuales en las 52 provincias, están en el repositorio con su huella y se ven en la web publicada (comprobado por el propietario el 02-12).
- **Acciones.** Ninguna.
- **Verde cuando.** Hecho.

### 9. Histórico: mapas por época · 🔴
- **Estado.** Cada elección con los distritos de su año: diseño hecho y una prueba de 2019. 2011 quedó parado el 17-11. Faltan fuentes en R2.
- **Acciones.** Después del tema 6; antes, el propietario sube las fuentes que faltan.
- **Verde cuando.** Las cinco elecciones, publicadas con la etiqueta de su época.

### 10. Roles y permisos · 🟡
- **Estado.** Creados los entornos «DDD Operador» y «DDD Planificador» con su rol. Los límites (solo el Operador lanza, solo el Planificador edita el plan) están listos pero retenidos.
- **Acciones.** (1) Propietario: abrir los chats de Operador y Planificador en esos entornos. (2) Después, activar los límites, no antes de que el Operador trabaje desde su entorno.
- **Verde cuando.** Los límites activos y un lanzamiento real hecho desde el entorno del Operador.

### 11. Coste de la CI · 🟡
- **Estado.** Unos 860 USD brutos de cómputo en noviembre, gratis solo porque el repositorio es público. El gasto semanal va por el 35 % del tope. La CI por niveles ya está.
- **Acciones.** Propietario: decidir qué hacer si el repositorio deja de ser público.
- **Verde cuando.** Hay una decisión registrada.

### 12. Nombres e imágenes de los distritos · 🟡
- **Estado.** Primera parte hecha; la segunda (quitar los distritos sin nombre de capital y las imágenes de Wikimedia) espera una ejecución del Operador.
- **Acciones.** Después de la regeneración, porque los distritos cambian.
- **Verde cuando.** Todos los distritos publicados con nombre e imagen.

### 13. Autonómicas (19) · 🟡
- **Estado.** 14 de 19 en verde. El fichero de Castilla-La Mancha 2023 sí está en `main` (`fuentes/castilla_la_mancha_autonomicas_2023/municipios_resultados.csv`, sha256 `6d44efc5…`); lo que desapareció es la fuente oficial del portal de la Junta.
- **Acciones.** aut03 Asturias sigue 🟡: MANIFEST de comunidad generado; no cuadra (defecto 1,3 % > tope 0,5 %, SADEI solo municipio). Filas de Ceuta y Melilla: pendientes de fuente oficial. Extremadura (aut11) y el carácter no oficial de Castilla-La Mancha: propietario.

### 14. Licencia del proyecto · 🟢
- **Estado.** PolyForm Strict 1.0.0 en `LICENSE`.

### 15. Plan de mejora de la investigación del 28-11 · 🟡
- **Estado.** 18 de 44 acciones hechas. Lo pendiente va por ventanas: seguridad, motor sin condiciones, laboratorio, certificados y un ejecutor único.
- **Acciones.** Una a una, después de los temas 1, 4, 5 y 6.
