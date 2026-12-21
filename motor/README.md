# Motor

motor — el programa que dibuja los distritos y cuenta los votos.

Reúne el código, la configuración y los territorios con los que se calculan los distritos.
El dibujo de los distritos nunca depende de los resultados electorales: los votos se cuentan después.

## Capas del motor y versiones reales

La versión de cada fichero es la que declara su cabecera (`VERSIÓN:`), no la que escriben los informes de las corridas, que pueden llevar otra etiqueta.
La tabla la regenera `python motor/herramientas/mapa_vivo_muerto.py --escribir-readme` y la comprueba `pruebas/tests/test_mapa_vivo_muerto.py`.
Qué ficheros de las capas son alcanzables desde producción, solo desde pruebas o desde ninguna parte: `python motor/herramientas/mapa_vivo_muerto.py`.

<!-- mapa-capas:inicio (lo regenera motor/herramientas/mapa_vivo_muerto.py --escribir-readme; no editar a mano) -->

| Capa | Fichero | Versión (cabecera) |
| --- | --- | --- |
| M04 | `motor/modulos/04_generar_semillas.py` | 7.8.0 |
| M04 | `motor/ddd_core/m04_administrative_atomic_groups.py` | 1.0.0 |
| M04 | `motor/ddd_core/m04_closed_target_cores.py` | sin cabecera de versión |
| M04 | `motor/ddd_core/m04_formacion_global.py` | 1.4.1 |
| M04 | `motor/ddd_core/m04_overcap_residual_relief.py` | 1.1.0 |
| M04 | `motor/ddd_core/m04_partition_contract.py` | sin cabecera de versión |
| M04 | `motor/ddd_core/m04_seed_engine.py` | 7.6.8 |
| M04 | `motor/ddd_core/m04_seed_engine_v7410.py` | 7.4.19 |
| M04 | `motor/ddd_core/m04_seed_engine_v7411.py` | 7.4.11 |
| M04 | `motor/ddd_core/m04_seed_engine_v7412.py` | 7.4.13 |
| M05 | `motor/modulos/05_optimizar_distritos.py` | 7.8.9 |
| M05 | `motor/ddd_core/m05_atomic_output.py` | sin cabecera de versión |
| M05 | `motor/ddd_core/m05_opt_engine_v741.py` | 7.4.8 |
| M05 | `motor/ddd_core/m05_population_repair.py` | 1.8.1 |
| M05 | `motor/ddd_core/m05_private_annealing.py` | 1.1.0 |
| M05 | `motor/ddd_core/m05_swap_polish.py` | 1.0.2 |
| GerryChain | `motor/ddd_core/m05_gerrychain_engine.py` | 1.4.0 |
| GerryChain | `motor/ddd_core/m05_gerrychain_strategy.py` | 2.2.0 |
| GerryChain | `motor/ddd_ensemble/__init__.py` | 1.0.0 |
| GerryChain | `motor/ddd_ensemble/candidate_metrics.py` | sin cabecera de versión |
| GerryChain | `motor/ddd_ensemble/ensemble_assembler.py` | sin cabecera de versión |
| GerryChain | `motor/ddd_ensemble/ensemble_plan.py` | sin cabecera de versión |
| GerryChain | `motor/ddd_ensemble/gallery.py` | sin cabecera de versión |
| GerryChain | `motor/ddd_ensemble/graph_preparation.py` | 1.1.0 |
| GerryChain | `motor/ddd_ensemble/prepared_bundle.py` | sin cabecera de versión |
| GerryChain | `motor/ddd_ensemble/runner.py` | sin cabecera de versión |
| GerryChain | `motor/ddd_ensemble/statistical_quality.py` | sin cabecera de versión |
| Deslinde | `motor/paquetes/deslinde/pyproject.toml` | 1.7.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/__init__.py` | 1.7.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/__main__.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/adaptadores.py` | 1.2.1 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/api.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/calidad.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/candidatos.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/competicion.py` | 1.8.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/componentes.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/contrato.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/entradas.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/exacto.py` | 1.2.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/exenciones.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/exhaustivo.py` | 1.1.1 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/formacion.py` | 1.2.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/informe.py` | 1.2.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/naturalidad_clave.py` | 1.3.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/ponderado.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/pulido.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/semilla.py` | 1.2.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/tablas.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/territorio.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/reglas/__init__.py` | sin cabecera de versión |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/reglas/cota.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/reglas/criterios.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/reglas/enumerar.py` | 1.3.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/reglas/estado.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/reglas/evaluar.py` | 1.2.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/reglas/metodo.py` | 1.0.0 |
| Deslinde | `motor/paquetes/deslinde/src/deslinde/reglas/modelo.py` | 1.1.1 |

<!-- mapa-capas:fin -->
