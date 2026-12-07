## 2026-12-02 — T-645 — MANIFEST de comunidad de aut03 y corrección del tema 13 del tablero

- Causa: aut03 (Asturias) solo tenía el MANIFEST por elección (`202305/`, nivel municipio), sin el de comunidad que tienen las demás en verde. El tablero decía que el fichero de Castilla-La Mancha 2023 había desaparecido.
- Cambio: `aut03/MANIFEST.json` derivado con `doble_vuelta_votos_aut.py --comunidad-manifest` (v1.1.0, copia en legacy) del de 202305: 520 466 votos repartidos sin pérdidas y 7 034 votos ausentes declarados fuera de distritos (defecto 0,013335). `ok` con la regla de cuadre_autonomico (defecto > 0,005 → no cuadra). Test que lo compara, lo regenera y vigila el tope. `docs/ESTADO.md` tema 13: el fichero de Castilla-La Mancha sí está en `main` (sha256 `6d44efc5…`; lo que desapareció es la fuente oficial del portal); semáforo 🟡, 14 de 19 en verde.
- No hecho: filas de Ceuta y Melilla en `configuracion/calendario_autonomicas.csv` (sin fuente oficial con sha256 localizada; el calendario lo genera `calendario_autonomicas.py` y `test_calendario_autonomicas` exige 17 comunidades sin ellas).
- Pruebas: tests de contrato y de calendario.
- Riesgos: ninguno para la regeneración; no toca p10, p20, p30 ni p00-cadena.
