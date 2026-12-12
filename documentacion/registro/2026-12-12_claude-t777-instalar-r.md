## 2026-12-12 — T-777 — P80 comparativa: instala R y redist

- Motivo: la comparativa salió con redist NO_DISPONIBLE en las cinco provincias (sin Rscript en el runner). El propietario dijo «adelante» a meter R.
- Cambio: `p80_comparativa.sh` 1.2.0: con `COMPARATIVA_INSTALAR=1` instala R (apt) y el paquete `redist` (CRAN) si faltan; si falla avisa y redist sigue como NO_DISPONIBLE, sin romper el paso. El workflow no cambia.
- Límite: `redist_smc.R` nunca se ha ejecutado de verdad; un fallo suyo saldrá como «redist falló (código N)» en la fila. El job tarda más (instalación de redist desde fuente).
- Efectos: sin 00; solo lectura de R2; no escribe en R2 ni en main.
