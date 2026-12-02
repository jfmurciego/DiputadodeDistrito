# Estado por temas

Fecha: 2026-12-01 · Sustituye al tablero anterior, del 28-11 (copia en `legacy/docs/ESTADO_v_20261128.md`). Abarca los temas de las dos últimas semanas (17-11 a 01-12), comprobados contra `main` y no contra el plan.

**Semáforo.** 🟢 cerrado: hay una comprobación real que se puede enseñar. 🟡 a medias: hay trabajo hecho y queda algo concreto. 🔴 abierto: sin empezar o parado sin motivo. ⚪ espera algo externo. Ningún tema pasa a verde solo porque esté hecho el código.

**Mantenimiento.** Lo actualiza el Coordinador cada vez que un tema cambia de estado; el Planificador lo revisa al empezar cada turno. Sin identificadores de tarea ni de PR: solo temas.

## Resumen

| # | Tema | Semáforo | En una línea |
|---|---|---|---|
| 1 | Regeneración de los mapas de 2026 | 🟡 | Tarragona se paró por usar fuentes de 2023; el arreglo está hecho y espera la orden |
| 2 | Motor de mapas | 🟡 | Repetible y rápido en local; falta una ejecución real buena |
| 3 | Resultados del 29-11-2026 | ⚪ | Esperan el fichero oficial por mesa de Interior |
| 4 | Web pública | 🟡 | Publicada desde GitHub; faltan Cloudflare y «Busca tu distrito» |
| 5 | Workflows: uno por número y PAUT | 🟡 | Quitado «Elección» y limpios los formularios; faltan la P00 antigua, el Gestor, la Legislatura, PAUT y dos pasos internos |
| 6 | R2 y almacenamiento | 🟡 | La copia de mapas y de la web, hecha; los artefactos siguen subiendo a GitHub |
| 7 | Borrado de ejecuciones antiguas | 🟡 | Primera ola en curso (unas 12.500) |
| 8 | Histórico: votos sobre los distritos actuales | 🟡 | Calculados en 52 × 6; sin prueba real ni publicación comprobada |
| 9 | Histórico: mapas por época | 🔴 | Solo el diseño y una prueba de 2019; parado desde el 17-11 |
| 10 | Roles y permisos | 🟡 | Entornos creados; faltan los chats nuevos y activar los límites |
| 11 | Coste de la CI | 🟡 | Unos 860 USD brutos en noviembre, gratis por ser público; decisión abierta |
| 12 | Nombres e imágenes de los distritos | 🟡 | Primera parte hecha; la segunda espera una ejecución del Operador |
| 13 | Autonómicas (19) | 🟡 | 14 de 19 en verde; faltan Ceuta, Melilla y comprobar Castilla-La Mancha y Extremadura |
| 14 | Licencia del proyecto | 🟢 | PolyForm Strict 1.0.0 en `LICENSE` |
| 15 | Plan de mejora de la investigación del 28-11 | 🟡 | 18 de 44 acciones hechas; el resto, por ventanas |

## Detalle

### 1. Regeneración de los mapas de 2026 · 🟡
- **Estado.** Las 52 provincias se dibujan con la población y el seccionado del INE de 2025 y se registran como «datos oficiales pendientes»: solo se rehacen los mapas y no se publican hasta tener también los resultados. La ficha de autorización está lista. La prueba de Tarragona del 01-12 se paró a los 6 minutos porque el catálogo le daba un paquete de fuentes de 2023; la comprobación previa no lo vio.
- **Acciones.** (1) Propietario: orden de fusión del arreglo, que ya está revisado y con las pruebas en verde. (2) Operador: frase nueva y repetir Tarragona. (3) Madrid y Barcelona como pruebas propias, y después las olas, cada una con su frase.
- **Verde cuando.** Las 52 regeneradas con 2025, con su copia en R2.

### 2. Motor de mapas · 🟡
- **Estado.** El mismo mapa en 50 de 50 repeticiones en 20 territorios, repetible en 33 medidos; la mejora local iguala al laboratorio (Zaragoza, de 8 a 3 demarcaciones partidas); como mucho 19 min por provincia (Valencia) y 23 min en Barcelona. Todo medido en local.
- **Acciones.** Ninguna propia: pasa a verde con la primera ejecución real buena de la regeneración.
- **Verde cuando.** Tarragona termina en una ejecución real con la composición medida en local.

### 3. Resultados del 29-11-2026 · ⚪
- **Estado.** La cadena para cargarlos sobre los distritos vigentes está preparada; el fichero oficial por mesa de Interior aún no existe.
- **Acciones.** Ninguna hasta que el propietario avise de que está publicado.
- **Verde cuando.** Los resultados de las 52 provincias, cargados y publicados.

### 4. Web pública · 🟡
- **Estado.** Publicada desde GitHub con lo fusionado; la web se copia a R2 y la publicación tiene vuelta atrás. El paso a Cloudflare tiene su lista y su ficha en borrador. Falta: una segunda publicación completa (llegará con la regeneración), un arreglo del visor (el fichero de la versión vigente del mapa está vacío y nada lo detecta) y unas comprobaciones de los dominios que solo puede hacer el propietario. «Busca tu distrito» está construido y apagado; el propietario dijo sí, con la condición de verlo antes en imagen.
- **Acciones.** (1) Arreglo del visor, encargado. (2) Capturas de «Busca tu distrito» en escritorio y móvil para el propietario. (3) Propietario: comprobaciones de los dominios y frase del corte.
- **Verde cuando.** La web servida desde Cloudflare y «Busca tu distrito» encendido y comprobado.

### 5. Workflows: uno por número y PAUT · 🟡
- **Estado.** Hechos: la retirada de «Elección», los formularios limpios, la poda de las copias antiguas y el test de gobernanza. Comprobado el 01-12 que la regeneración no usa la P00 antigua, el Gestor ni la Legislatura, así que se retiran ya. La unión de los automáticos en PAUT está revisada y espera la orden.
- **Acciones.** (1) Retirar la P00 antigua, el Gestor y la Legislatura, con prueba de que no se pierde ninguna opción usada. (2) Propietario: orden de fusión de PAUT; después, retirar los ficheros viejos. (3) Tras la regeneración, meter la cadena y la puerta dentro de su número. (4) Propietario: frase para borrar las ejecuciones de lo retirado, porque GitHub sigue mostrándolos mientras tengan ejecuciones.
- **Verde cuando.** La lista de Actions muestra P00, P10, P20, P30, P40, P50, P70, P80 y PAUT, y nada más.

### 6. R2 y almacenamiento · 🟡
- **Estado.** La copia duradera de los mapas al generarse y la copia de la web, hechas. Hoy 12 workflows suben artefactos a GitHub, cuyo almacenamiento está al límite (0,5 de 0,5 GB). Las credenciales de R2 están en el repositorio; no hacen falta secretos nuevos.
- **Acciones.** (1) Ya: publicación, publicación académica, archivo y verificación del motor guardan en R2, comprobado con una ejecución real de la verificación del motor (frase del propietario). (2) Tras la regeneración: fuentes, distritos, resultados, la cadena y PAUT. (3) Propietario: subir las fuentes del histórico que faltan (diez piezas, Censo 2011 y la tabla 30832), cuando toque el tema 9.
- **Verde cuando.** Ningún workflow guarda en GitHub y una ejecución real de cada familia deja su producto en R2.

### 7. Borrado de ejecuciones antiguas · 🟡
- **Estado.** Primera ola con su frase: 12.514 ejecuciones de 103 procesos. Se paró por un error de GitHub y se reanudó.
- **Acciones.** El Operador la termina; la segunda ola, con lo que se retire en el tema 5.
- **Verde cuando.** El inventario no tiene ninguna ejecución de la lista.

### 8. Histórico: votos sobre los distritos actuales · 🟡
- **Estado.** Las seis generales de 2011 a 2023, recalculadas sobre los distritos actuales en las 52 provincias, están en el repositorio con su huella. Sin prueba real de la conexión con la campaña y sin comprobar cómo se ven en la web publicada.
- **Acciones.** Comprobarlo en la web publicada y, si falta, una prueba real con una provincia.
- **Verde cuando.** Se ven en la web y la prueba real sale bien.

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
