## 2026-11-30 — T-572 — El plan del Gestor mira la fecha vigente de cada territorio

- Causa: `build_plan` llamaba a `territory_state(...)` sin elección y miraba siempre 2023-07-23. Con el registro en 2026 el plan daba `{'nada': 52}` y «PUBLICADO» apuntando al M08 de 2023 (hallazgo del Operador, plan en seco).
- Cambio: `herramientas/legislatura_vigente.py` 1.5.1 (legacy 1.5.0): `build_plan` pasa la `fecha` de la fila a `territory_state` en los territorios nacionales; el M06 territorial de la elección por defecto (población 2023) cuenta también para la vigente. Autonómicas y gemelos congreso350, sin cambio (sus M08 no traen `election_date`, valen 2023).
- Pruebas: `tests/test_t572_plan_vigente.py` 1.0.0 (raíz temporal de T-568): con registro 2026, «reutilizar» da 52 `reutilizar` y ningún `nada`; «aprovechar fuentes» sigue dando «Generar desde fuente»; con registro 2023, 52 `nada` como en `main`. Fallan antes del cambio y pasan después.
- Riesgos: los manifiestos de la 00 no llevan elección: uno de 2023 con menos de 12 días daría «publicar» con la vigente 2026 (hoy todos están caducados). Sin efecto en 00, huellas ni publicación.
