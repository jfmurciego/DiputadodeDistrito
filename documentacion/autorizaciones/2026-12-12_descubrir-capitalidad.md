# Autorización puntual 2026-12-12_descubrir-capitalidad

VERSIÓN: 1.0.0
FECHA: 2026-12-12
ESTADO: PREPARADA (sin frase del propietario; no se ha lanzado nada)
MOTIVO: tema 12 del tablero, segunda parte (T-461b). Los 134 distritos `SIN_CAPITAL` (Aragón, Baleares, Canarias, Cataluña, Galicia, Ceuta, Melilla) necesitan la URL de la ley de capitalidad de cada comunidad; la nube no llega a esos portales.

- Naturaleza: NO es campaña D-52 ni publicación. Solo lectura: no sube nada a R2, no escribe en `main`, sin secretos.
- Frase literal del propietario: PENDIENTE. Debe ser: «Autorizo el descubrimiento de capitalidad de partidos judiciales tal como figura en la ficha 2026-12-12_descubrir-capitalidad.»
- Caducidad: 48 h desde la frase. Coste: 1 ejecución de P10 (unos minutos); reintentos: 2 (solo transitorios).

## Qué se lanza
P10 Fuentes (`p10-fuentes.yml`), tipo «Espejo de fuente oficial», `territorio` = `capitalidad-partidos-judiciales` (entrada solo de descubrimiento de `espejos_fuentes_oficiales.json` 1.4.0: sin url, así que «Bajar y medir» falla por diseño y corre «Buscar la fuente en los portales (solo lectura)»).

## Qué se devuelve
El log (`ESPEJO_DESCUBRIR`) y el resumen del job con la tabla de candidatas (URL final, estado, HTML, bytes, sha256) de DOGC, DOG, BOA, BOIB y BOC. El job queda en rojo por diseño. El Operador pega la tabla en su cierre; con ella un implementador fija por PR la URL de cada ley y sustituye `SIN_CAPITAL`.

## Fuera
Regenerar nombres, imágenes de Wikimedia (otra ficha, tras la regeneración de distritos), publicar, PR, poda.

## Cierre
Estado: PREPARADA. Último uso: —.
