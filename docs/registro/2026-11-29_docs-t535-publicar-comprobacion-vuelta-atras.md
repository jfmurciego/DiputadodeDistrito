## 2026-11-29 — T-535 — Publicar con comprobación y vuelta atrás (solo diseño)

- **Causa:** T-509, hallazgos F-3 y F-4 (D-217): el caso del 26-11 (`INFORME_SHA256_DISTINTO`) solo se detecta tras
  `deploy-pages`; nadie comprueba la web pública; no hay vuelta atrás de una publicación (más de 40 min).
- **Cambio:** `docs/ESTUDIOS/T535_PUBLICAR_CON_COMPROBACION_Y_VUELTA_ATRAS_2026-11-29.md`: comprobación de la promoción
  antes de desplegar, `version.json` del sitio comprobado en la dirección pública, opción «Volver a la anterior» de P40
  (re-despliega el artefacto anterior byte a byte, sin reconstruir; retención de 14 días), cambios de P40 1.8.0 → 1.9.0 y
  criterio de aceptación. Solo documentación: sin código, workflows ni ejecuciones.
- **Verificación (30-11):** dos datos de memoria revisados. Caché de Pages ≈10 min: no acreditable (la documentación solo
  fija el tiempo de despliegue de 10 min, `github-pages-limits.md:24`): se quitó la cifra y el primer run la mide. Almacén de Actions:
  cuotas por plan y facturación por GB-hora verificadas; `retention-days` por defecto 1 verificado en `action.yml`; tarifa y plan
  de la cuenta, no acreditables desde la nube. Las tres preguntas al propietario van al principio del estudio.
- **Pruebas:** no aplica (diseño). Citas contra `origin/main` 23afb06e.
- **Riesgos:** ninguno al fusionar. La implementación cambia publicación y CI: espera la aprobación del propietario (D-216).
