## 2026-12-12 — Operador — revertir el commit de votos de aut08 y aut14

Causa: el P77 de aut08 y aut14 (run 49016414385) añadió `homologacion_sha256` a los MANIFEST y `test_t785_arbol_autonomicas` («reproducen lo publicado byte a byte») dejó main en rojo. Cambio: `git revert` del commit de datos f8113688. Los votos no habían cambiado (solo el MANIFEST). Pruebas: la suite en esta PR.
