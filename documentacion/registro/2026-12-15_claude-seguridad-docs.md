## 2026-12-15 — T-551 — Lista de verificación de GitHub con estado real y diseño de T-550, T-552 y T-554

- **Causa.** D-307 (a): los ajustes de GitHub los aplica el propietario esta semana con la guía; hacía falta saber cuáles siguen pendientes y qué queda de T-550, T-552 y T-554 (el plan los da por pendientes, pero el código principal ya está en `main`).
- **Cambio.** Solo documentación: fichero nuevo `documentacion/SEGURIDAD_T550_T552_T554_Y_LISTA_GITHUB.md` (1.0.0) con una lista de 10 pasos con enlace y estado observado por API REST de solo lectura (pendientes: solo squash, exigir PR en `proteger-main`, bypass de administrador, regla sobrante `Restrict Deletions`, secret scanning y Dependabot; entornos, permisos de Actions y colaboradores sin verificar por el 403 del proxy) y un diseño corto por tarea, con lo que toca ficheros de autoridad y las decisiones de Jesús. El informe T-509 no estaba disponible. No se aplica nada ni se toca código, `.github/` ni `PLAN.md`; `GUIA_AJUSTES_GITHUB.md` queda igual.
- **Pruebas.** Guardián de registro y cabeceras en local.
- **PR/run.** Esta PR.
