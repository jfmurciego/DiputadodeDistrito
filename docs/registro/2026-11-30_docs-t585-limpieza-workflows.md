## 2026-11-30 — T-585 — Diseño de la limpieza de los workflows (solo documento)

- **Causa:** 17 workflows con 12.573 líneas, dos con el mismo nombre «P00 Campaña», cuatro con nombre antiguo, un
  listado fantasma en Actions y 526 copias en `legacy/workflows/`, frente a D-129 y D-130 (uno por familia, sin
  parámetros técnicos).
- **Cambio:** solo documentación: `docs/ESTUDIOS/T585_LIMPIEZA_WORKFLOWS/DISENO.md` (tabla por workflow con uso real de
  30 días según la API, veredictos, botones finales, parámetros que salen, borrado en dos olas, regla de poda de legacy,
  orden de 7 PR antes y después de la regeneración, criterios y test de gobernanza) y el requisito D-234: un solo
  «P00 Campaña» visible (6 → 1 por la API), un paso interno que no se puede fundir, parámetros del único botón y
  camino de migración con las fichas de regeneración 1.3.0 y noche 1.1.0.
- **Pruebas:** recuentos de la API REST del 30-11 sobre `main` f049fded; `comprobar_guardian_main.py registro`.
- **Efectos:** ninguno en workflows, motor ni datos; nada lanzado, borrado, publicado ni fusionado. Antes → después
  propuesto: 17 → 13 workflows, 12.573 → ≤ 10.000 líneas, 12 → 6 botones (D-235).
