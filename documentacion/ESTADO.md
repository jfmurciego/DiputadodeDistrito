# Estado por temas

Fecha: 2026-12-06 (actualizado por el Coordinador) · Sustituye al tablero anterior, del 28-11 (copia en `archivo/legacy/docs/ESTADO_v_20261128.md`). Abarca los temas de las dos últimas semanas (17-11 a 01-12), comprobados contra `main` y no contra el plan.

**Semáforo.** 🟢 cerrado: hay una comprobación real que se puede enseñar. 🟡 a medias: hay trabajo hecho y queda algo concreto. 🔴 abierto: sin empezar o parado sin motivo. ⚪ espera algo externo. Ningún tema pasa a verde solo porque esté hecho el código.

**Mantenimiento.** Lo actualiza el Coordinador cada vez que un tema cambia de estado; el Planificador lo revisa al empezar cada turno. Sin identificadores de tarea ni de PR: solo temas.

## Resumen

| # | Tema | Semáforo | En una línea |
|---|---|---|---|
| 1 | Regeneración de los mapas de 2026 | 🟢 | Las 52 provincias tienen su mapa de 2026 en `main` y en R2 (listado del 04-12, índice de la P71 con sha256); la P40 publica el mapa desde la copia mínima de R2 cuando caduque la de Actions (T-733, #1341, ensayo en CI) |
| 2 | Motor de mapas | 🟡 | Las 52 salieron en real con el motor de hoy, Madrid y Málaga incluidas; la escalera de Deslinde y los distritos exentos ya están en el motor; queda retirar los parches que absorbe el motor general |
| 3 | Resultados del 29-11-2026 | ⚪ | Esperan el fichero oficial por mesa de Interior |
| 4 | Web pública | 🟢 | Servida desde Cloudflare y «Busca tu distrito» encendido; el propietario lo comprobó con su dirección el 03-12 |
| 5 | Workflows: uno por número y PAUT | 🟡 | Retirados la P00 antigua, el Gestor y la Legislatura; el espejo de guiones ya va dentro de PAUT; falta borrar las ejecuciones de lo retirado |
| 6 | R2 y almacenamiento | 🟡 | La copia de mapas y de la web, hecha, ahora con la identidad de R2 y las imágenes de P80/P26; los artefactos siguen subiendo a GitHub; falta decidir la caducidad de la copia de productos |
| 7 | Borrado de ejecuciones antiguas | 🟢 | A cero todo lo retirado cuyo fichero ya salió de `main` (confirmado por el Operador el 02-12) |
| 8 | Histórico: votos sobre los distritos actuales | 🟢 | Las seis generales de 2011 a 2023 se ven en la web sobre los distritos actuales (comprobado por el propietario el 02-12) |
| 9 | Histórico: mapas por época | 🟡 | El ensayo de época ya está en `main` (formulario, visor v4, descarga desde la copia de R2); falta ejecutarlo y subir a R2 el padrón y el Censo 2011 desde el Mac |
| 10 | Roles y permisos | 🟡 | Entornos creados; faltan los chats nuevos y activar los límites |
| 11 | Coste de la CI | 🟡 | Unos 860 USD brutos en noviembre, gratis por ser público; decisión abierta |
| 12 | Nombres e imágenes de los distritos | 🟡 | Primera parte hecha; la hoja de imágenes se cerró con 284 de 295; la segunda espera una ejecución del Operador |
| 13 | Autonómicas (19) | 🟡 | 14 de 19 en verde; Asturias aceptada sin evidencia del CERA (falta MANIFEST, aviso en la web y publicación); Ceuta y Melilla con el mapa y los votos nuevos (cuadre y CERA ≤ 2 %); falta Extremadura; el pin de la doble vuelta autonómica ya es el del informe completo 18/19 |
| 14 | Licencia del proyecto | 🟢 | PolyForm Strict 1.0.0 en `LICENSE` |
| 15 | Plan de mejora de la investigación del 28-11 | 🟡 | 18 de 44 acciones hechas; el resto, por ventanas |

## Detalle

### 1. Regeneración de los mapas de 2026 · 🟢
- **Estado.** Las 52 provincias tienen su mapa de 2026 («solo mapa», con datos de 2025) registrado en `main`. Comprobación: `motor/datos/composicion/runs/` tiene un fichero por provincia de las ejecuciones de campaña del 01-12 al 04-12; las últimas fueron Toledo (04-12, run 47259703909) y Las Palmas (04-12, run 47272988089), ambas en verde. Los resultados esperan al tema 3.
- **Acciones.** (1) Hecho el 04-12 (P74, run 47295480603): las 52 tienen en R2 su estado y auditoría del mapa; el índice de la P71 tiene el paquete mínimo de cada una con sha256, y desde T-733 (#1341) la P40 lo restaura y publica el mapa si caduca el artefacto (ensayo en CI: mismo GeoJSON byte a byte; sha alterado, falla cerrada). Los resultados van en el tema 3. (2) Cuando Interior publique los datos del 29-11, «Mapa y resultados» de las 52 y una P40.
- **Verde cuando.** Las 52 regeneradas con 2025, con su copia en R2.

### 2. Motor de mapas · 🟡
- **Estado.** Las 52 salieron en real con el motor actual, Madrid y Málaga incluidas y Las Palmas. Los arreglos de la última ronda (lectura sin cortes en Toledo, entradas de Deslinde y una sola fuente de contrato por ejecución) están en `main`.
- **Acciones.** (1) Retirar los parches que absorbe el motor general, con su inventario. (2) Pendiente del propietario: el cambio del equilibrio de los distritos exentos de Las Palmas y Santa Cruz de Tenerife.
- **Verde cuando.** Madrid y Málaga salen con mapa válido o con certificado de imposibilidad, las provincias que hoy pasan dan el mismo mapa, y no quedan en el motor parches de los que absorbe el motor general pendientes de retirar.

### 3. Resultados del 29-11-2026 · ⚪
- **Estado.** La cadena para cargarlos sobre los distritos vigentes está preparada; el fichero oficial por mesa de Interior aún no existe.
- **Acciones.** Ninguna hasta que el propietario avise de que está publicado.
- **Verde cuando.** Los resultados de las 52 provincias, cargados y publicados.

### 4. Web pública · 🟢
- **Estado.** El corte a Cloudflare está hecho y «Busca tu distrito» funciona: el propietario lo comprobó con su propia dirección y lo confirmó el 03-12 («4 correcto»). Antes del corte, el recorrido automático de 20 direcciones dio lo mismo que la web anterior, la revisión a ojo y el simulacro de vuelta atrás (5 s en cada sentido) se hicieron, y el sitio de R2 lleva sus propios datos como plan B del mapa si el almacén de datos falla. Sigue vigente la regla: ningún cambio de la web puede depender de un paso manual pendiente o de un servicio externo sin plan B, y se prueba con la dependencia caída.
- **Acciones.** Ninguna abierta en este tema.
- **Verde cuando.** Cumplido el 03-12: la web servida desde Cloudflare y «Busca tu distrito» encendido y comprobado por el propietario.

### 5. Workflows: uno por número y PAUT · 🟡
- **Estado.** Retirados la P00 antigua, el Gestor y la Legislatura, y limpias sus referencias. El espejo de guiones del Mac ya es un paso de PAUT. La cadena por provincia y la puerta de validación se quedan como «Interno», porque GitHub no permite anidarlas en su número.
- **Acciones.** (1) Propietario: frase para borrar las ejecuciones de lo retirado, que GitHub sigue mostrando mientras las tengan.
- **Verde cuando.** La lista de Actions muestra P00, P10, P20, P30, P40, P50, P70, P80 y PAUT, más los dos internos marcados como «Interno», y nada más.

### 6. R2 y almacenamiento · 🟡
- **Estado.** La copia duradera de los mapas al generarse y la copia de la web, hechas. Hoy 12 workflows suben artefactos a GitHub, cuyo almacenamiento está al límite (0,5 de 0,5 GB). Las credenciales de R2 están en el repositorio; no hacen falta secretos nuevos. Medido: 1,45 GB por territorio (unos 103 GB por campaña de 71) y la copia de productos no caduca.
- **Acciones.** (0) Propietario: decidir la regla de ciclo de vida de 14 días recomendada para la copia de productos. (1) Ya: publicación, publicación académica, archivo y verificación del motor guardan en R2, comprobado con una ejecución real de la verificación del motor (frase del propietario). (2) Tras la regeneración: fuentes, distritos, resultados, la cadena y PAUT. (3) Fuentes del histórico: de diez piezas solo faltan dos del Censo 2011 (por sección y su cartografía); se subirán desde GitHub con una opción nueva del archivo, sin claves en el ordenador del propietario.
- **Verde cuando.** Ningún workflow guarda en GitHub y una ejecución real de cada familia deja su producto en R2.

### 7. Borrado de ejecuciones antiguas · 🟢
- **Estado.** A cero todas las ejecuciones de los procesos retirados cuyo fichero ya salió de `main`; las 2 últimas, de la «Activación por elección», las borró el Operador el 02-12 con la frase del propietario. Quedan las 26 de la puerta de validación interna, cuyo fichero sigue en `main`: se borrarán cuando se retire, después de las 52.
- **Acciones.** Ninguna ahora.
- **Verde cuando.** Hecho.

### 8. Histórico: votos sobre los distritos actuales · 🟢
- **Estado.** Las seis generales de 2011 a 2023, recalculadas sobre los distritos actuales en las 52 provincias, están en el repositorio con su huella y se ven en la web publicada (comprobado por el propietario el 02-12).
- **Acciones.** Ninguna.
- **Verde cuando.** Hecho.

### 9. Histórico: mapas por época · 🟡
- **Estado.** Cada elección con los distritos de su año: el ensayo (formulario, visor v4 «Distritos de su época», descarga desde la copia de R2) está en `main`. El primer ensayo (Huesca) falló el 06-12 porque el INE no manda el certificado intermedio desde la nube; la descarga ya lee antes de R2.
- **Acciones.** El propietario ejecuta el guion del Mac para el padrón y sube el Censo 2011; después, relanzar el ensayo (Huesca, Madrid, Barcelona) dentro de la semanal.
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
- **Acciones.** Después de la regeneración, porque los distritos cambian. Propietario: fijar el contacto del agente de usuario hacia Wikimedia.
- **Verde cuando.** Todos los distritos publicados con nombre e imagen.

### 13. Autonómicas (19) · 🟡
- **Estado.** 14 de 19 en verde. El fichero de Castilla-La Mancha 2023 sí está en `main` (`datos/fuentes/castilla_la_mancha_autonomicas_2023/municipios_resultados.csv`, sha256 `6d44efc5…`); lo que desapareció es la fuente oficial del portal de la Junta.
- **Acciones.** aut03 Asturias: el propietario aceptó el 05-12 el MANIFEST sin la evidencia del CERA (participación y documento de exclusión); queda dejar la excepción documentada en el MANIFEST, mostrar el aviso en la web y publicar. Ceuta y Melilla: mapas y votos sobre el run vigente, con cuadre y CERA derivado ≤ 2 %; falta publicarlas con la P40 de autonómicas. Extremadura (aut11) y el carácter no oficial de Castilla-La Mancha: propietario.

### 14. Licencia del proyecto · 🟢
- **Estado.** PolyForm Strict 1.0.0 en `LICENSE`.

### 15. Plan de mejora de la investigación del 28-11 · 🟡
- **Estado.** 18 de 44 acciones hechas. Lo pendiente va por ventanas: seguridad, motor sin condiciones, laboratorio, certificados y un ejecutor único.
- **Acciones.** Una a una, después de los temas 1, 4, 5 y 6.
