# Autorización puntual 2026-12-01_corte-cloudflare-preparacion

VERSIÓN: 1.0.0
FECHA: 2026-12-01
ESTADO: BORRADOR (sin frase del propietario; no autoriza nada)
CAMBIOS: ficha nueva.
MOTIVO: T-601 y D-241 (web en Cloudflare); lista de corte `archivo/docs/ESTUDIOS/T430_WEB_EDITABLE/LISTA_DE_CORTE.md` 1.1.0.
ANTERIOR: ninguna

- Naturaleza: preparación del corte, no el corte. El cambio de dominio y de DNS lo hace el propietario a mano en Cloudflare (pasos `P`); el Operador solo lanza lo que la lista le asigna (`O`) y solo con la frase literal en su chat (D-52). Cambiar DNS, Pages o R2 desde la nube no se hace.
- Frase literal del propietario: PENDIENTE. Debe ser: «Autorizo la ficha 2026-12-01_corte-cloudflare-preparacion, solo la P40 del sitio (paso R4 de la lista de corte), con un gasto semanal del X %.»
- Fecha y hora de la frase (Europe/Madrid): PENDIENTE.
- Caducidad: 24 h desde la frase.
- Gasto semanal: una P40 «Solo el sitio»; el Operador mide el acumulado y lo muestra antes de pedir la frase.

## Qué autoriza (cuando haya frase)
Una sola P40 «Solo el sitio» desde `main` (R4 y segunda P40 completa de D4). Sin reintentos automáticos: un fallo no transitorio se informa.

## Qué no autoriza (FUERA)
El corte (§3 de la lista: C0-C6), tocar DNS, Pages, reglas o dominios de Cloudflare, borrar nada, apagar la web antigua (no se apaga el día del corte) y cualquier P40 más.

## Antes de pedir la frase
1. R3 fusionado (`web/visor/v4/mapa/datos.json` con dirección y guarda), si no el sitio en R2 sale sin mapa.
2. D1-D4 contestadas por el propietario.
3. `main` en verde.

## Parada
Primer error no transitorio, `R2_SUBIDA_FALLIDA` o `R2_SIN_BUCKET`: parar e informar.
