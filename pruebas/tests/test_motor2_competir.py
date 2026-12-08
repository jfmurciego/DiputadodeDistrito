#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-163 · resumen de aceptación de la competición para la batería (solo stdlib)."""
from __future__ import annotations

import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import json  # noqa: E402

from ddd_motor2.competicion import EntradaTerritorio  # noqa: E402
from ddd_motor2.competir import competir_territorio, escribir_resumen, resumen  # noqa: E402
from tests.test_motor2_competicion import POB, Fijo  # noqa: E402
from tests.test_motor2_semilla import cfg as cfg_con_ancla  # noqa: E402


def fila(t, estado="VALIDO", frente="empata", s=10.0):
    return {"territorio": t, "estado": estado, "ganador": "canonico", "frente_al_canonico": frente,
            "canonico": "VALIDO", "candidatos_validos": 6, "candidatos": 6, "desvio_max": 0.1,
            "desvio_max_canonico": 0.1, "fuera_tolerancia": 0, "huella_resultado": "x", "tiempo_s": s}


class Resumen(unittest.TestCase):
    def test_aceptacion(self):
        self.assertTrue(resumen([fila("a"), fila("b", frente="mejora")])["aceptacion"])
        self.assertFalse(resumen([fila("a"), fila("b", estado="INVALIDO")])["aceptacion"])
        self.assertFalse(resumen([fila("a"), {"territorio": "b", "estado": "ERROR", "detalle": "x"}])["aceptacion"])
        self.assertFalse(resumen([])["aceptacion"])

    def test_sin_comparacion_con_el_vigente(self):  # nunca en verde por omisión
        filas = [{**fila("a"), "funcion": "D8", "vigente": "VIGENTE_NO_REPRESENTABLE",
                  "vigente_detalle": "secciones distintas", "fuera_vigente_publicado": None},
                 {**fila("b"), "funcion": "D8"},  # reanudada sin datos del vigente
                 {**fila("c"), "funcion": "D8", "fuera_vigente_publicado": 3},
                 {**fila("d"), "funcion": "A"}]
        r = resumen(filas)
        self.assertEqual(r["sin_comparacion_vigente"], {"a": "secciones distintas", "b": "sin datos del vigente en la fila"})
        tmp = Path(tempfile.mkdtemp())
        escribir_resumen(filas, tmp)
        md = (tmp / "RESUMEN.md").read_text(encoding="utf-8")
        self.assertIn("sin comparación en 2**: a (secciones distintas); b (sin datos del vigente en la fila)", md)

    def test_reanudar_exige_el_mismo_vigente(self):
        import hashlib
        from ddd_motor2.competir import _mismo_vigente
        tmp = Path(tempfile.mkdtemp())
        (tmp / "t.csv").write_text("seccion,distrito,poblacion\n1,1,1\n", encoding="utf-8")
        h = hashlib.sha256((tmp / "t.csv").read_bytes()).hexdigest()
        self.assertTrue(_mismo_vigente("t", {"vigente": {"sha256_origen": h}}, "D8", tmp))
        self.assertFalse(_mismo_vigente("t", {"vigente": {"sha256_origen": "x"}}, "D8", tmp))  # cambió el publicado
        self.assertFalse(_mismo_vigente("t", {}, "D8", tmp))  # juzgado sin vigente y ahora lo hay
        self.assertTrue(_mismo_vigente("t", {}, "A", tmp))

    def test_peor_que_el_vigente(self):  # T-217: no debería pasar nunca (el vigente válido compite)
        r = resumen([fila("a"), {**fila("b"), "vigente_compite": True, "frente_al_vigente": "empeora"}])
        self.assertEqual((r["peor_que_el_vigente"], r["vigente_compite"], r["aceptacion"]), (["b"], 1, False))
        r = resumen([{**fila("c"), "fuera_tolerancia": 38, "fuera_vigente_publicado": 33}])  # Cataluña sin reparar
        self.assertEqual(r["peor_que_el_vigente"], ["c"])

    def test_ficheros(self):
        tmp = Path(tempfile.mkdtemp())
        tot = escribir_resumen([fila("a", s=3), fila("b", frente="mejora", s=5),
                                {"territorio": "c", "estado": "ERROR", "detalle": "x"}], tmp)
        self.assertEqual((tot["validos"], tot["mejora"], tot["empata"], tot["errores"]), (2, 1, 1, ["c"]))
        md = (tmp / "RESUMEN.md").read_text(encoding="utf-8")
        self.assertIn("Válidos: 2/3", md)
        self.assertIn("| c | — | ERROR |", md)


class Territorio(unittest.TestCase):
    def test_competir_territorio_con_composicion_real(self):
        tmp = Path(tempfile.mkdtemp())
        secc = {u: f"220010100{i}" for i, u in enumerate(sorted(POB))}
        grafo = tmp / "grafo.json"
        grafo.write_text(json.dumps({"nodes": list(secc.values()), "edges": [
            {"u": secc[a], "v": secc[b]} for a, b in (("A", "B"), ("B", "C"), ("C", "D"))]}))
        e = EntradaTerritorio("aut18", cfg_con_ancla(), grafo)
        bueno = {"A": "1", "B": "1", "C": "2", "D": "2"}
        from ddd_motor2.semilla import semillas
        cad = Fijo("gerrychain", {x: bueno for x in semillas(e.cfg, "aut18", 3)})
        f = competir_territorio("aut18", tmp, 3, generadores=(Fijo("canonico", {None: bueno}), cad), entrada=e)
        self.assertEqual((f["estado"], f["valido"], f["ganador"], f["frente_al_canonico"]),
                         ("VALIDO", True, "canonico", "empata"))
        self.assertEqual(f["candidatos"], 6)  # canónico + 3 cadenas + exhaustivo (territorio pequeño) + exacto (T-297)
        self.assertTrue((tmp / "competicion" / "aut18" / "COMPETICION.json").is_file())
        from ddd_motor2.competir import fila_guardada
        with mock.patch("ddd_motor2.generadores.ROOT", tmp):  # T-258: sin mapa publicado (aquí no compite el vigente)
            g = fila_guardada("aut18", tmp, 3, cfg=e.cfg)
        self.assertTrue(g.pop("reanudado"))
        self.assertEqual({k: g[k] for k in f if k != "tiempo_s"}, {k: f[k] for k in f if k != "tiempo_s"})
        self.assertIsNone(fila_guardada("otro", tmp, 3, cfg=e.cfg))
        # Otra competición: otro número de cadenas, otra ancla u otras reglas → se recalcula.
        self.assertIsNone(fila_guardada("aut18", tmp, 4, cfg=e.cfg))
        self.assertIsNone(fila_guardada("aut18", tmp, 3, cfg=cfg_con_ancla(p="c" * 64)))
        otra = cfg_con_ancla()
        otra["validation"]["target_tolerance_ratio"] = 0.2
        self.assertIsNone(fila_guardada("aut18", tmp, 3, cfg=otra))

    def test_fallo_al_escribir_deja_error(self):
        from unittest import mock
        tmp = Path(tempfile.mkdtemp())
        e = EntradaTerritorio("aut18", cfg_con_ancla(), tmp / "g.json")
        with mock.patch("ddd_motor2.competir.competir_publico", return_value=object()), \
                mock.patch("ddd_motor2.competir.escribir", side_effect=OSError("disco lleno")):
            f = competir_territorio("aut18", tmp, 2, generadores=(None, None), entrada=e)
        self.assertEqual(f["estado"], "ERROR")
        self.assertIn("disco lleno", f["detalle"])

    def test_sin_ancla_es_error_explicito(self):
        tmp = Path(tempfile.mkdtemp())
        from tests.test_motor2_competicion import CFG
        e = EntradaTerritorio("aut18", CFG, tmp / "g.json")
        f = competir_territorio("aut18", tmp, 2, generadores=(Fijo("canonico", {}), Fijo("gerrychain", {})), entrada=e)
        self.assertEqual(f["estado"], "ERROR")
        self.assertIn("ErrorContrato", f["detalle"])


class FirmaBanco(unittest.TestCase):
    """La orden que ejecuta el banco T-132 (#623): python -m ddd_motor2.competidor --params … --run-id … --semilla n."""

    def test_firma(self):
        import importlib.util
        from ddd_motor2.competidor import parser, territorio_de
        self.assertIsNotNone(importlib.util.find_spec("ddd_motor2.competidor"))
        a = parser().parse_args(["--params", "motor/territorios/huesca/config/huesca_2025.yaml", "--run-id", "banco-x",
                                 "--semilla", "3"])
        self.assertEqual((a.run_id, a.semilla, a.cadenas), ("banco-x", 3, 5))
        self.assertEqual(territorio_de(Path(a.params)), "huesca")


if __name__ == "__main__":
    unittest.main()
