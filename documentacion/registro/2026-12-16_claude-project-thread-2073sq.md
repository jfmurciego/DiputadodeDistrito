## 2026-12-16 — P03 — Histórico de generales 1977-2008: adaptador nacional y guion de subida

Causa: del histórico de generales solo están 2011-2023 (vía Observatorio) y 2023 por mesa de Interior; faltan diez convocatorias (1977, 1979, 1982, 1986, 1989, 1993, 1996, 2000, 2004, 2008) y la nube no alcanza Infoelectoral (403 del proxy; Interior rechaza runners).

Cambio: `motor/herramientas/adaptador_infoelectoral_generales.py` (nuevo) convierte cualquier ZIP `02AAAAMM_MESA.zip` en un CSV por provincia (formato de `fuente_infoelectoral_mesas`) con `MANIFEST.json`, sin contrato por provincia; aparta el CERA y falla cerrado ante mesas duplicadas, votos que no suman o siglas ausentes. `datos/fuentes/infoelectoral_generales_historico/SUBIR_RELEASES.sh` (nuevo) baja los diez ZIP desde el Mac del propietario, comprueba el formato, los lee con el adaptador y crea los releases `fuente-infoelectoral-02AAAAMM`.

Pruebas: 5 tests con ZIP sintético y uno contra el espejo real de 2023 (52 provincias, 60 314 mesas; Huesca da 286 secciones, 403 mesas, 117 735 votos a candidaturas, 1 213 blancos, 1 242 nulos y 120 190 votantes, igual que su contrato). El formato anterior a 2008 no está comprobado: sin los ZIP reales no se sabe si el ancho fijo es el mismo. No se ha lanzado ni publicado nada.
