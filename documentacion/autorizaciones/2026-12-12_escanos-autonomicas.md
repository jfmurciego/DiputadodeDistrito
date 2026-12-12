# Autorización puntual 2026-12-12_escanos-autonomicas

VERSIÓN: 1.0.0
FECHA: 2026-12-12
ESTADO: PREPARADA (sin frase del propietario; no se ha lanzado nada)
MOTIVO: histórico de autonómicas del ciclo anterior, opción A del propietario (12-12): K de cada época = escaños oficiales de esa legislatura. El repositorio solo tiene votos; los escaños están en los ficheros `hauteskundea/` del Observatorio (fuente secundaria, D-259) y la nube no llega a ese host.

- Naturaleza: NO es campaña D-52 ni publicación. Solo lectura: no escribe en R2, en `main` ni en artefactos; sin secretos de escritura.
- Frase literal del propietario: PENDIENTE. Debe ser: «Autorizo la lectura de escaños de autonómicas tal como figura en la ficha 2026-12-12_escanos-autonomicas.»
- Caducidad: 48 h desde la frase. Coste: 1 ejecución de P10 (unos minutos, ≤ 15 min de Actions); reintentos: 2 (solo transitorios).
- Condición previa: el workflow `p10-fuentes.yml` 1.3.0 y `escanos_autonomicas.py` fusionados en `main`.

## Qué se lanza
P10 Fuentes (`p10-fuentes.yml`), tipo «Escaños de autonómicas (solo lectura)», `territorio` = `autonomicas-escanos`.

## Qué se devuelve
El resumen del job con la tabla (comunidad, elección, K, ¿huella fijada?, sha256) y el CSV completo con los escaños por provincia. El job falla (rojo) si algún fichero no baja, si una huella fijada no coincide o si el total no cuadra con la suma por provincia. El Operador pega el CSV en su cierre; con él un implementador lo fija por PR en `motor/configuracion/historico_epoca/` y fija las huellas que falten.

## Fuera
Generar mapas, cambiar el K del catálogo, publicar, escribir en R2 o en `main`.

## Cierre
Estado: PREPARADA. Último uso: —.
