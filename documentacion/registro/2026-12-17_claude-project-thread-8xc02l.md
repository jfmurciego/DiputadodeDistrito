## 2026-12-17 — T-000 — Filas obsoletas de la cola real de PLAN.md (propuesta al Planificador)

- **Causa.** Verificación contra `main` (ca80e62a) de la cola real de `documentacion/PLAN.md`; el plan solo lo edita el Planificador, por eso esto es una nota y no un cambio del plan.
- **Cerradas, para marcar como HECHAS:** (1) «`main` en rojo por sha de R2 de Galicia»: `main` está en verde, sin checks fallidos en su último commit. (2) T-759 control de gasto con la facturación real: existe `motor/herramientas/gasto_facturacion.py`. (3) Aviso del CERA de Asturias del tema 2: excepción documentada en `asturias_jgpa_2023_vigente.yaml` y en el INDEX/visor (T-736, #1351).
- **Bloqueadas por fuente (no por trabajo):** generales 1977–2008 y Europeas históricas: Interior, web.archive.org, Zenodo y datos.gob.es dan 403 desde la sesión cloud; el Observatorio vasco solo cubre generales desde 2011. Se desbloquean con `SUBIR_RELEASES.sh` ejecutado en el Mac del propietario. Resultados 2026: sin BOE publicado el 17-12 (sumarios del 11 al 17).
- **Pruebas.** Solo documentación. **Riesgos.** Ninguno.
