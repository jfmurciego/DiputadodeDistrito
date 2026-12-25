# País sintético «Cuadrícula» — DATOS INVENTADOS

Fixture de pruebas (M-A9GOB-17). **«Cuadrícula» no existe**: sus 3 regiones, 12 distritos administrativos, 240 celdas y sus
habitantes son inventados por `generador.py` con una semilla fija, sin relación con ningún territorio real. No usar para nada que no
sea probar el motor. Cada fichero que escribe el generador lo declara (`sintetico` en el GeoJSON y en el contrato).

- `generador.py`: escribe el país (`python generador.py CARPETA [nativa|clave_espanola]`) con los mismos bytes en cada ejecución.
- `nativa`: clave de 7 caracteres 1+2+4 con letras y cifras (`A01C005`), columnas `REGION`, `DISTRITO_ADM`, `CELDA_ID`, `HAB`.
- `clave_espanola`: las mismas celdas con una clave de 10 cifras 2+3+5 (el único camino que hoy recorre M01-M06 entero).
- Las pruebas son `pruebas/tests/test_pais_sintetico_m01_m06.py`.
