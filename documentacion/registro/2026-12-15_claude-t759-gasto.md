## 2026-12-15 — T-759 — Control de gasto con la facturación real de GitHub

- Causa: el gasto semanal (D-46: 15.000 minutos, aviso al 70 %, sin corte) solo se estimaba; `presupuesto_ventana.py` (T-511) cubre la ventana de 5 horas, no la facturación.
- Cambio: `motor/herramientas/gasto_facturacion.py` 1.0.0 (fichero nuevo). Lee el informe de uso por `gh api` REST (`/users/<u>` u `/organizations/<o>/settings/billing/usage`) o un JSON exportado (`--json`); suma minutos y USD netos de Actions de la semana lunes-domingo y da el % del tope. Salida 0 bajo el aviso, 1 con aviso o tope, 2 si no se leen los datos (403 del token en la nube: mensaje que remite a `--json`).
- Pruebas: `pruebas/tests/test_t759_gasto_facturacion.py` (datos sintéticos, local). No toca ficheros compartidos, workflows ni el plan.
- PR: pendiente de número.
