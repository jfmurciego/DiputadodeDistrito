# Configuración de correo para la orquestación DDD

**Versión:** 1.0.1  
**Anterior:** archivo/legacy/docs/ORQUESTACION/CONFIGURACION_NOTIFICACIONES_CORREO_v1.0.0_20261218.md  
**Cambios 1.0.1:** se retira la mención fija en una issue: ningún workflow la publica ya (el workflow de notificación de lote se retiró en T-149). Auditoría del 18-12-2026 (M-A7-15).

Ningún workflow menciona a `@jfmurciego` en un issue fijo. El único aviso de CI por issue que existe hoy es el de la batería nocturna: el job
`aviso_nocturna` de `.github/workflows/p90-automatico.yml` abre, o comenta, el issue «Batería nocturna de main en rojo» cuando la nocturna no termina en verde.

Una única comprobación manual en GitHub asegura el correo:

1. En GitHub, **Settings → Notifications**, activar el correo para **Participating, @mentions and custom**.
2. Confirmar que la dirección de correo de GitHub está verificada.

No se usan claves SMTP, servicios externos ni secretos del repositorio.
