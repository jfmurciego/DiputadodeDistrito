## 2026-12-04 — T-727 — `test_t726` deja de fijar el paquete vivo de nac35

Causa: `DatosReales.test_nac35_dos_contratos_de_la_run_solo_difieren_en_la_identidad` comparaba el `package_sha256` del contrato vivo de nac35 con un literal (b8af7854…). El cierre de Las Palmas (b787fcca, run 47272988089) lo cambió a 4774fa9b… y el test falló en `main` y en todas las PR. Es el patrón que T-722 y T-723 prohibieron: los tests no fijan cifras del estado vivo.
Cambio: solo el test (1.0.1, copia legacy de la 1.0.0). El paquete del job se compara con el del propio contrato (sin literal) y el de la acreditada con el de P11 simulado. Se mantienen el reparto 7/1/2, las secciones 589/56/78 (salen del lookup `particiones_insulares_2025.json`, que el cierre no tocó, no de un cierre concreto), «solo difiere `source_identity`» y el control negativo con la 1.0.13. Barrido del resto del fichero: no hay más literales vivos (PAQUETE_P11 es una constante simulada).
Pruebas: el test viejo falla contra `origin/main` (b787fcca) y el nuevo pasa; `test_t726` entero (10) en verde. Catálogo vivo (`--nuevos`); `tiempos_ci.json` sin cambio.
Riesgos: ninguno de motor, workflow ni publicación; no hace falta 00.
