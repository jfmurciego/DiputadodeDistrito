## 2026-12-01 — T-625 — P20 verifica los bytes del paquete de fuentes contra su digest

- Causa: la 00 antigua comprobaba con `consumir_par_fuentes_legislatura` que el paquete territorial casaba con el digest del
  recibo; en P20 (`p20-distritos.yml`, paso «Resolver paquete territorial preparado») el paquete se bajaba ya extraído con
  `gh run download`, se validaba su contenido y nunca se comparaba el sha256 de los bytes con `source_package_artifact_sha256`.
  Con `CHECKPOINT_RUN_ID` el paso salía con 0 sin verificar nada.
- Cambio: P20 1.0.4 (copia 1.0.3 en `legacy/workflows/`). Nueva `herramientas/verificar_bytes_paquete.py` 1.0.0: baja el ZIP
  del artefacto por REST, compara su sha256 con el digest esperado (`source_package_artifact_sha256`; sin él, el que GitHub
  registró) y solo entonces lo extrae; si no casan, el paso sale con 52 sin probar otro candidato. Con checkpoint, el paquete
  declarado se verifica igual antes de salir con 0 (salidas vacías, como antes). `consumir_par_fuentes_legislatura` no tenía
  una función de bytes reutilizable (la 00 comparaba el digest en pasos de shell), por eso la herramienta nueva.
  Revisión del Coordinador: un paquete explícito sin digest sale con 52 (SOURCE_PACKAGE_DIGEST_REQUIRED); el digest verificado pasa
  por `entrada` (`source_package_artifact_sha256`) al motor, cuyo paso «Recuperar datos territoriales preparados» ya no usa
  `gh run download`: verifica los bytes con la misma herramienta antes de extraerlos (52 si no casan).
- Pruebas: `tests/test_t625_p20_bytes_paquete.py` ejecuta el paso real bajo `bash -eo pipefail` con un `gh` falso: alterado → 52,
  checkpoint con alterado → 52, correcto → 0, explícito sin digest → 52, motor con alterado → 52 sin extraer y motor
  con correcto → usa los bytes verificados (y control negativo); con la 1.0.3 fallan 4 de 5. Equivalencias con copias
  congeladas: `tests/_t625.deshacer` encadenado en `tests/_t379_3b.deshacer`. Plan en seco de nac43 idéntico (sha256).
- Poda: `legacy/workflows/andalucia-and05-m04-sweep_v1.0.0.yml` (no citada) para seguir en 225.
- Riesgos: P00 (job `acreditar`) y la 00 antigua llaman a P20 por `params` sin `source_package_artifact_sha256`: el motor verifica
  contra el digest registrado por GitHub, con aviso (pasarlo es de T-591b). Con checkpoint y sin paquete declarado (vía manual)
  no hay nada que verificar: el motor no consume el paquete.
