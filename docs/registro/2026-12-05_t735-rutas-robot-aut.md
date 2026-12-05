## 2026-12-05 — T-735 — RUTAS_ROBOT admite las rutas YAML de la preparación territorial de aut01..aut19

- **Causa.** P00 47367120519 («Desde el principio», aut18 Ceuta y aut19 Melilla): «Registrar fuentes territoriales preparadas» (P11)
  salió con CAPTURA_RUTA_NO_ROBOT al capturar `territorios/aut18/config/aut18_2025.yaml`. No es una regresión de #1205 (T-598b): entre
  376824f y 3981210 no cambian `promover_catalogo_tras_preparacion.py`, `campana_registro.py`, `campana_estado.py` ni
  `p90-automatico.yml`. T-612b (D-249) amplió RUTAS_ROBOT solo a nac01..nac52 y ninguna autonómica había pasado por la P00 de campaña desde
  entonces. Pasar por `configuracion/catalogo_preparacion.yaml` no era una vía: el cierre (`plan_cierre`) exige RUTAS_ROBOT también para
  esos ficheros y el catálogo solo lleva estado.
- **Decisión.** Orden del propietario en el chat de la tarea, 05-12: «Autorizo ampliar RUTAS_ROBOT a las autonómicas aut01–aut19, con la
  misma forma que las provincias, test y ensayo de Ceuta en CI».
- **Cambio.** `p90-automatico.yml` 1.8.3 (copia en `legacy/workflows/p90-automatico_v1.8.2_20261205.yml`): RUTAS_ROBOT añade
  `territorios/aut(01..19)/config/(aut\6_2025|fuentes_oficiales).yaml` (la retrorreferencia ata el NN del nombre al de la carpeta) y
  `territorios/aut(01..19)/evidencia/fuentes_territoriales/2025/<sha256>/<run>/fuentes_oficiales.yaml`. RUTAS_ROBOT_CON_PRUEBAS (T-637)
  sigue haciendo que un push de robot con contrato o declaración corra la batería completa. `tests/_t735.py` deshace la ampliación para las
  comparaciones congeladas y lo encadena `tests/_t583.deshacer`. `test_t612b_rutas_robot` 1.1.0 (copia en legacy): aut09 ya no es ruta
  rechazada; el control negativo pasa a aut20.
- **Pruebas.** `tests/test_t735_rutas_robot_aut.py` (nuevo): siete rutas admitidas y dieciséis vecinas rechazadas (Python y `grep -vE` del
  job `cambios`), `plan_cierre` con control negativo, y el ensayo de la captura de P11 de aut18 con git real (contrato y declaración
  reescritos, evidencia nueva: sin CAPTURA_RUTA_NO_ROBOT; con una ruta ajena o con aut20 sigue fallando). Sin estado vivo.
  Todos los tests que leen p90 y test_gestor_campanas_2 pasan en local.
- **Riesgos.** Un robot que solo toque esas rutas de una autonómica entra con guardián y batería completa por T-637 (no más laxo que nac).
  No cambia huellas de motor ni de fuentes: la 00 de aut18/aut19 se relanza «Desde el principio» (lo pide el Operador).
- **Legacy.** Con `main` fusionado, `legacy/workflows` quedaba en 226 (límite 225 de `test_t585`). Se retira `g10-control_v1.1.0.yml`
  (ningún fichero vivo ni test la cita; fila con sha256 en `legacy/INDICE_RETIRADOS.tsv`, recuperable del historial de git).
