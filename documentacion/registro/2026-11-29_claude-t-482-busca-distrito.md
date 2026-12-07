## 2026-11-29 — T-482 — Diseño de «Busca tu distrito» por calle

- **Causa:** D-214 aprobó solo el diseño de T-482; el visor no permite localizar el distrito propio por la dirección.
- **Cambio:** `docs/ESTUDIOS/T482_BUSCA_TU_DISTRITO/DISENO.md` (criterios D-216, fuentes con licencia y huella, opciones, diseño,
  aceptación y puntos abiertos) y `medir_callejero.py` (medición de solo lectura del callejero del INE frente a las composiciones
  sección→distrito). Hallazgos: la calle solo hace falta en 47 municipios (35,7 % de la población, índice de 1,02 MB comprimidos); el
  callejero debe ser de la época del mapa; `datos/composicion` no coincide con lo publicado (11 de 52 provincias), el índice debe
  construirse del run publicado.
- **Pruebas:** no hay código de producto; medición ejecutada sobre `caj_esp_072023.zip` y `caj_esp_072026.zip` del INE (sha256 en el documento).
- **Riesgos:** ninguno para lo publicado (no toca visor, motor ni huellas; no requiere 00). Licencia del INE por confirmar antes de implementar.
