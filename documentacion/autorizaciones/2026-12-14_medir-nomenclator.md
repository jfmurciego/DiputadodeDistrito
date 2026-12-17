# Autorización puntual 2026-12-14_medir-nomenclator

VERSIÓN: 1.0.0
FECHA: 2026-12-14
ESTADO: PREPARADA (sin frase del propietario; no se ha lanzado nada)
MOTIVO: tema 12 del tablero (T-461b). Sustituye a 2026-12-12_descubrir-capitalidad (sin resultado: los portales autonómicos no dieron las leyes). La fuente es el nomenclátor único del Ministerio de Justicia.

- Naturaleza: NO es campaña D-52 ni publicación. Solo lectura: mide sha256 y bytes de un PDF; no sube nada a R2, no escribe en `main`, sin secretos.
- Frase literal del propietario: PENDIENTE. Debe ser: «Autorizo medir el nomenclátor de partidos judiciales tal como figura en la ficha 2026-12-14_medir-nomenclator.»
- Caducidad: 48 h desde la frase. Coste: 1 ejecución de P10 (minutos); reintentos: 2 (solo transitorios).

## Qué se lanza
P10 Fuentes, tipo «Espejo de fuente oficial», `territorio` = `nomenclator-partidos-judiciales` (entrada de descubrimiento, sin url: «Bajar y medir» falla por diseño y corre «Buscar la fuente en los portales (solo lectura)»). Requiere la PR con `espejo_fuente_oficial.py` 1.3.3 en `main`.

## Qué se devuelve
Línea `ESPEJO_DESCUBRIR` del log y `descubrimiento.json`: en `paginas[0]` el estado, `bytes`, `truncada` (debe ser false) y `sha256` del PDF `https://www.mjusticia.gob.es/es/JusticiaEspana/OrganizacionJusticia/Documents/Nomencl%C3%A1tor%20de%20Partidos%20Judiciales.pdf`. El Operador pega esos cuatro valores en su cierre. El job puede quedar en rojo por diseño.

## Fuera
Subir a R2, regenerar nombres, imágenes de Wikimedia, publicar. Después, una PR fija la huella (modo URL directa) y otra extrae las sedes por color para sustituir `SIN_CAPITAL`.

## Cierre
Estado: PREPARADA. Último uso: —.
