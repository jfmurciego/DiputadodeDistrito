## 2026-12-18 — Auditoría — Verificador de terceros de lo publicado, fase 1 (M-A4CERT-09)

- **Causa.** H-A4CERT-10: no existía ningún verificador que un tercero pudiera ejecutar sobre lo publicado. El independiente
  (`verificar_independiente_m03_m06.py`) lee el grafo del productor, cubre 3 territorios, no está en CI y no mira `datos/abiertos/`.
- **Cambio.** `motor/herramientas/verificar_publicado.py` 1.0.0 (fichero nuevo, solo biblioteca estándar, sin importar nada del motor,
  sin red): dado el paquete público de un territorio comprueba (i) existencia y sha256 de los ficheros del INDEX, (ii) K en todas las
  fuentes y cada sección en exactamente un distrito (composición del repositorio con su manifiesto), (iii) población recalculada frente a
  la publicada y dentro del suelo y el techo que declara el propio producto (las exenciones se listan como «no verificable»), (iv)
  contigüidad con adyacencias si se aportan («no verificable: adyacencias no publicadas» si no) y (v) coherencia y suma de los
  resultados. Salida PASS/FAIL/NO VERIFICABLE por comprobación y global con rc 0/1/2 (3 = uso), `--json`. Falla cerrado.
  `documentacion/VERIFICAR_PUBLICADO.md` 1.0.0 (tabla «comprobación → verificable hoy / no»; fase 2 = publicar adyacencias y votos por
  partido y sección, decisión del propietario). No se publica ni se cambia ningún dato; no toca criterios del motor.
- **Pruebas.** `pruebas/tests/test_verificar_publicado.py` (34 tests, ~1,5 s): producto sintético con la estructura de `datos/abiertos/`
  que da PASS; rechaza sección eliminada, población alterada, ficheros con otro sha256 o ausentes, K incorrecto, sección repetida,
  distrito sin secciones, distrito que cruza provincia, población bajo suelo y sobre techo, distrito no contiguo (con adyacencias),
  votos que no suman e INDEX alterado; falla cerrado ante INDEX ilegible, rutas fuera del directorio o error interno; AST sin imports
  fuera de la stdlib; ejecución en directorio limpio con `python -I`; los 52 territorios reales de `datos/abiertos/` no dan FAIL.
  Mutación del propio verificador (33 mutantes de código en copia): 33 detectados. Sobre el producto real de Álava (GeoJSON
  reconstruido del blob, sha256 coincidentes) los mutantes de la auditoría aplicables a lo publicado (M2a, M3, M4, M5b/c, M6, M8, M9,
  ficheros alterados, votos) se rechazan y M1 queda «no verificable» sin adyacencias. Módulo registrado en
  `pruebas/tests/catalogo_vivo_modulos.json` (`modulos_catalogo_vivo.py --nuevos`).
- **Riesgos.** Texto de la documentación a revisar por el propietario. El veredicto global es «no verificable» (rc 2) para todo
  territorio real mientras no se publiquen las adyacencias. La composición se lee del repositorio, no del paquete.
- **Huellas.** Ninguna: fichero nuevo fuera de los cierres de M04/M05/M06 y de las huellas del motor; P00 no necesita cambiar de modo.
