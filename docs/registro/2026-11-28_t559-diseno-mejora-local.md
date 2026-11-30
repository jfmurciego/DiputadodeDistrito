## 2026-11-28 — T-559 — Diseño de la mejora local exacta dentro de la competición

- Causa: el laboratorio L1 mejora la clave D8 en 6 de 6 territorios, pero fuera del motor, con topes de reloj y 4 hilos.
- Cambio: `docs/ESTUDIOS/T559_DISENO_MEJORA_LOCAL/DISENO.md` (solo diseño): candidato «pulido» tras el exacto, submodelo
  con 1 hilo y tope determinista (12 unidades por etapa, 30·K subproblemas), freno de desvío máximo para Asturias y
  cota de mapas publicados que cambiarían (63 de 71). Criterio de aceptación para la implementación.
- Pruebas: ninguna (documento). Sin cambios en `paquetes/` ni `ddd_motor2/`; no se lanza ni publica nada.
