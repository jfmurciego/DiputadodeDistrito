## 2026-12-01 — T-626 — Con el par fallido, el territorio no sigue a la puerta 03 ni a P30

- Causa: en la cadena 1.3.0 (T-591b) el par incompatible deja el mapa sano y lo electoral pendiente, pero un fallo del
  job `par` (exit 60 a 67) no: `par` no está en OBLIGATORIOS de «Cerrar P10», el territorio salía sano y seguía a la
  puerta 03 y a P30 sin par acreditado.
- Cambio: `p00-cadena.yml` 1.4.0. El paso «Parte electoral pendiente» de «Cerrar P10» trata también `par` en failure
  (con el electoral activo) como mapa sano y electoral pendiente (TERRITORIAL_READY_PAIR_FAILED); salta puerta 03, P30 y
  puerta 04 y cierra P30 por `cerrar_territorial`, como en el par incompatible. No se aparta el territorio y `par` sigue
  fuera de OBLIGATORIOS. Sin electoral, o con `par` saltado o cancelado, nada cambia.
- Tests: `tests/test_t626_par_falla.py` (el paso real `par` con exit 61 y 60-67; con exit 0; los pasos de shell y los
  `if` de puerta 03, P30 y cierre, bajo `bash -eo pipefail`; la 1.3.0 de legacy falla el caso).
- Pruebas: plan en seco de nac43 sin cambios (el job `plan` es idéntico a la 1.3.0; el resto de jobs, también salvo
  «Cerrar P10»). Copia en `legacy/workflows/p00-cadena_v1.3.0_20261201.yml` (límite de 225).
- Riesgos: un fallo de `par` ya no aparta el territorio: queda visible solo en el aviso del paso y en la huella
  `electoral` del manifiesto; el electoral se retoma con la recuperación de P00 Campaña.
