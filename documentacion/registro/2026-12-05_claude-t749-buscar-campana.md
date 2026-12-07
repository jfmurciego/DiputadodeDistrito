## 2026-12-05 — T-749 — `restaurar_estado_r2.buscar` reconoce el paquete de campaña

**Causa.** Las P00 de campaña registran en `orchestracion/archivo_r2.json` el paquete como `ddd-minimo-<run>-M08-campaign-<run>-<intento>--<ranura>--<territorio>`, pero `buscar()` exigía el nombre exacto `ddd-minimo-<run>-M08`: la P75 daba `SIN_PAQUETE_EN_R2` para aut03 (run 47576125121, 17/19).

**Cambio.** `restaurar_estado_r2` 1.2.0: `buscar(run, estado, manifiesto, territorio=None)` busca primero el nombre exacto; con `territorio` acepta además el nombre de campaña si el sufijo coincide con el territorio (y el campo `territorio` de la entrada, si lo trae) y hay UNA sola entrada (dos → `None`, falla cerrado). Sin `territorio` el comportamiento es el de siempre. `restaurar(..., territorio=)` y `--territorio` lo propagan. `p75_doble_vuelta_r2` 1.5.1 pasa el territorio.

**Otros llamadores revisados.**
- P75 (2 sitios): corregidos (pasan el territorio).
- P40 respaldo M08 (`p40_respaldo_r2.respaldar`): sin cambio a propósito. Su `territorio(root, run)` toma el primero que halla; en un run de varios territorios (47557396352 = aut02/07/12) elegiría uno al azar y restauraría un paquete que no es el publicado.
- P40 respaldo M06 (`buscar(run, "M06-<ns>")`): nombre propio por espacio y comprobación de `territorio`/`artefacto_origen`; sin cambio.
- `catalogo_procedencia._indice_r2`: ya corregido en T-746c.
- `p40-publicacion.yml:624` (`restaurar_estado_r2.py` sin `--territorio`): está en la rama de run simple, donde `terr_de` es siempre vacío; las campañas (`<run>:<espacio>`) salen antes y solo restauran el M06 con `--campana`. No necesita cambio.
- `descargar_artefacto`, `producto_r2`, `localizar_artefacto_durable`: no llaman a `buscar()`.

**Pruebas.** `tests/test_t749_buscar_campana.py` (exacto, campaña, sin territorio, territorio distinto/parcial, territorio declarado distinto, ambiguo, otro estado/run, exacto gana); T-305, T-709, T-418/T-427/T-682 (P75) y gobernanza en verde. Fallan en main igual (sin `pyproj` local): `test_t427…reagregacion_usa_la_composicion_del_run_vigente` y `test_t733…caducado_en_actions…`.

**Riesgos.** Ninguno en 00/huellas: solo herramientas de lectura de R2.
