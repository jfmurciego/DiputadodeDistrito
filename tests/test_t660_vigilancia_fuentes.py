"""T-660: la vigilancia de fuentes para con código propio si el paquete nuevo del INE cambia sin declarar.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
FECHA: 2026-12-02
ESTADO: candidato
QUÉ PRUEBA: `herramientas/vigilancia_fuentes.py` por su interfaz pública (`vigilar`, `main`), con paquetes escritos a mano
  en directorios temporales (cuadrados de lado 1 con la esquina en el valor indicado, así que las áreas esperadas son
  literales: un desplazamiento de 0,5 deja una diferencia simétrica de 1,0 sobre un área de 1,0 = 100 %):
  1. paquete idéntico → pasa (salida 0), también como ZIP y con los miembros en otro orden de lectura;
  2. CUSEC añadido → CUSEC_ANADIDO y salida 55; 3. CUSEC quitado → CUSEC_QUITADO; 4. CUSEC recodificado (misma geometría,
     otro código) → CUSEC_RECODIFICADO y no «quitado + añadido»; 5. geometría movida → GEOMETRIA_CAMBIADA; 6. población
     distinta → POBLACION_CAMBIADA; 7. los cinco a la vez, cada uno con su código;
  8. cambios declarados → pasan (0) y salen como declarados; una declaración parcial para en lo que falta;
  9. umbral configurable: una geometría movida un 5 % pasa con umbral 0,10 y para con el de por defecto (0,01);
  10. paquete ilegible o ambiguo (sin población, dos GeoJSON) → 56; el informe legible nombra código y CUSEC.
  Nada toca R2 ni territorios/: todo va a directorios temporales.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import io
import json
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

from herramientas import vigilancia_fuentes as vf

BASE_GEO = {
    "0100101001": (0.0, 0.0),
    "0100101002": (2.0, 0.0),
    "0100101003": (4.0, 0.0),
    "0100101004": (6.0, 0.0),
    "0100101005": (8.0, 0.0),
}
BASE_POB = {
    "0100101001": 1405,
    "0100101002": 1556,
    "0100101003": 900,
    "0100101004": 1200,
    "0100101005": 1000,
}


def cuadrado(x: float, y: float, lado: float = 1.0) -> dict:
    return {"type": "Polygon", "coordinates": [[[x, y], [x + lado, y], [x + lado, y + lado], [x, y + lado], [x, y]]]}


def escribir(destino: Path, geo: dict, pob: dict, *, lado: dict | None = None) -> Path:
    destino.mkdir(parents=True)
    lado = lado or {}
    features = [
        {"type": "Feature", "properties": {"CUSEC": c, "TIPO": "SECCION"}, "geometry": cuadrado(x, y, lado.get(c, 1.0))}
        for c, (x, y) in geo.items()
    ]
    (destino / "secciones_censales_2025.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
    filas = ["Periodo;Sexo;Edad;Secciones;Total"]
    for c, n in pob.items():
        filas.append(f"2025;Total;Todas las edades;{c} sección;{n:,}".replace(",", "."))
        filas.append(f"2025;Hombres;Todas las edades;{c} sección;1")  # fila de otro sexo: no cuenta
    (destino / "65034.csv").write_text("\n".join(filas) + "\n", encoding="utf-8")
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

    # 1
    def test_paquete_identico_pasa(self):
        informe = vf.vigilar(self.ref, self.nuevo("igual"))
        self.assertEqual(informe["salida"], 0)
        self.assertEqual(informe["no_declarados"], [])
        self.assertEqual(informe["declarados"], [])

    def test_paquete_identico_como_zip_pasa(self):
        zpath = self.tmp / "nuevo.zip"
        with zipfile.ZipFile(zpath, "w") as zf:
            for f in self.nuevo("igual").iterdir():
                zf.write(f, "materialized/" + f.name)
        self.assertEqual(vf.vigilar(self.ref, zpath)["salida"], 0)

    # 2
    def test_cusec_anadido_para(self):
        geo = dict(BASE_GEO, **{"0100101009": (20.0, 0.0)})
        pob = dict(BASE_POB, **{"0100101009": 700})
        informe = vf.vigilar(self.ref, self.nuevo("anade", geo, pob))
        self.assertEqual(informe["salida"], 55)
        self.assertEqual(informe["resultado"], "CAMBIO_FUENTE_NO_DECLARADO")
        self.assertEqual(self.codigos(informe), [("CUSEC_ANADIDO", "0100101009")])

    # 3
    def test_cusec_quitado_para(self):
        geo = {c: v for c, v in BASE_GEO.items() if c != "0100101002"}
        pob = {c: v for c, v in BASE_POB.items() if c != "0100101002"}
        informe = vf.vigilar(self.ref, self.nuevo("quita", geo, pob))
        self.assertEqual(informe["salida"], 55)
        self.assertEqual(self.codigos(informe), [("CUSEC_QUITADO", "0100101002")])

    # 4
    def test_cusec_recodificado_para_y_no_es_quitado_mas_anadido(self):
        geo = {("0100101030" if c == "0100101003" else c): v for c, v in BASE_GEO.items()}
        pob = {("0100101030" if c == "0100101003" else c): v for c, v in BASE_POB.items()}
        informe = vf.vigilar(self.ref, self.nuevo("recodifica", geo, pob))
        self.assertEqual(informe["salida"], 55)
        self.assertEqual(self.codigos(informe), [("CUSEC_RECODIFICADO", "0100101003")])
        self.assertEqual(informe["no_declarados"][0]["nuevo"], "0100101030")

    # 5
    def test_geometria_movida_para(self):
        geo = dict(BASE_GEO, **{"0100101004": (6.5, 0.0)})
        informe = vf.vigilar(self.ref, self.nuevo("mueve", geo))
        self.assertEqual(informe["salida"], 55)
        self.assertEqual(self.codigos(informe), [("GEOMETRIA_CAMBIADA", "0100101004")])
        self.assertAlmostEqual(informe["no_declarados"][0]["diferencia_relativa"], 1.0)

    # 6
    def test_cambio_de_poblacion_para(self):
        pob = dict(BASE_POB, **{"0100101005": 1100})
        informe = vf.vigilar(self.ref, self.nuevo("poblacion", pob=pob))
        self.assertEqual(informe["salida"], 55)
        self.assertEqual(self.codigos(informe), [("POBLACION_CAMBIADA", "0100101005")])
        self.assertEqual((informe["no_declarados"][0]["antes"], informe["no_declarados"][0]["despues"]), (1000, 1100))

    def alterado(self, nombre="alterado") -> Path:
        geo = {c: v for c, v in BASE_GEO.items() if c != "0100101002"}  # quitado
        geo["0100101030"] = geo.pop("0100101003")                       # recodificado
        geo["0100101004"] = (6.5, 0.0)                                  # movida
        geo["0100101009"] = (20.0, 0.0)                                 # añadido
        pob = {c: v for c, v in BASE_POB.items() if c != "0100101002"}
        pob["0100101030"] = pob.pop("0100101003")
        pob["0100101009"] = 700
        pob["0100101005"] = 1100                                        # población
        return self.nuevo(nombre, geo, pob)

    # 7
    def test_los_cinco_cambios_a_la_vez_cada_uno_con_su_codigo(self):
        informe = vf.vigilar(self.ref, self.alterado())
        self.assertEqual(informe["salida"], 55)
        self.assertEqual(self.codigos(informe), [
            ("CUSEC_ANADIDO", "0100101009"),
            ("CUSEC_QUITADO", "0100101002"),
            ("CUSEC_RECODIFICADO", "0100101003"),
            ("GEOMETRIA_CAMBIADA", "0100101004"),
            ("POBLACION_CAMBIADA", "0100101005"),
        ])

    # 8
    def test_cambios_declarados_pasan_y_la_declaracion_parcial_para(self):
        declaracion = {
            "cusec_anadidos": ["0100101009"],
            "cusec_quitados": ["0100101002"],
            "recodificados": {"0100101003": "0100101030"},
            "geometrias": ["0100101004"],
            "poblacion": ["0100101005"],
        }
        informe = vf.vigilar(self.ref, self.alterado(), declaracion)
        self.assertEqual(informe["salida"], 0)
        self.assertEqual(len(informe["declarados"]), 5)
        parcial = dict(declaracion, geometrias=[])
        informe = vf.vigilar(self.ref, self.alterado("alterado2"), parcial)
        self.assertEqual(informe["salida"], 55)
        self.assertEqual(self.codigos(informe), [("GEOMETRIA_CAMBIADA", "0100101004")])
        # recodificación declarada hacia otro código no vale
        mal = dict(declaracion, recodificados={"0100101003": "0100101099"})
        self.assertEqual(self.codigos(vf.vigilar(self.ref, self.alterado("alterado3"), mal)),
                         [("CUSEC_RECODIFICADO", "0100101003")])

    # 9
    def test_umbral_de_area_configurable(self):
        # 0100101004 con lado 1,05 desde la misma esquina: diferencia simétrica 1,05² − 1 = 0,1025 sobre 1 → 10,25 %
        nuevo = self.nuevo("crece", lado={"0100101004": 1.05})
        self.assertEqual(self.codigos(vf.vigilar(self.ref, nuevo)), [("GEOMETRIA_CAMBIADA", "0100101004")])
        self.assertEqual(vf.vigilar(self.ref, nuevo, umbral_area=0.2)["salida"], 0)
        # y por línea de órdenes
        with redirect_stdout(io.StringIO()):
            self.assertEqual(vf.main(["--referencia", str(self.ref), "--nuevo", str(nuevo), "--umbral-area", "0.2"]), 0)
            self.assertEqual(vf.main(["--referencia", str(self.ref), "--nuevo", str(nuevo)]), 55)

    # 10
    def test_paquete_ilegible_o_ambiguo_sale_56(self):
        sin_pob = self.nuevo("sinpob")
        (sin_pob / "65034.csv").unlink()
        doble = self.nuevo("doble")
        (doble / "secciones_censales_2024.geojson").write_text((doble / "secciones_censales_2025.geojson").read_text())
        for malo in (sin_pob, doble, self.tmp / "no_existe"):
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(vf.main(["--referencia", str(self.ref), "--nuevo", str(malo)]), 56)
            self.assertIn("PAQUETE_ILEGIBLE", out.getvalue())

    def test_informe_legible_y_json_nombran_codigo_y_cusec(self):
        salida = self.tmp / "informe.json"
        decl = self.tmp / "decl.json"
        decl.write_text(json.dumps({"cusec_quitados": ["0100101002"]}), encoding="utf-8")
        with redirect_stdout(io.StringIO()) as out:
            codigo = vf.main(["--referencia", str(self.ref), "--nuevo", str(self.alterado()),
                              "--declaracion", str(decl), "--informe-json", str(salida)])
        self.assertEqual(codigo, 55)
        texto = out.getvalue()
        self.assertIn("CAMBIO_FUENTE_NO_DECLARADO", texto)
        self.assertIn("POBLACION_CAMBIADA   0100101005  población 1000 → 1100", texto)
        self.assertIn("CUSEC_RECODIFICADO   0100101003  pasa a 0100101030", texto)
        self.assertIn("Cambios declarados (1)", texto)
        guardado = json.loads(salida.read_text(encoding="utf-8"))
        self.assertEqual(guardado["salida"], 55)
        self.assertEqual(len(guardado["no_declarados"]), 4)


if __name__ == "__main__":
    unittest.main()
