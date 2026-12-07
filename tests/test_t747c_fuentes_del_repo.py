#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-747c: P76 toma `65034.csv.zip` de las partes del repositorio y cada pieza tiene su resultado.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-06 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)

(1) Con las partes reales de `motor/inputs/partes/`: la unión mide 75 489 355 bytes y sha256 `91d3ff9a…57f3` (valores del encargo y de la tabla 65034 del INE, literales de esta prueba).
(2) Con partes sintéticas y un R2 simulado: la pieza se sube desde el repositorio sin ir al INE; con una parte alterada o una unión distinta del índice, NO se sube; sin partes se
vuelve al INE como antes. (3) Una pieza que falla (red, huella, D-198) no impide subir las demás y el código es el de su fallo. Sin red ni llaves.
"""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import subir_fuentes_r2 as S  # noqa: E402

SHA_65034 = "91d3ff9a90bac1c06e26df97179daa325b65fa77c9209879d6a40333b17057f3"
BYTES_65034 = 75489355


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class R2Falso:
    def __init__(self, existentes=None):
        self.objetos, self.puestos = dict(existentes or {}), []

    def head(self, clave):
        if clave not in self.objetos:
            return None
        n, h = self.objetos[clave]
        return {"bytes": n, "sha256": h}

    def put(self, ruta, clave, sha256):
        datos = Path(ruta).read_bytes()
        self.puestos.append(clave)
        self.objetos[clave] = (len(datos), sha256)


class PartesReales(unittest.TestCase):
    def test_la_union_de_las_partes_del_repositorio_es_la_del_indice_y_la_del_encargo(self):
        # foto: 2026-12-06 sha256 y bytes del ZIP 65034 del INE: contenido inmutable de una fuente (D-198), no un cierre del proyecto; los fija el encargo
        ficha = json.loads((ROOT / "motor/orchestracion/fuentes_r2.json").read_text(encoding="utf-8"))["fuentes"]["65034.csv.zip"]
        self.assertEqual((ficha["sha256"], ficha["bytes"]), (SHA_65034, BYTES_65034))
        p = S.Pieza("65034.csv.zip", ficha["clave"], ficha["sha256"], ficha["bytes"], ficha["origen_url"])
        with tempfile.TemporaryDirectory() as t:
            if (ROOT / "motor" / S.PARTES_DIR).is_dir():  # la imagen Docker de CI no lleva motor/inputs/ (.dockerignore): allí `bajar_del_repo` no encuentra partes y devuelve None
                self.assertEqual(S.bajar_del_repo(p, Path(t) / "x"), (SHA_65034, BYTES_65034))
            else:
                self.assertIsNone(S.bajar_del_repo(p, Path(t) / "x"))

    def test_65034_es_pieza_opcional_del_grupo_padron(self):
        idx = json.loads((ROOT / "motor/orchestracion/fuentes_r2.json").read_text(encoding="utf-8"))
        self.assertIn("65034.csv.zip", {p.nombre for p in S.seleccionar_piezas(idx)})


class Sinteticas(unittest.TestCase):
    A, B, C = b"AAAA-contenido-a", b"BBBB-contenido-b", b"CCCC-contenido-c"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        t = Path(self.tmp.name)
        self.raiz = t / "raiz"
        (self.raiz / "motor/inputs/partes").mkdir(parents=True)
        self.partes = [b"parte-cero-", b"parte-uno-", b"parte-dos"]
        self.todo = b"".join(self.partes)
        manifiesto = []
        for i, d in enumerate(self.partes):
            (self.raiz / f"motor/inputs/partes/x.zip.part0{i}").write_bytes(d)
            manifiesto.append(f"{sha(d)}  x.zip.part0{i}")
        (self.raiz / "motor/inputs/partes/MANIFEST_PARTES.sha256").write_text("\n".join(manifiesto) + "\n", encoding="utf-8")
        self.piezas = [S.Pieza("x.zip", "fuentes/ine/x.zip", sha(self.todo), len(self.todo), "https://ine.test/x"),
                       S.Pieza("b.csv", "fuentes/ine/b.csv", sha(self.B), len(self.B), "https://ine.test/b"),
                       S.Pieza("c.csv", "fuentes/ine/c.csv", sha(self.C), len(self.C), "https://ine.test/c")]
        self.pedidas = []
        self.web = {"https://ine.test/b": self.B, "https://ine.test/c": self.C, "https://ine.test/x": b"el INE sirve otra cosa"}

    def bajar(self, url, destino):
        self.pedidas.append(url)
        if url not in self.web or isinstance(self.web[url], Exception):
            raise self.web.get(url) or S.FuentesError(S.SALIDA_FALLO, "FUENTES_DESCARGA_RED: " + url)
        destino.write_bytes(self.web[url])
        return sha(self.web[url]), len(self.web[url])

    def correr(self, r2=None, piezas=None):
        return S.subir_faltantes(piezas or self.piezas, r2 or R2Falso(), Path(self.tmp.name) / "w", self.bajar, lambda m: None, raiz=self.raiz)

    def estados(self, inf):
        return {r.pieza: r.estado for r in inf.resultados}

    def test_la_pieza_con_partes_se_sube_desde_el_repositorio_sin_ir_al_ine(self):
        r2 = R2Falso()
        inf = self.correr(r2)
        self.assertEqual(self.estados(inf), {"x.zip": "subida", "b.csv": "subida", "c.csv": "subida"})
        self.assertEqual(inf.codigo, 0)
        self.assertEqual(r2.objetos["fuentes/ine/x.zip"], (len(self.todo), sha(self.todo)))
        self.assertNotIn("https://ine.test/x", self.pedidas)  # nunca fue al INE para esa pieza

    def test_parte_alterada_no_se_sube_y_las_demas_si(self):
        (self.raiz / "motor/inputs/partes/x.zip.part01").write_bytes(b"parte-uno-ALTERADA")
        r2 = R2Falso()
        inf = self.correr(r2)
        self.assertEqual(self.estados(inf), {"x.zip": "fallida", "b.csv": "subida", "c.csv": "subida"})
        self.assertIn("FUENTES_PARTE_ALTERADA", next(r.detalle for r in inf.resultados if r.pieza == "x.zip"))
        self.assertNotIn("fuentes/ine/x.zip", r2.puestos)
        self.assertEqual(inf.codigo, S.SALIDA_FALLO)

    def test_parte_ausente_segun_el_manifiesto_no_se_sube(self):
        (self.raiz / "motor/inputs/partes/x.zip.part01").unlink()  # el manifiesto lista las tres: falta la del medio
        r2 = R2Falso()
        inf = self.correr(r2)
        self.assertEqual(self.estados(inf), {"x.zip": "fallida", "b.csv": "subida", "c.csv": "subida"})
        self.assertIn("FUENTES_PARTE_AUSENTE", next(r.detalle for r in inf.resultados if r.pieza == "x.zip"))
        self.assertNotIn("fuentes/ine/x.zip", r2.puestos)

    def test_un_403_al_mirar_r2_en_una_pieza_no_corta_las_demas(self):
        class R2Con403(R2Falso):
            def head(self, clave):
                if clave == "fuentes/ine/b.csv":
                    raise S.FuentesError(S.SALIDA_FALLO, "FUENTES_R2_HEAD_FALLO: b.csv rc=255: AccessDenied 403")
                return super().head(clave)
        r2 = R2Con403()
        inf = self.correr(r2)
        self.assertEqual(self.estados(inf), {"x.zip": "subida", "b.csv": "fallida", "c.csv": "subida"})
        self.assertIn("FUENTES_R2_HEAD_FALLO", next(r.detalle for r in inf.resultados if r.pieza == "b.csv"))
        self.assertEqual(inf.codigo, S.SALIDA_FALLO)
        self.assertNotIn("fuentes/ine/b.csv", r2.puestos)

    def test_union_distinta_del_indice_no_se_sube(self):
        piezas = [S.Pieza("x.zip", "fuentes/ine/x.zip", "0" * 64, len(self.todo), "https://ine.test/x"), *self.piezas[1:]]
        r2 = R2Falso()
        inf = self.correr(r2, piezas)
        self.assertEqual(self.estados(inf)["x.zip"], "fallida")
        self.assertIn("FUENTES_HUELLA_DISTINTA", next(r.detalle for r in inf.resultados if r.pieza == "x.zip"))
        self.assertNotIn("fuentes/ine/x.zip", r2.puestos)
        self.assertNotIn("https://ine.test/x", self.pedidas, "con partes en el repositorio no se prueba el INE")

    def test_sin_partes_vuelve_al_ine_como_antes(self):
        for f in (self.raiz / "motor/inputs/partes").glob("x.zip.part*"):
            f.unlink()
        self.web["https://ine.test/x"] = self.todo
        r2 = R2Falso()
        inf = self.correr(r2)
        self.assertEqual(self.estados(inf)["x.zip"], "subida")
        self.assertIn("https://ine.test/x", self.pedidas)

    def test_una_pieza_que_falla_no_impide_subir_las_demas_y_el_codigo_es_1(self):
        self.web["https://ine.test/b"] = S.FuentesError(S.SALIDA_FALLO, "FUENTES_DESCARGA_RED: b")  # la 29005 de la vida real: red del INE
        r2 = R2Falso()
        inf = self.correr(r2)
        self.assertEqual(self.estados(inf), {"x.zip": "subida", "b.csv": "fallida", "c.csv": "subida"})
        self.assertEqual(inf.codigo, 1)
        self.assertEqual(sorted(r2.puestos), ["fuentes/ine/c.csv", "fuentes/ine/x.zip"])

    def test_una_excepcion_inesperada_en_una_pieza_tampoco_las_para(self):
        self.web["https://ine.test/b"] = RuntimeError("disco lleno")
        inf = self.correr()
        self.assertEqual(self.estados(inf), {"x.zip": "subida", "b.csv": "fallida", "c.csv": "subida"})
        self.assertIn("FUENTES_ERROR_INESPERADO: RuntimeError", next(r.detalle for r in inf.resultados if r.pieza == "b.csv"))
        self.assertEqual(inf.codigo, 1)

    def test_d198_en_una_pieza_da_3_no_la_pisa_y_las_demas_siguen(self):
        r2 = R2Falso({"fuentes/ine/b.csv": (len(self.B), "f" * 64)})  # otra huella que el índice
        inf = self.correr(r2)
        self.assertEqual(self.estados(inf), {"x.zip": "subida", "b.csv": "fallida", "c.csv": "subida"})
        self.assertEqual(inf.codigo, S.SALIDA_INMUTABLE)
        self.assertEqual(r2.objetos["fuentes/ine/b.csv"], (len(self.B), "f" * 64), "no se pisa")
        self.assertNotIn("https://ine.test/b", self.pedidas)


if __name__ == "__main__":
    unittest.main()
