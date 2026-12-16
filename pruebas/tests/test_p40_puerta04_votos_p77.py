# -*- coding: utf-8 -*-
"""P40 acepta una 00 sin puerta 04 si sus votos P77 son de ese run (opción A del propietario; aut08 y aut14).

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-15 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: `p40_resolver.territorios` con una 00 más nueva con M06 y sin 04: con votos P77 del run (cuadre ok, aunque `sin_cuadre_oficial`) resuelve y marca
  `votos_p77`; sin votos, de otro run, de otra composición o con cuadre no ok, sigue parando con `P40_PUERTA_04_PENDIENTE`; un nac no se beneficia.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import p40_resolver as pr  # noqa: E402
from tests.test_t372_p40_equivalencia import registro_00, votos_aut_del_run  # noqa: E402


def montar(root, run_votos="300", cuadre=None, comp_manifest=True, votos=True, terr="aut01"):
    registro_00(root, terr, "100")
    registro_00(root, terr, "300", ok04=False)  # más nueva: mapa sin puerta 04
    if votos:
        votos_aut_del_run(root, terr, run_votos)
        c = root / "datos/resultados/doble_vuelta_autonomicas" / terr / "202605" / "MANIFEST.json"
        m = json.loads(c.read_text(encoding="utf-8"))
        m["run_m08"] = run_votos
        m["cuadre"] = cuadre if cuadre is not None else {"ok": True, "sin_cuadre_oficial": {"motivo": "sin total oficial"}}
        c.write_text(json.dumps(m), encoding="utf-8")
        mr = root / "motor/datos/composicion/MANIFEST_RUNS.json"  # la campaña sin 04 NO está en MANIFEST_RUNS: solo en MANIFEST.json
        d = json.loads(mr.read_text(encoding="utf-8"))
        ent = d["ficheros"].pop(f"runs/{terr}_{run_votos}.csv")
        mr.write_text(json.dumps(d), encoding="utf-8")
        if comp_manifest:
            (root / "motor/datos/composicion/MANIFEST.json").write_text(json.dumps({"runs": {f"{terr}/{run_votos}": {
                "run_id": run_votos, "territorio": terr, "sha256_csv": ent["sha256_csv"]}}}), encoding="utf-8")


class Puerta04ConVotosP77(unittest.TestCase):
    def resolver(self, pedido="aut01", **kw):
        with tempfile.TemporaryDirectory() as t:
            montar(Path(t), **kw)
            return pr.territorios(Path(t), pedido)

    def test_con_votos_del_run_sin_cuadre_oficial_resuelve_el_mapa_nuevo(self):
        r = self.resolver()
        self.assertEqual(r["production_run_ids"], "300")
        t = r["territorios"][0]
        self.assertEqual((t["publish_run_id"], t["votos_p77"]), ("300", True))
        self.assertEqual(t["sin_cuadre_oficial"], {"motivo": "sin total oficial"})

    def test_sin_votos_sigue_parando(self):
        with self.assertRaisesRegex(ValueError, "P40_PUERTA_04_PENDIENTE: aut01: la 00 300"):
            self.resolver(votos=False)

    def test_votos_de_otro_run_sigue_parando(self):
        with self.assertRaisesRegex(ValueError, "P40_PUERTA_04_PENDIENTE: aut01: la 00 300"):
            self.resolver(run_votos="100")

    def test_composicion_sin_registrar_sigue_parando(self):
        with self.assertRaisesRegex(ValueError, "P40_PUERTA_04_PENDIENTE: aut01: la 00 300"):
            self.resolver(comp_manifest=False)

    def test_cuadre_no_ok_sigue_parando(self):
        with self.assertRaisesRegex(ValueError, "P40_PUERTA_04_PENDIENTE: aut01: la 00 300"):
            self.resolver(cuadre={"ok": False})

    def test_un_nac_no_se_beneficia(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            registro_00(root, "nac01", "100")
            registro_00(root, "nac01", "300", ok04=False)
            with self.assertRaisesRegex(ValueError, "P40_PUERTA_04_PENDIENTE: nac01: la 00 300"):
                pr.territorios(root, "nac01")


if __name__ == "__main__":
    unittest.main()
