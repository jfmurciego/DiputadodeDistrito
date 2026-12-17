#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del exportador del caso de la comparativa (T-777)
VERSIÓN: 1.0.0 · FECHA: 2026-12-11 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: estado M06 sintético (grafo P23 de 4 secciones, competición del P30 con dos candidatos y sus composiciones) con
  valores esperados escritos a mano: K, municipio por prefijo de la clave, aristas sin duplicados ni auto-aristas,
  elección del candidato, tolerancia explícita y del contrato, y fallos cerrados (sin grafo, composición que no cubre el grafo).
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import exportar_caso_comparativa as ex  # noqa: E402

SECCIONES = ["0100101001", "0100101002", "0100201001", "0100201002"]


def estado(tmp: Path, composicion_canonica=None, con_grafo=True) -> Path:
    e = tmp / "estado"
    (e / "p30_motor2" / "canonico").mkdir(parents=True)
    (e / "p30_motor2" / "ponderado-1").mkdir(parents=True)
    (e / "p30_motor2" / "COMPETICION.json").write_text(
        json.dumps({"ganador": "ponderado-1", "candidatos": [{"id": "canonico"}, {"id": "ponderado-1"}]}), encoding="utf-8")
    can = composicion_canonica or "\n".join(f"{s},{d}" for s, d in zip(SECCIONES, [0, 0, 1, 1]))
    (e / "p30_motor2" / "canonico" / "x_composicion_distritos.csv").write_text("seccion,distrito\n" + can + "\n", encoding="utf-8")
    pond = "\n".join(f"{s},{d}" for s, d in zip(SECCIONES, [0, 1, 1, 1]))
    (e / "p30_motor2" / "ponderado-1" / "x_composicion_distritos.csv").write_text("seccion,distrito\n" + pond + "\n", encoding="utf-8")
    if con_grafo:
        g = {"nodes": [{"id": s, "pop": 100 + i} for i, s in enumerate(SECCIONES)],
             "edges": [{"u": SECCIONES[0], "v": SECCIONES[1]}, {"u": SECCIONES[1], "v": SECCIONES[0]},
                       {"u": SECCIONES[1], "v": SECCIONES[2]}, {"u": SECCIONES[2], "v": SECCIONES[3]},
                       {"u": SECCIONES[3], "v": SECCIONES[3]}]}
        (e / "x_m03_grafo.json").write_text(json.dumps(g), encoding="utf-8")
    return e


class Exportar(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_caso_del_candidato_canonico(self):
        caso = ex.exportar("aut02", estado(self.tmp), tolerancia=0.12)
        self.assertEqual((caso["id"], caso["k"], caso["tolerancia"]), ("aut02-canonico", 2, 0.12))
        self.assertEqual([n["poblacion"] for n in caso["nodos"]], [100, 101, 102, 103])
        self.assertEqual([n["municipio"] for n in caso["nodos"]], ["01001", "01001", "01002", "01002"])
        self.assertEqual(caso["aristas"], [[SECCIONES[0], SECCIONES[1]], [SECCIONES[1], SECCIONES[2]], [SECCIONES[2], SECCIONES[3]]])
        self.assertEqual(caso["canonico"][SECCIONES[1]], "0")

    def test_otro_candidato(self):
        caso = ex.exportar("aut02", estado(self.tmp), candidato="ponderado-1", tolerancia=0.1)
        self.assertEqual(caso["canonico"][SECCIONES[1]], "1")

    def test_tolerancia_del_contrato(self):
        caso = ex.exportar("aut02", estado(self.tmp))
        self.assertEqual(caso["tolerancia"], 0.12)  # motor/territorios/aut02/config/aut02_2025.yaml

    def test_sin_grafo_falla_cerrado(self):
        with self.assertRaises(ex.ErrorExportacion) as cm:
            ex.exportar("aut02", estado(self.tmp, con_grafo=False), tolerancia=0.1)
        self.assertIn("COMPARATIVA_ESTADO_INCOMPLETO", str(cm.exception))

    def test_grafo_repetido_con_el_mismo_contenido_vale_como_uno(self):
        e = estado(self.tmp)
        (e / "run").mkdir()
        (e / "run" / "y_m03_grafo.json").write_bytes((e / "x_m03_grafo.json").read_bytes())
        self.assertEqual(ex.exportar("aut02", e, tolerancia=0.1)["k"], 2)

    def test_grafos_con_distinto_contenido_fallan_cerrado(self):
        e = estado(self.tmp)
        (e / "run").mkdir()
        (e / "run" / "y_m03_grafo.json").write_text(json.dumps({"nodes": [], "edges": []}), encoding="utf-8")
        with self.assertRaises(ex.ErrorExportacion):
            ex.exportar("aut02", e, tolerancia=0.1)

    def test_composicion_que_no_cubre_el_grafo(self):
        corta = "\n".join(f"{s},{d}" for s, d in zip(SECCIONES[:3], [0, 0, 1]))
        with self.assertRaises(ex.ErrorExportacion) as cm:
            ex.exportar("aut02", estado(self.tmp, composicion_canonica=corta), tolerancia=0.1)
        self.assertIn("NO_CUBRE", str(cm.exception))

    def test_main_escribe_el_caso_y_devuelve_2_si_falla(self):
        e = estado(self.tmp)
        salida = self.tmp / "s" / "caso.json"
        self.assertEqual(ex.main(["--territorio", "aut02", "--estado", str(e), "--salida", str(salida), "--tolerancia", "0.1"]), 0)
        self.assertEqual(json.loads(salida.read_text(encoding="utf-8"))["k"], 2)
        self.assertEqual(ex.main(["--territorio", "aut02", "--estado", str(self.tmp / "vacio"), "--salida", str(salida)]), 2)


if __name__ == "__main__":
    unittest.main()
