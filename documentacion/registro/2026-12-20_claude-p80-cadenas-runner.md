## 2026-12-20 — T-522 — P80: la competición del motor 2 en el runner con CPython 3.13.18 (borrador)

- **Causa.** «Dependencias de las cadenas» falla en P80 «motor vigente» (run 48954077607): `requirements-ensemble.lock` pide scipy 1.18.1 (Python >= 3.12) y la imagen es CPython 3.11.13. P20 hace la competición (paso «P26 competición del motor 2») en el runner con 3.13.18 y `requirements.lock`.
- **Cambio.** `p80-verificacion-motor.yml` 1.7.0: setup-python 3.13.18, `requirements.lock`, `p80_cadenas.sh`, `competir` e indicadores en el runner; entradas y M01-M05 siguen en la imagen. Sin tocar locks.
- **Pruebas.** Fallan 3 pruebas de T-697 (`test_sin_setup_python_ni_pip_ni_motor_en_el_runner`, `test_ningun_paso_de_p80_ejecuta_el_motor_fuera_de_la_imagen`, `test_los_pasos_fuera_de_la_imagen_de_otros_workflows_estan_en_la_tabla`), que fijan por diseño (D-284) que P80 no ejecuta el motor fuera de la imagen. No se han tocado. Fallo previo en main: `test_cli_comparar_codigos_de_salida`.
- **Riesgos.** Cambia el entorno de P80 respecto a D-284; hay que decidir si se relaja esa guarda (y su tabla) o si se prefiere otra salida. No se ha ejecutado el workflow.
