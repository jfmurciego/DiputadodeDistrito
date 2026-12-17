# Autorización puntual 2026-12-12_publicar-comparador-legislaturas

VERSIÓN: 1.0.0
FECHA: 2026-12-12
ESTADO: PREPARADA (sin frase del propietario; no se ha publicado nada)
MOTIVO: el comparador entre legislaturas del Explorar (PR 1557, fusionada) solo se ve en el sitio con una P40.

- Naturaleza: NO es campaña D-52. Publica solo el sitio del visor; no toca territorios ni datos.
- Frase literal del propietario: PENDIENTE. Debe ser: «Autorizo publicar con P40 en el visor solo el sitio, con el comparador de legislaturas de la PR 1557, tal como figura en la ficha 2026-12-12_publicar-comparador-legislaturas.»
- Caducidad: 48 h desde la frase. Coste: 1 ejecución de P40 (unos minutos); reintentos: 3 (idempotente).

## Pasos (Operador)
1. Comprobar `main` en verde con la PR 1557 dentro (CI de `main` terminada).
2. Simulación: `p40-publicacion.yml`, `que_publicar` = «Solo el sitio», `simular` marcada. Parar e informar si falla.
3. Con la frase: la misma con `simular` desmarcada. Comprobar en el sitio que el panel «Evolución» del Explorar compara dos generales.
4. Anotar el run aquí y en la ficha `semana-autonoma-2`.

## Fuera
Publicar territorios, Zenodo o cambiar criterios del motor.

## Cierre
Estado: PREPARADA. Último uso: —.
