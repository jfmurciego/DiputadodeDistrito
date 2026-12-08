## 2026-12-08 — T-757 — Congelar por contenido la base de los contratos de época

**Causa.** El ensayo en seco de la época 47935456806 caía en 0 s con `CONTRATO_BASE_HUELLA_DISTINTA` (nac22): los contratos
`configuracion/historico_epoca/contrato_*.json` fijaban el sha256 de `territorios/nacNN/config/nacNN_2025.yaml`, y el cierre de
campaña 47056274691 (88e29edf6, 03-12) y T-666c/D-268 reescribieron esos ficheros vivos. Las 260 entradas (5 contratos × 52
provincias; 52 ficheros distintos) diferían del fichero vivo.

**Decisión (propietario, 07-12, opción A).** La época se calcula con la política y los puentes originales de la base (techo
1,4/D-83 incluidos); no se re-fija al fichero vivo. Cuatro casos divergen de la política vigente:
- nac22: `population_cap_ratio` 1,4 → 1,15, tolerancia 0,4 → 0,15, excepción de límites retirada (D-268).
- nac35: reparto de particiones 8 → 7 distritos, particiones exentas de suelo y `floor_exception_required` (D-268/D-275).
- nac25 y nac47: `topology_bridges` distintos (Tremp retirado en nac25; exclave 47175 añadido en nac47).
- Los otros 49: solo año 2023→2025, seccionado, hashes y población total (la época los reescribe).

**Cambio.**
- 52 copias exactas (sacadas del historial con `git show`, sha256 verificado) en `motor/configuracion/historico_epoca/bases_congeladas/` (ruta lógica `configuracion/...`, sin reapuntar).
- Los cinco contratos: `contrato_base.ruta` apunta a la copia (el sha256 no cambia), campo `base_congelada` con la declaración; versión
  2011-11 → 1.7.0, el resto 1.4.0, con copia en `legacy/`. `catalogo_preparacion_historico.yaml` regenerado (solo cambia
  `contrato_sha256`, 260 líneas).
- Sin tocar el motor ni `herramientas/`. Huellas M04/M05/motor2/N08 y claves de R2 sin cambios (el sha de la base fijada es el mismo).

**Pruebas.** `tests/test_t757_bases_congeladas.py` (3): 52 copias con su sha, la misma base en los cinco contratos, dato independiente
de nac22 (`ea01c1ca…`) y control negativo (copia alterada → `CONTRATO_BASE_HUELLA_DISTINTA`). `test_t365` sube a 1.4.9 (versiones de
contrato). Local: t365/t599/gobernanza/guardián en verde; los 5 errores `geopandas` de t365 ya existían en `main`.

**Riesgos.** Regenerar un contrato con `herramientas/contrato_historico_epoca.py` volvería a apuntar al fichero vivo; el test lo detecta.
Si #1439 (T-754) mueve `configuracion/`, esta PR se fusiona después.

**Rehecha sobre #1439 (mudanza a motor/).** Contratos y bases bajo `motor/configuracion/historico_epoca/`; las rutas `contrato_base.ruta` son lógicas (se resuelven contra motor/), así que no cambian ni cambian las huellas. La poda de legacy/ (7 copias, 1,2 MB; la de adquirir_fuentes_oficiales v1.5.1 ya no existía en main) deja el árbol neto en 861.569.880 B frente a 861.650.638 B de main. `mudanza.py verificar`: rc 0.
