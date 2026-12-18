#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: territorio sintético para probar el validador de producción y el verificador independiente (ayudante de tests)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Territorio de 36 secciones, K=6, dos provincias
FECHA: 2026-12-18
ESTADO: vigente
CAMBIOS: fichero nuevo (auditoría 18-12, M-A4CERT-02/03/04).
MOTIVO: reproducir en CI, sin datos reales ni red, los planes inválidos que la auditoría fabricó sobre Aragón, y probar cada
  comprobación del validador con un contrato completo.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: cuadrícula 6x6 de secciones de 1 km (EPSG:25830) en dos provincias (filas 0-2 «01», filas 3-5 «02»); K=6 distritos de
  6 secciones (bloques de 3 filas x 2 columnas) y 1.000 habitantes cada uno (suelo 0,8, techo 1,75, tolerancia 0,12). Cada sección es
  su propio municipio salvo cuatro pares verticales (municipios pequeños que no se pueden partir). Escribe las entradas, ejecuta M06
  real en proceso (o emula sus salidas cuando M06 aborta) y deja el contrato listo para `validar_ejecucion.py`.
"""
from __future__ import annotations

import contextlib
import csv
import importlib.util
import io
import json
import os
import shutil
import sys
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[2]
FILAS, COLUMNAS, K, POBLACION_DISTRITO = 6, 6, 6, 1000
# población por posición dentro del bloque de 3 filas x 2 columnas (suma 1000)
POP_BLOQUE = {(0, 0): 170, (0, 1): 170, (1, 0): 170, (1, 1): 170, (2, 0): 150, (2, 1): 170}
# municipios de dos secciones (vertical): (fila, columna) de cada par; el resto son municipios de una sección
PARES = [((0, 0), (1, 0)), ((0, 1), (1, 1)), ((3, 0), (4, 0)), ((3, 2), (4, 2))]
CAMPOS = ["CUSEC_KEY", "CUSEC", "CUMUN", "NMUN", "CPRO", "NPRO", "CUDIS", "POP_2025", "district_id"]


def _cargar(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def m06():
    """Módulo real `motor/modulos/06_consolidar_distritos.py` (el nombre empieza por cifra: se carga por ruta)."""
    if "_m06_sintetico" not in sys.modules:
        sys.modules["_m06_sintetico"] = _cargar("_m06_sintetico", ROOT / "motor/modulos/06_consolidar_distritos.py")
    return sys.modules["_m06_sintetico"]


def _distrito(r: int, c: int) -> int:
    return (r // 3) * 3 + c // 2


def filas_base(municipios: dict | None = None) -> list[dict]:
    """Plan válido: una fila por sección. `municipios` reasigna el municipio de posiciones concretas {(r, c): 'PPMMM'}."""
    mun_par = {}
    for i, par in enumerate(PARES):
        for pos in par:
            mun_par[pos] = f"{'01' if pos[0] < 3 else '02'}{900 + i:03d}"
    filas = []
    for r in range(FILAS):
        for c in range(COLUMNAS):
            prov = "01" if r < 3 else "02"
            propio = mun_par.get((r, c)) or f"{prov}{r * COLUMNAS + c + 1:03d}"
            cumun = (municipios or {}).get((r, c)) or propio  # el id de la sección no depende del municipio asignado
            cusec = f"{propio}01{r * COLUMNAS + c + 1:03d}"
            filas.append({"CUSEC_KEY": cusec, "CUSEC": cusec, "CUMUN": cumun, "NMUN": f"Municipio {cumun}", "CPRO": prov,
                          "NPRO": "Provincia " + prov, "CUDIS": cumun + "01", "POP_2025": POP_BLOQUE[(r % 3, c % 2)],
                          "district_id": _distrito(r, c), "_r": r, "_c": c})
    return filas


def seccion(filas: list[dict], r: int, c: int) -> dict:
    return next(f for f in filas if f["_r"] == r and f["_c"] == c)


def grafo_de(filas: list[dict]) -> dict:
    """Grafo M03: un nodo por sección con su población y una arista entre secciones que comparten lado."""
    por_pos = {(f["_r"], f["_c"]): f for f in filas}
    nodos = [{"id": f["CUSEC_KEY"], "pop": f["POP_2025"]} for f in filas]
    aristas = []
    for (r, c), f in sorted(por_pos.items()):
        for dr, dc in ((0, 1), (1, 0)):
            g = por_pos.get((r + dr, c + dc))
            if g:
                aristas.append({"u": f["CUSEC_KEY"], "v": g["CUSEC_KEY"]})
    return {"nodes": nodos, "edges": aristas}


def _gdf(filas: list[dict]):
    import geopandas as gpd
    from shapely.geometry import box
    cols = [{k: v for k, v in f.items() if not k.startswith("_")} for f in filas]
    geoms = [box(500000 + f["_c"] * 1000, 4600000 + (FILAS - 1 - f["_r"]) * 1000,
                 501000 + f["_c"] * 1000, 4601000 + (FILAS - 1 - f["_r"]) * 1000) for f in filas]
    return gpd.GeoDataFrame(cols, geometry=geoms, crs="EPSG:25830")


def contrato(raiz: Path, validation: dict | None = None, sin: tuple = ()) -> dict:
    """Contrato mínimo pero completo para M06 y el validador; `validation` pisa claves y `sin` las quita."""
    m06_cfg = {"in_geojson": str(raiz / "m05_asignado.geojson"), "id_field": "CUSEC_KEY", "district_field": "district_id",
               "pop_field": "POP_2025", "province_field": "CPRO", "province_name_field": "NPRO", "municipality_field": "CUMUN",
               "municipality_name_field": "NMUN", "cudis_field": "CUDIS", "metric_crs": "EPSG:3035", "expected_districts": K,
               "strict_expected_k": True, "out_summary_csv": str(raiz / "m06_resumen.csv"),
               "out_catalog_csv": str(raiz / "m06_catalogo.csv"), "out_composition_csv": str(raiz / "m06_composicion.csv"),
               "out_geojson": str(raiz / "m06_secciones.geojson.zip"),
               "out_district_geojson": str(raiz / "m06_distritos.geojson.zip")}
    val = {"expected_districts": K, "population_floor_ratio": 0.8, "population_cap_ratio": 1.75, "target_tolerance_ratio": 0.12,
           "province_field": "CPRO", "municipality_field": "CUMUN", "province_districts": {"01": 3, "02": 3},
           "require_graph_contiguity": True, "require_single_province_per_district": True,
           "require_municipality_discipline": True, "require_m06_population_conservation": True,
           "require_m06_assignment_identity_with_m05": True, "max_mixed_districts_per_split_municipality": 1,
           "source_baseline": {"population_total": K * POBLACION_DISTRITO, "target_section_count": FILAS * COLUMNAS}}
    val.update(validation or {})
    for clave in sin:
        val.pop(clave, None)
    return {"meta": {"run_name": "sintetico", "territory_id": "sintetico"}, "io": {"project_root": {"path": str(raiz)}},
            "modulos": {"modulo_03_construir_grafo": {"out_graph_json": str(raiz / "grafo.json")},
                        "modulo_05_optimizar_distritos": {"out_geojson": str(raiz / "m05_asignado.geojson"),
                                                          "id_field": "CUSEC_KEY", "district_field": "district_id"},
                        "modulo_06_consolidar_distritos": m06_cfg}, "validation": val}


class Escenario:
    """Un plan (posiblemente mutado) con todas sus entradas escritas, M06 ejecutado (o emulado) y el contrato listo."""

    def __init__(self, raiz: Path, filas: list[dict], *, grafo: dict | None = None, validation: dict | None = None,
                 sin: tuple = (), filas_m05: list[dict] | None = None, escribir_m05: bool = True, emular: bool | None = None):
        self.raiz, self.filas = Path(raiz), filas
        self.grafo = grafo or grafo_de(filas_base())
        (self.raiz / "grafo.json").write_text(json.dumps(self.grafo), encoding="utf-8")
        self.cfg = contrato(self.raiz, validation, sin)
        self.params = self.raiz / "params.yaml"
        # M06 lee la salida de M05; solo difieren (dos ficheros) cuando se prueba «M06 cambia la asignación» o «no hay salida M05»
        self._gdf_m06 = _gdf(filas)
        propia = filas_m05 is not None or not escribir_m05
        entrada = self.raiz / ("m06_entrada.geojson" if propia else "m05_asignado.geojson")
        self.cfg["modulos"]["modulo_06_consolidar_distritos"]["in_geojson"] = str(entrada)
        self._gdf_m06.to_file(entrada, driver="GeoJSON")
        if filas_m05 is not None:
            _gdf(filas_m05).to_file(self.raiz / "m05_asignado.geojson", driver="GeoJSON")
        self.params.write_text(yaml.safe_dump(self.cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")
        with (self.raiz / "composicion.csv").open("w", encoding="utf-8", newline="") as h:
            w = csv.DictWriter(h, fieldnames=CAMPOS)
            w.writeheader()
            w.writerows({k: f[k] for k in CAMPOS} for f in filas)
        self.m06_rc, self.m06_salida = self._correr_m06()
        if emular if emular is not None else self.m06_rc != 0:
            self._emular_m06()

    def _correr_m06(self):
        buf = io.StringIO()
        with mock.patch.dict(os.environ), mock.patch.object(sys, "argv", ["06", "--params", str(self.params)]), \
                contextlib.redirect_stdout(buf):
            try:
                m06().main()
                return 0, buf.getvalue()
            except SystemExit as exc:
                return (exc.code if isinstance(exc.code, int) else 1), buf.getvalue() + str(exc.code)

    def _emular_m06(self):
        """M06 aborta con estos planes (duplicado, K, provincia): se materializan sus salidas tal cual para ver qué dice el validador."""
        s6, g = self.cfg["modulos"]["modulo_06_consolidar_distritos"], self._gdf_m06
        resumen = g.groupby("district_id", as_index=False)["POP_2025"].sum().rename(columns={"POP_2025": "district_pop"})
        resumen.to_csv(s6["out_summary_csv"], index=False)
        m06().ensure_geojson_zip(g, s6["out_geojson"])
        distritos = g[["district_id", "POP_2025", "geometry"]].dissolve(by="district_id", aggfunc="sum", as_index=False)
        m06().ensure_geojson_zip(distritos, s6["out_district_geojson"])

    def validar(self, modulo=None, run_id: str = "sintetico"):
        """Ejecuta `main()` del validador (el real o una copia mutada) en proceso: (código, informe VALIDACION.json, salida)."""
        if modulo is None:
            from herramientas import validar_ejecucion as modulo
        buf = io.StringIO()
        informe_dir = ROOT / "ejecuciones" / f"{run_id}-{id(self)}"
        existia = (ROOT / "ejecuciones").exists()
        with mock.patch.dict(os.environ), mock.patch.object(sys, "argv", ["validar_ejecucion.py", "--params", str(self.params),
                                                                         "--run-id", informe_dir.name]), \
                contextlib.redirect_stdout(buf):
            try:
                modulo.main()
                rc = 0
            except SystemExit as exc:
                rc = exc.code if isinstance(exc.code, int) else 1
        try:
            informe = json.loads((informe_dir / "VALIDACION.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            informe = None
        shutil.rmtree(informe_dir, ignore_errors=True)
        if not existia:
            with contextlib.suppress(OSError):
                (ROOT / "ejecuciones").rmdir()
        return rc, informe, buf.getvalue()

    def verificar_independiente(self) -> dict:
        """El verificador de 115 líneas (solo biblioteca estándar) sobre la composición y el grafo de este plan."""
        from herramientas import verificar_independiente_m03_m06 as V
        spec = {"territory_id": "sintetico", "graph": str(self.raiz / "grafo.json"), "composition": str(self.raiz / "composicion.csv"),
                "population_field": "POP_2025", "expected_k": K, "expected_population": K * POBLACION_DISTRITO,
                "floor_ratio": 0.8, "cap_ratio": 1.75, "tolerance_ratio": 0.12, "atomicity_ratio": 1.75, "expected_decision": "PASS"}
        return V.verify(self.raiz, spec)


def validador_mutado(fuente: str, parche: tuple[str, str]):
    """Copia en memoria del validador con UNA sustitución de texto (mutación de código); falla si el patrón ya no existe."""
    import types
    antiguo, nuevo = parche
    if fuente.count(antiguo) != 1:
        raise AssertionError(f"la mutación ya no aplica ({fuente.count(antiguo)} apariciones): {antiguo!r}")
    ruta = ROOT / "motor/herramientas/validar_ejecucion.py"
    mod = types.ModuleType("validar_ejecucion_mutado")
    mod.__file__ = str(ruta)
    exec(compile(fuente.replace(antiguo, nuevo), str(ruta), "exec"), mod.__dict__)
    return mod
