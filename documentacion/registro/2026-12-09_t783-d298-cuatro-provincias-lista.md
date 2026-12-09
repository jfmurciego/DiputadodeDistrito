## 2026-12-09 — T-783 — León, Lugo, Orense y Asturias pasan a LISTA en 2011-11 (D-298)

**Causa.** D-298 (propietario, 09-12, «sí a las 4»): con el reparto de T-780 y el Censo 2011 de T-781, los ensayos en seco de nac24, nac27, nac32 y nac33 dan 0 votos perdidos, escaños OK y contraste con el BOE OK (runs 48236249313, 48236721404, 48237115470 y 48237507597). nac03 (Alicante) sigue apartada: falla en M04 porque el municipio 03014 no es conexo.

**Cambio.** `contrato_2011_11.json` 1.8.0: 24, 27, 32 y 33 de APARTADA_VOTOS a LISTA (se quita su `votos_sin_asignar`; copia anterior en `archivo/legacy/`). `contrato_historico_epoca.py` 1.6.5: `LISTAS_POR_D298`, `apartadas_por_votos` ya no las aparta (solo queda la 03). Catálogo `catalogo_preparacion_historico.yaml` regenerado con su herramienta. `test_t399_sin_poblacion` 1.3.3: nota de D-158 «sustituida para 24, 27, 32 y 33 por D-298».

**No cambia.** M04, M05, huellas y bases congeladas (D-296); D-70; PUERTA; criterio de validez. No lanza nada: el Operador lanzará el run real de 2011-11 solo para esas 4.

**Pruebas.** `test_t399_sin_poblacion` (solo la 03 apartada, las 4 en LISTA, 51 LISTA + 1 APARTADA_VOTOS) y gobernanza.
