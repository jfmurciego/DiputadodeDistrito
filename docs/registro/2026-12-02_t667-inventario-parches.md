## 2026-12-02 — T-667 — Inventario de parches del motor (D-265)

- Causa: D-265 pide convertir los parches en mejoras de Deslinde. Antes hacía falta saber cuántos hay y cuáles absorbe la formación global exacta (T-666).
- Cambio: `docs/ESTUDIOS/T667_INVENTARIO_PARCHES/INVENTARIO.md`, con 60 entradas: umbrales por territorio, islas, exenciones municipales e históricas, enlaces topológicos, heurísticas de las fases 4 y 5, criterios de Deslinde y configuración muerta. Cada una lleva evidencia (ruta:línea), decisión de origen y clase: 29 a (las absorbe T-666), 22 b (regla real) y 9 c (sobran). Completado tras la revisión del Coordinador (D-197, suelos por distrito, `section_overrides`, Burgos, Ceuta y Melilla).
- Pruebas: solo documentación; no cambia código, contratos ni política.
- Riesgos: ninguno al fusionar. Retirar cualquier entrada a o c exige la decisión del propietario y regenerar desde la fuente.
