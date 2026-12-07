## 2026-12-01 — T-591a-1 — Paridad histórica de «P00 Campaña» con el Gestor

- **Causa:** para retirar el Gestor (T-591a-2), la P00 nueva (`p00-campana.yml`) tenía que hacer lo que hizo el Gestor
  en los últimos 30 días. Seis ejecuciones del Gestor fueron históricas (08-09/11: generales 2019-11 dos veces, 2019-04,
  2016, 2015 y 2011; API de ejecuciones de `gestor-campanas.yml`), y la P00 nueva solo ofrecía «legislatura vigente».
  Los históricos no se descartan porque los necesitan los mapas por época (D-241, Planificador).
- **Cambio:** `p00-campana.yml` 1.2.0 (copia de la 1.1.0 en `legacy/workflows/`). «Elección» admite «generales 2019-11»,
  «generales 2019-04», «generales 2016», «generales 2015» y «generales 2011». Con una de ellas no hay semáforo ni cadena.
  El job «Plan del histórico» hace el mismo plan en seco que el Gestor (`gestor_campanas_2.py`, tipo nacional, mapa 407,
  sin publicar; «congreso» equivale a «todos» y una comunidad, a sus provincias). Con «Comprobar y lanzar» desde `main`,
  «Histórico prueba» y las dos tandas «Histórico» ejecutan el paso A por provincia (`historico_campana.py`), con los
  mismos artefactos que el Gestor (`ddd-historico-<clave>-<territorio>`, 90 días). Esos tres jobs llevan `GH_TOKEN` como en el Gestor: `historico_campana.py` baja con él el blob M06, y sin él la API va anónima (60 por hora) y las tandas darían DESCARGA_FALLIDA (revisor, FAIL de 0da41d6). «resultado» cuenta esos jobs, así
  que la IA de cierre de P90 sigue disparando por nombre. Con «legislatura vigente» el workflow es idéntico a la 1.1.0:
  `tests/_t591a.deshacer` lo devuelve exacto. No se tocan `p00-cadena.yml`, la puerta, P90 ni P70.
- **Pruebas:** `tests/test_t591a_paridad_historica.py` (nuevo) ejecuta bajo `bash -eo pipefail` el bloque real del plan
  para las seis ejecuciones de 30 días (clave y territorios), «congreso» = «todos», comunidad → provincias y «Solo
  comprobar» sin salidas. También ejecuta la rama histórica de «resultado». Controles negativos: fuera de `main` (21),
  publicar «sí», código inexistente y tandas en rojo. `CredencialesPasoA` comprueba que cada job histórico da uno de los tokens que lee el paso A, con un control negativo. Se ajustan `test_t379_3_p00_yaml` (opciones),
  `test_t379_3c_manifiesto` (deshace T-591a-1) y `test_artefactos_ci_cuota` (P00 clasificada como producción). Para no
  pasar de 225 copias se poda `legacy/workflows/p00-campana_v1.0.1_20261120.yml`, que ningún test, herramienta ni
  documento cita. Plan en seco local de nac43 con «generales 2019-11»: clave 201911, lote de prueba nac43.
- **Riesgos:** es un cambio en P00 sin campaña real del camino histórico. La primera ejecución con «Comprobar y lanzar»
  debería ser una provincia (p. ej. nac22). `no-automerge`.
