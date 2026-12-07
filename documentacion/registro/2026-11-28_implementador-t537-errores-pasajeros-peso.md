## 2026-11-28 — T-537 — Mapa: un corte de red ya no dice «sin distrito certificado» y el peso tiene techo en la CI

- Causa (F-7 y F-8 de T-509): una provincia cuya petición fallaba entraba en `districtFailures` y no se reintentaba; el aviso decía «Provincias sin
  distrito certificado», falso si el fallo era de red. Ningún `fetch` tenía límite de tiempo. Y el tope de peso de D-192 no estaba en ninguna prueba
  (el JS propio pasó de 81 a 113 KB en seis días).
- Cambio: `visor/v4/mapa/explorar.js` 1.8.0 (copia de la 1.7.0 en `legacy/visor/v4/mapa/explorar_v1.7.0_20261126.js`). Toda petición pasa por `pedir()`,
  con límite de 20 s también al leer el cuerpo; red, tiempo agotado, 5xx, 408 y 429 llevan `red=true`. Esos fallos van a `D.districtRetry` (provincias)
  o `DVD.red` / `DVD.errorRed` (doble vuelta), se avisan aparte («No se han podido cargar (red o servidor, no es que falten): … (motivo)») con un botón
  «Reintentar» que los olvida y vuelve a pintar. Lo que no está publicado (HTTP 404, sin producto, huella que no coincide) sigue como antes. Sin cambios en HTML, CSS ni datos.
- Pruebas: `tests/test_visor_v4_explorar_red.js` (+ envoltorio `.py`): `fetch` falla una vez → aviso sin «certificado» y, tras «Reintentar», la provincia se
  pinta; petición colgada → un solo temporizador de 20000 ms que, al cumplirse, avisa «sin respuesta en 20 s» y ofrece Reintentar; un 404 sigue siendo
  «sin distrito certificado» sin botón. Falla con la 1.7.0. `tests/test_visor_v4_peso.py`: techo de 470.000 B comprimidos (zlib 9) sobre lo que carga `mapa/`
  (hoy 465.737 B); 30 KB de más en `explorar.js` lo ponen en rojo. Entra solo en el job `web` (`test_visor_v4*.py`).
- Riesgos: el techo solo baja; subirlo exige decisión del propietario. Solo web: sin M04/M05, política ni huellas; no hace falta ninguna 00 ni P40. Fuera de esta
  tarea y pendiente del propietario (amplía D-101): enviar los errores del visor a un contador propio y `window.onerror`.
