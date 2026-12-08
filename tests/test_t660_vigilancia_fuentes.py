"""T-660: la vigilancia de fuentes para con código propio si el paquete nuevo del INE cambia sin declarar.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
FECHA: 2026-12-07
ESTADO: candidato
QUÉ PRUEBA: `motor/herramientas/vigilancia_fuentes.py` por su interfaz pública (`vigilar`, `main`) con paquetes que tienen la
  estructura exacta que escribe `motor/herramientas/adquirir_fuentes_oficiales.py`: `inventario_fuentes.json` con las fuentes
  `target_sectioning` (ZIP con `seccionado.shp/.dbf/.shx/.prj/.cpg`, escrito con geopandas como la adquisición) y
  `population` (ZIP de un CSV 65034 hecho con su `_zip_single`, con dos periodos y filas nacionales/provinciales), cada una
  con su `consumer_contract`, y los ficheros bajo `materialized/`. Las secciones son cuadrados de 1000 m en EPSG:25830
  guardados en EPSG:4326 (WGS84), así que las áreas esperadas son literales en metros:
  1. paquete idéntico → pasa (directorio y ZIP); 2. CUSEC añadido; 3. CUSEC quitado; 4. CUSEC recodificado (misma
     geometría, otro código; no es «quitado + añadido»); 5. geometría movida 500 m; 6. población distinta (solo cuenta el
     periodo del contrato); 7. los cinco a la vez, cada uno con su código y salida 55; 8. declarados pasan, parcial para;
  9. el umbral del 1 % es un 1 % real en WGS84: ensanchar 15 m una sección de 1000 m (1,5 %) para, 5 m (0,5 %) pasa; con
     `--umbral-area` 0,02 pasa; un `working_crs` en grados se rechaza; un seccionado sin CRS sale 56;
  10. paquete sin una fuente, sin población del año o con dos seccionados → 56; informe legible y JSON;
  11. el emparejamiento de recodificados no depende del orden y elige el mejor solape.
  Nada toca R2 ni motor/territorios/: todo va a directorios temporales.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

import geopandas as gpd
from shapely.geometry import box

from herramientas import vigilancia_fuentes as vf
from herramientas.adquirir_fuentes_oficiales import _zip_single

X0, Y0 = 440000.0, 4470000.0  # Madrid, EPSG:25830

BASE_GEO = {  # CUSEC → (x, y, ancho, alto) en metros, EPSG:25830
    "2807901001": (X0, Y0, 1000.0, 1000.0),
    "2807901002": (X0 + 2000, Y0, 1000.0, 1000.0),
    "2807901003": (X0 + 4000, Y0, 1000.0, 1000.0),
    "2807901004": (X0 + 6000, Y0, 1000.0, 1000.0),
    "2807901005": (X0 + 8000, Y0, 1000.0, 1000.0),
}
BASE_POB = {
    "2807901001": 1405,
    "2807901002": 1556,
    "2807901003": 900,
    "2807901004": 1200,
    "2807901005": 1000,
}


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def zip_seccionado(geo: dict, crs: str | None = "EPSG:25830") -> bytes:
    """ZIP de shapefile como el de la adquisición: `seccionado.*` escrito con geopandas, guardado en WGS84."""
    gdf = gpd.GeoDataFrame(
        {"CUSEC": list(geo), "CPRO": [c[:2] for c in geo]},
        geometry=[box(x, y, x + w, y + h) for x, y, w, h in geo.values()],
        crs="EPSG:25830",
    )
    if crs:
        gdf = gdf.to_crs("EPSG:4326")
    else:
        gdf = gdf.set_crs(None, allow_override=True)
    with tempfile.TemporaryDirectory() as td:
        gdf.to_file(Path(td) / "seccionado.shp", driver="ESRI Shapefile", index=False)
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as zf:
            for f in sorted(Path(td).glob("seccionado.*")):
                zf.write(f, f.name)
    return out.getvalue()


def csv_poblacion(pob: dict) -> bytes:
    filas = ["Total Nacional;Provincias;Municipios;Secciones;Sexo;Edad;Periodo;Total"]
    filas.append(";;;;Total;Todas las edades;2025;49.000.000")                       # nivel nacional
    filas.append(";28 Madrid;;;Total;Todas las edades;2025;7.000.000")               # provincial
    for c, n in pob.items():
        total = f"{n:,}".replace(",", ".")
        filas.append(f";28 Madrid;28079 Madrid;{c} Madrid sección;Total;Todas las edades;2025;{total}")
        filas.append(f";28 Madrid;28079 Madrid;{c} Madrid sección;Total;Todas las edades;2024;5")  # otro periodo
        filas.append(f";28 Madrid;28079 Madrid;{c} Madrid sección;Hombres;Todas las edades;2025;1")  # otro sexo
        filas.append(f";28 Madrid;28079 Madrid;{c} Madrid sección;Total;De 0 a 4 años;2025;1")  # otra edad
    return ("\n".join(filas) + "\n").encode("utf-8")


def escribir(destino: Path, geo: dict, pob: dict, *, crs: str | None = "EPSG:25830", poblacion_zip: bool = True,
             sin_rol: str | None = None) -> Path:
    """Paquete (directorio) con la estructura de `_persist`: inventario_fuentes.json + materialized/<path>."""
    zgeo = zip_seccionado(geo, crs)
    zpob = _zip_single("65034.csv", csv_poblacion(pob)) if poblacion_zip else csv_poblacion(pob)
    ruta_geo, ruta_pob = "inputs/seccionado_2025.zip", "inputs/65034.csv.zip" if poblacion_zip else "inputs/65034.csv"
    (destino / "materialized/inputs").mkdir(parents=True)
    (destino / "materialized" / ruta_geo).write_bytes(zgeo)
    (destino / "materialized" / ruta_pob).write_bytes(zpob)
    fuentes = [
        {"source_id": "secciones_censales", "path": ruta_geo, "sha256": _sha(zgeo), "bytes": len(zgeo), "edition": 2025,
         "role": "target_sectioning", "availability": "AVAILABLE",
         "consumer_contract": {"role": "target_sectioning", "materialized_format": "shapefile", "crs": "EPSG:4326",
                               "fields": {"section_id": "CUSEC", "territorial_filter": "CPRO"}}},
        {"source_id": "poblacion_por_sexo_y_edad", "path": ruta_pob, "sha256": _sha(zpob), "bytes": len(zpob), "edition": 2025,
         "role": "population", "availability": "AVAILABLE",
         "consumer_contract": {"role": "population", "materialized_format": "csv", "archive_member": "65034.csv",
                               "delimiter": ";", "fields": {"section_id": "Secciones", "population": "Total", "year": "Periodo",
                                                            "sex": "Sexo", "age": "Edad"},
                               "filters": {"year_value": 2025, "sex_total_values": ["Total"],
                                           "age_total_values": ["Todas las edades"]}}},
    ]
    if sin_rol:
        fuentes = [f for f in fuentes if f["role"] != sin_rol]
    (destino / "inventario_fuentes.json").write_text(json.dumps({"sources": fuentes}, indent=2), encoding="utf-8")
    return destino


class VigilanciaFuentes(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.ref = escribir(self.tmp / "ref", BASE_GEO, BASE_POB)

    def nuevo(self, nombre: str, geo=None, pob=None, **kw) -> Path:
        return escribir(self.tmp / nombre, geo if geo is not None else dict(BASE_GEO),
                        pob if pob is not None else dict(BASE_POB), **kw)

    def codigos(self, informe) -> list[tuple[str, str]]:
        return sorted((c["codigo"], c["cusec"]) for c in informe["no_declarados"])

    def ejecutar(self, nuevo: Path, *extra: str) -> tuple[int, str]:
        with redirect_stdout(io.StringIO()) as out:
            codigo = vf.main(["--referencia", str(self.ref), "--nuevo", str(nuevo), *extra])
        return codigo, out.getvalue()

    # 1
    def test_paquete_identico_pasa(self):
        informe = vf.vigilar(self.ref, self.nuevo("igual"))
        self.assertEqual(informe["salida"], 0)
        self.assertEqual(informe["no_declarados"], [])
        self.assertEqual(informe["declarados"], [])
        self.assertEqual(self.ejecutar(self.nuevo("igual2"))[0], 0)

    def test_paquete_identico_como_zip_y_con_csv_sin_comprimir_pasa(self):
        origen = self.nuevo("igual", poblacion_zip=False)
        zpath = self.tmp / "nuevo.zip"
        with zipfile.ZipFile(zpath, "w") as zf:
            for f in sorted(origen.rglob("*")):
                if f.is_file():
                    zf.write(f, f.relative_to(origen).as_posix())
        self.assertEqual(vf.vigilar(self.ref, zpath)["salida"], 0)

    # 2
    def test_cusec_anadido_para(self):
        geo = dict(BASE_GEO, **{"2807901009": (X0 + 20000, Y0, 1000.0, 1000.0)})
        pob = dict(BASE_POB, **{"2807901009": 700})
        informe = vf.vigilar(self.ref, self.nuevo("anade", geo, pob))
        self.assertEqual(informe["salida"], 55)
        self.assertEqual(informe["resultado"], "CAMBIO_FUENTE_NO_DECLARADO")
        self.assertEqual(self.codigos(informe), [("CUSEC_ANADIDO", "2807901009")])

    # 3
    def test_cusec_quitado_para(self):
        geo = {c: v for c, v in BASE_GEO.items() if c != "2807901002"}
        pob = {c: v for c, v in BASE_POB.items() if c != "2807901002"}
        informe = vf.vigilar(self.ref, self.nuevo("quita", geo, pob))
        self.assertEqual(informe["salida"], 55)
        self.assertEqual(self.codigos(informe), [("CUSEC_QUITADO", "2807901002")])

    # 4
    def test_cusec_recodificado_para_y_no_es_quitado_mas_anadido(self):
        geo = {("2807901030" if c == "2807901003" else c): v for c, v in BASE_GEO.items()}
        pob = {("2807901030" if c == "2807901003" else c): v for c, v in BASE_POB.items()}
        informe = vf.vigilar(self.ref, self.nuevo("recodifica", geo, pob))
        self.assertEqual(informe["salida"], 55)
        self.assertEqual(self.codigos(informe), [("CUSEC_RECODIFICADO", "2807901003")])
        self.assertEqual(informe["no_declarados"][0]["nuevo"], "2807901030")

    # 5
    def test_geometria_movida_para(self):
        x, y, w, h = BASE_GEO["2807901004"]
        geo = dict(BASE_GEO, **{"2807901004": (x + 500, y, w, h)})
        informe = vf.vigilar(self.ref, self.nuevo("mueve", geo))
        self.assertEqual(informe["salida"], 55)
        self.assertEqual(self.codigos(informe), [("GEOMETRIA_CAMBIADA", "2807901004")])
        self.assertAlmostEqual(informe["no_declarados"][0]["diferencia_relativa"], 1.0, places=3)

    # 6
    def test_cambio_de_poblacion_para_y_solo_cuenta_el_periodo_del_contrato(self):
        pob = dict(BASE_POB, **{"2807901005": 1100})
        informe = vf.vigilar(self.ref, self.nuevo("poblacion", pob=pob))
        self.assertEqual(informe["salida"], 55)
        self.assertEqual(self.codigos(informe), [("POBLACION_CAMBIADA", "2807901005")])
        self.assertEqual((informe["no_declarados"][0]["antes"], informe["no_declarados"][0]["despues"]), (1000, 1100))

    def alterado(self, nombre="alterado") -> Path:
        geo = {c: v for c, v in BASE_GEO.items() if c != "2807901002"}  # quitado
        geo["2807901030"] = geo.pop("2807901003")                       # recodificado
        x, y, w, h = geo["2807901004"]
        geo["2807901004"] = (x + 500, y, w, h)                          # movida
        geo["2807901009"] = (X0 + 20000, Y0, 1000.0, 1000.0)            # añadido
        pob = {c: v for c, v in BASE_POB.items() if c != "2807901002"}
        pob["2807901030"] = pob.pop("2807901003")
        pob["2807901009"] = 700
        pob["2807901005"] = 1100                                        # población
        return self.nuevo(nombre, geo, pob)

    # 7
    def test_los_cinco_cambios_a_la_vez_cada_uno_con_su_codigo(self):
        informe = vf.vigilar(self.ref, self.alterado())
        self.assertEqual(informe["salida"], 55)
        self.assertEqual(self.codigos(informe), [
            ("CUSEC_ANADIDO", "2807901009"),
            ("CUSEC_QUITADO", "2807901002"),
            ("CUSEC_RECODIFICADO", "2807901003"),
            ("GEOMETRIA_CAMBIADA", "2807901004"),
            ("POBLACION_CAMBIADA", "2807901005"),
        ])
        self.assertEqual(self.ejecutar(self.alterado("alterado_cli"))[0], 55)

    # 8
    def test_cambios_declarados_pasan_y_la_declaracion_parcial_para(self):
        declaracion = {
            "cusec_anadidos": ["2807901009"],
            "cusec_quitados": ["2807901002"],
            "recodificados": {"2807901003": "2807901030"},
            "geometrias": ["2807901004"],
            "poblacion": ["2807901005"],
        }
        informe = vf.vigilar(self.ref, self.alterado(), declaracion)
        self.assertEqual(informe["salida"], 0)
        self.assertEqual(len(informe["declarados"]), 5)
        parcial = dict(declaracion, geometrias=[])
        informe = vf.vigilar(self.ref, self.alterado("alterado2"), parcial)
        self.assertEqual(informe["salida"], 55)
        self.assertEqual(self.codigos(informe), [("GEOMETRIA_CAMBIADA", "2807901004")])
        mal = dict(declaracion, recodificados={"2807901003": "2807901099"})
        self.assertEqual(self.codigos(vf.vigilar(self.ref, self.alterado("alterado3"), mal)),
                         [("CUSEC_RECODIFICADO", "2807901003")])

    # 9
    def test_el_umbral_del_1_por_ciento_es_un_1_por_ciento_real_en_wgs84(self):
        # Los paquetes guardan WGS84 (grados); las secciones miden 1000 m × 1000 m en metros reales.
        # Ensanchar 15 m = 1,5 % del área; 5 m = 0,5 %. Con el umbral por defecto (1 %) para el primero y pasa el segundo.
        x, y, w, h = BASE_GEO["2807901004"]
        grande = self.nuevo("grande", dict(BASE_GEO, **{"2807901004": (x, y, w + 15, h)}))
        pequeno = self.nuevo("pequeno", dict(BASE_GEO, **{"2807901004": (x, y, w + 5, h)}))
        informe = vf.vigilar(self.ref, grande)
        self.assertEqual(self.codigos(informe), [("GEOMETRIA_CAMBIADA", "2807901004")])
        self.assertAlmostEqual(informe["no_declarados"][0]["diferencia_relativa"], 0.015, places=3)
        self.assertEqual(vf.vigilar(self.ref, pequeno)["salida"], 0)
        # umbral configurable, también por línea de órdenes
        self.assertEqual(vf.vigilar(self.ref, grande, umbral_area=0.02)["salida"], 0)
        self.assertEqual(self.ejecutar(grande, "--umbral-area", "0.02")[0], 0)
        self.assertEqual(self.ejecutar(grande)[0], 55)

    def test_working_crs_en_grados_se_rechaza_y_sin_crs_sale_56(self):
        codigo, texto = self.ejecutar(self.nuevo("igual"), "--working-crs", "EPSG:4326")
        self.assertEqual(codigo, 56)
        self.assertIn("no es proyectado", texto)
        codigo, texto = self.ejecutar(self.nuevo("sincrs", crs=None))
        self.assertEqual(codigo, 56)
        self.assertIn("CRS_MISSING", texto)

    # 10
    def test_paquete_ilegible_o_ambiguo_sale_56(self):
        sin_pob = self.nuevo("sinpob", sin_rol="population")
        sin_geo = self.nuevo("singeo", sin_rol="target_sectioning")
        otro_anio = self.nuevo("otroanio")
        inv = json.loads((otro_anio / "inventario_fuentes.json").read_text())
        for f in inv["sources"]:
            if f["role"] == "population":
                f["consumer_contract"]["filters"]["year_value"] = 2030  # el CSV no tiene filas de 2030
        (otro_anio / "inventario_fuentes.json").write_text(json.dumps(inv))
        doble = self.nuevo("doble")
        inv = json.loads((doble / "inventario_fuentes.json").read_text())
        inv["sources"].append(dict(inv["sources"][0]))
        (doble / "inventario_fuentes.json").write_text(json.dumps(inv))
        for malo in (sin_pob, sin_geo, otro_anio, doble, self.tmp / "no_existe"):
            codigo, texto = self.ejecutar(malo)
            self.assertEqual(codigo, 56, malo)
            self.assertIn("PAQUETE_ILEGIBLE", texto)

    def test_informe_legible_y_json_nombran_codigo_y_cusec(self):
        salida = self.tmp / "informe.json"
        decl = self.tmp / "decl.json"
        decl.write_text(json.dumps({"cusec_quitados": ["2807901002"]}), encoding="utf-8")
        codigo, texto = self.ejecutar(self.alterado(), "--declaracion", str(decl), "--informe-json", str(salida))
        self.assertEqual(codigo, 55)
        self.assertIn("CAMBIO_FUENTE_NO_DECLARADO", texto)
        self.assertIn("POBLACION_CAMBIADA   2807901005  población 1000 → 1100", texto)
        self.assertIn("CUSEC_RECODIFICADO   2807901003  pasa a 2807901030", texto)
        self.assertIn("Cambios declarados (1)", texto)
        guardado = json.loads(salida.read_text(encoding="utf-8"))
        self.assertEqual(guardado["salida"], 55)
        self.assertEqual(len(guardado["no_declarados"]), 4)

    # 11
    def test_emparejamiento_de_recodificados_elige_el_mejor_solape_sin_depender_del_orden(self):
        # A (x=0) y B (x=300) se solapan un 70 % entre sí; con umbral 0,6 cada quitado tiene DOS añadidos posibles.
        # Se recodifican A→21 y B→22 (misma geometría): debe salir ese emparejamiento, A→21 y B→22, y no el cruzado,
        # con los añadidos escritos en cualquier orden.
        ref_geo = {"2807901001": (X0, Y0, 1000.0, 1000.0), "2807901002": (X0 + 300, Y0, 1000.0, 1000.0)}
        ref = escribir(self.tmp / "r2", ref_geo, {"2807901001": 100, "2807901002": 200})
        a, b = ref_geo["2807901001"], ref_geo["2807901002"]
        for nombre, geo, pob in (
            ("n_a", {"2807901021": a, "2807901022": b}, {"2807901021": 100, "2807901022": 200}),
            ("n_b", {"2807901022": b, "2807901021": a}, {"2807901022": 200, "2807901021": 100}),
        ):
            informe = vf.vigilar(ref, escribir(self.tmp / nombre, geo, pob), umbral_recodificacion=0.6)
            self.assertEqual(sorted((c["cusec"], c["nuevo"]) for c in informe["no_declarados"]),
                             [("2807901001", "2807901021"), ("2807901002", "2807901022")], nombre)


if __name__ == "__main__":
    unittest.main()
