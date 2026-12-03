# Fixture de T-709

`paso_descarga_p40_1.11.1.sh`: texto del `run:` del paso «Recuperar ejecución solicitada como fuente transitoria» de `p40-publicacion.yml` 1.11.1
(copia en `legacy/workflows/p40-publicacion_v1.11.1_20261203.yml`, que la imagen de CI no trae). Lo usa `tests/test_t709_p40_respaldo_r2.py`
para comprobar que `tests/_t709.texto` devuelve el paso actual al de la 1.11.1 sin depender de `legacy/`.
