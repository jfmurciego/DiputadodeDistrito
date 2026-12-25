## 2026-12-17 — Motor de mapas — Comparación de los parches con el publicado por huella de resultado

- **Causa.** El registro durable de las ramas de medición cae en el entorno `publicacion` y la comparación A/B quedaba abierta.
- **Cambio.** `RESULTADOS_MEDICION_PARCHES.md`: veredictos A/B de 7 runs comparando la huella del ganador (log del job P26) con `huella_resultado` del mapa publicado.
- **Pruebas.** Solo documentación.
- **Riesgos.** Una huella distinta puede ser deriva del motor y no efecto del parche: falta un run de control.
