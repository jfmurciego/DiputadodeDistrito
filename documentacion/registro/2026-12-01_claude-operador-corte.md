## 2026-12-01 — T-601 — Lista de corte a Cloudflare al día y ficha de preparación (D-241)

Causa: T-601 (D-241): poner al día la lista T-534 contra `main` de hoy, ensayo en seco y ficha para la frase del propietario.
Cambio: `LISTA_DE_CORTE.md` 1.1.0 (§6 con el estado real de R1-R5; copia 1.0.0 en `legacy/`) y ficha `docs/autorizaciones/2026-12-01_corte-cloudflare-preparacion.md` en BORRADOR. No cambia ningún workflow ni lanza nada.
Hallazgos: R3 sigue pendiente (`datos.json` vacío); D4 va 1 de 2 P40 completas; los dominios no se alcanzan desde la nube.
Pruebas: lectura de `main`, runs de P40 y comprobación HTTP (bloqueada por el proxy).
