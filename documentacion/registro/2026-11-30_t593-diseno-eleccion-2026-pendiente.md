## 2026-11-30 — T-593 — Diseño: registrar la elección de 2026 antes de sus datos oficiales

- **Causa.** En la PR #1116 (T-586), registrar la elección del 29-11-2026 sin contratos de resultados hace fallar cuatro
  comprobaciones de la CI (ruta técnica a la 03, validate del catálogo, proyección viva y plan del Gestor).
- **Cambio.** `docs/DISENO_T593_ELECCION_2026_SIN_DATOS.md` (nuevo): compara un estado explícito «datos oficiales
  pendientes» (A), mantener 2023 con la referencia territorial de 2025 (B, choca de fondo con D-80) y esperar al fichero
  oficial (C). Recomienda A con criterios verificables y tres decisiones del propietario.
- **Pruebas.** Solo documentación. Los cuatro fallos se reprodujeron en local sobre la rama de #1116.
- **Riesgos.** Ninguno: no cambia configuración, código ni datos.
