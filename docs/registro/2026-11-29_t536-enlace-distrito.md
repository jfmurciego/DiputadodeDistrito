## 2026-11-29 — T-536 — Enlace por distrito en el visor (D-217, bloque 4)

**Hoy:** no se puede compartir un distrito concreto del visor; la dirección solo guarda la regla.
**Recibe:** una dirección `?t=nac28&d=7&regla=dos` que abre el visor en el territorio, el distrito y la regla indicados.
**Diseño corto (web publicada, D-216):**
- `dv.js`: `DV.leerDistrito(search)` devuelve `{t, d}` solo si `t` es `nacNN` y `d` un entero positivo; si no, `null`. `leerEnlace` no cambia.
- `explorar.js` 1.9.0: al arrancar, `abrirEnlace()` carga los distritos del territorio, pasa a la capa de doble vuelta, abre la provincia y selecciona el distrito (resalte + ventana + ficha). Si el territorio o el distrito no existen, no hace nada: queda la vista general, sin error. La regla ya la leía `REGLA0`.
- La dirección se actualiza sola (`replaceState`): al elegir un distrito pasa a `?t=…&d=…&regla=…`; al cerrar la ventana vuelve a `?regla=…`. Así se puede copiar de la barra.
- Sin motor, sin workflows, sin datos. Efecto: web publicada solo cuando el propietario lo ordene al Operador (esta PR no publica).
**Pruebas:** `tests/test_visor_v4_explorar.js` 1.3.0 (tres arranques con enlace: `?t=nac28&d=7&regla=dos` abre el distrito 7 de Madrid con regla «dos»; `?t=nac99&d=7` y `?t=nac28&d=999` abren la vista general) y `tests/test_visor_v4_mapa.js` (`leerDistrito`). Peso: +465 B comprimidos, bajo el techo de `test_visor_v4_peso`.
**Riesgos:** ninguno en datos; un enlace a un territorio sin datos de doble vuelta abre la vista general.
