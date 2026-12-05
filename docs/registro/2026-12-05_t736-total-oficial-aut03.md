## 2026-12-05 — T-736 — aut03: total oficial con fuente y sha256 en el MANIFEST (parte sin decisión)

- Causa: el MANIFEST de aut03 salía `ok=false` por «sin total oficial independiente» (`total_oficial=null`) aunque el dato está en el repositorio. El 1,33 % no es un defecto D-17: es el peso del CERA (7 034 / 527 500 = 0,013335) y el CERA queda exento de D-17.
- Cambio: `aut03/202305/MANIFEST.json` lleva `cuadre.total_oficial` = 527 500 y `total_oficial_fuente` = `fuentes/sadei_asturias_2023/190426_votos_2023.csv` con sha256 `197045e1…f248f06` (fila «ASTURIAS» de SADEI 190426). `aut03/MANIFEST.json` regenerado con `doble_vuelta_votos_aut.py --comunidad-manifest`: defecto 0,0, CERA 1,3335 % del total (informativo), `hasta_2_por_ciento` pasa.
- Efecto: aut03 sigue `ok=false`: faltan censo y votantes del CERA (`no_negativo`, `participacion_menor_que_mesas`) y el documento oficial de exclusión (`exclusion_documentada`), D-274. Asturias sigue 🟡.
- No hecho (espera la elección A/B del propietario sobre la decisión del 05-12, PR #1349): campo de excepción, INDEX de `publicar_doble_vuelta.py`, aviso del visor.
- Pruebas: `tests.test_doble_vuelta_votos_aut` (aut03 con total oficial y sha256 literales, defecto 0,0, CERA 0,013335; `test_reproducible_aut03` regenera y compara).
- Riesgos: ninguno para motor, p10, p20, p30 ni p00-cadena; no cambia huellas. El MANIFEST por elección es dato de entrada de la herramienta (no la regenera ningún adaptador); si se rehace con la CLI, hay que volver a poner `total_oficial` y su fuente.
