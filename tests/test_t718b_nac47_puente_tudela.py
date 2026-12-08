# VERSIÓN: 1.0.0
# CAMBIOS: 1.0.0: fichero nuevo (T-718b): nac47 con el puente municipal de Herrera de Duero (47175) y 0 municipios discontinuos en el seccionado 2025 del release.
# ANTERIOR: ninguna (fichero nuevo)
"""T-718b: puente 4717501004-4717501003 (municipal_exclave) en nac47_2025 y nac47_2026, idéntico al de aut07.

Los valores esperados son literales (código INE de Tudela de Duero y sus dos secciones) y el sha256 del índice oficial del espejo,
no se recalculan con el código bajo prueba. La parte geométrica usa las funciones del motor (M02 `iter_edges`, M03 `audit_group_components`)
sobre el seccionado 2025 bajado del release con `gh api`; sin `gh`, sin red o sin geopandas se salta.
"""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PUENTE = ("4717501004", "4717501003")


def _puentes(ruta):
    cfg = yaml.safe_load((ROOT / ruta).read_text(encoding="utf-8"))
    return cfg["modulos"]["modulo_02_construir_adyacencias"].get("topology_bridges") or []


def _el_de_tudela(ruta):
    return [b for b in _puentes(ruta) if (str(b["u"]), str(b["v"])) == PUENTE]


class PuenteTudela(unittest.TestCase):
    def test_nac47_2025_y_2026_llevan_el_mismo_puente_que_aut07(self):
        ref = _el_de_tudela("motor/territorios/aut07/config/aut07_2025.yaml")
        self.assertEqual(len(ref), 1)
        for ruta in ("motor/territorios/nac47/config/nac47_2025.yaml", "motor/territorios/nac47/config/nac47_2026.yaml"):
            b = _el_de_tudela(ruta)
            self.assertEqual(len(b), 1, ruta)
            self.assertEqual(b[0]["admin_scope"], "municipality:47175")
            self.assertEqual(b[0]["edge_type"], "municipal_exclave")
            # `source` se excluye a propósito: nac47 añade el sufijo «heredado de…» (como nac47_2026).
            self.assertEqual({k: b[0][k] for k in ("u", "v", "admin_scope", "edge_type", "reason")},
                             {k: ref[0][k] for k in ("u", "v", "admin_scope", "edge_type", "reason")}, ruta)

    def test_conserva_el_puente_de_roales(self):
        for ruta in ("motor/territorios/nac47/config/nac47_2025.yaml", "motor/territorios/nac47/config/nac47_2026.yaml"):
            self.assertIn(("4713401001", "4718301001"), [(str(b["u"]), str(b["v"])) for b in _puentes(ruta)])


def _cargar(nombre, fichero):
    spec = importlib.util.spec_from_file_location(nombre, ROOT / "motor/modulos" / fichero)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Solo se ejecuta donde haya GH_TOKEN y red (en local, o en CI si el job lo da); sin ellos se salta y queda solo la parte estática de arriba.
@unittest.skipUnless(shutil.which("gh") and os.environ.get("GH_TOKEN"), "sin gh/GH_TOKEN: no se baja el seccionado del release")
class GeometriaNac47(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import geopandas  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("sin geopandas")
        sys.path.insert(0, str(ROOT))
        # Otras pruebas (t696) dejan en sys.modules un `ddd_core` de un directorio temporal ya borrado: se descarta el que no sea el del repositorio.
        for nombre in [n for n in sys.modules if n == "ddd_core" or n.startswith("ddd_core.")]:
            if not str(getattr(sys.modules[nombre], "__file__", "") or "").startswith(str(ROOT)):
                del sys.modules[nombre]
        indice = json.loads((ROOT / "motor/orchestracion/espejo_ine_ogc_secciones.json").read_text(encoding="utf-8"))
        pieza = next(p for p in indice["piezas"] if p["cpro"] == "47" and p["asset"].startswith("secciones_2025_"))
        repo = indice["repositorio"]
        r = subprocess.run(["gh", "api", f"repos/{repo}/releases/tags/{indice['release_tag']}", "--jq",
                            f'.assets[]|select(.name=="{pieza["asset"]}")|.id'], capture_output=True, text=True)
        if r.returncode or not r.stdout.strip().isdigit():
            raise unittest.SkipTest("release no accesible")
        d = subprocess.run(["gh", "api", f"repos/{repo}/releases/assets/{r.stdout.strip()}", "-H", "Accept: application/octet-stream"],
                           capture_output=True)
        if d.returncode:
            raise unittest.SkipTest("asset no descargable")
        assert hashlib.sha256(d.stdout).hexdigest() == pieza["sha256"], "sha256 del seccionado 2025 distinto del índice"
        cls.tmp = tempfile.mkdtemp()
        cls.f = Path(cls.tmp) / pieza["asset"]
        cls.f.write_bytes(d.stdout)
        cls.m2 = _cargar("m2_t718b", "02_construir_adyacencias.py")
        cls.m3 = _cargar("m3_t718b", "03_construir_grafo.py")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(getattr(cls, "tmp", ""), ignore_errors=True)

    def _discontinuos(self, ruta):
        cfg = yaml.safe_load((ROOT / ruta).read_text(encoding="utf-8"))
        s2 = cfg["modulos"]["modulo_02_construir_adyacencias"]
        g = self.m2.gpd.read_file(self.f)
        g = g[g["TIPO"].astype(str).str.upper().str.contains("SECC")].copy()
        g["CUSEC_KEY"] = g["CUSEC"].astype(str)
        aristas = set(self.m2.iter_edges(g, "CUSEC_KEY", s2["predicate"], float(s2["min_shared_border_m"]),
                                         float(s2["max_precision_overlap_area_m2"]), 0.0, 0.0, 0, 0, s2["working_crs"], {}))
        aristas |= {(str(b["u"]), str(b["v"])) for b in s2.get("topology_bridges") or []}
        adj = {n: set() for n in g["CUSEC_KEY"]}
        for u, v in aristas:
            if u in adj and v in adj:
                adj[u].add(v)
                adj[v].add(u)
        g["CPRO"] = g["CPRO"].astype(str).str.zfill(2)
        g["CUMUN"] = g["CUMUN"].astype(str).str.zfill(5)
        _, malos = self.m3.audit_group_components(g, "CUSEC_KEY", ["CPRO", "CUMUN"], adj, "NMUN")
        return [m["key"] for m in malos], len(self.m3.component_sets(set(adj), adj))

    def test_nac47_2025_sin_discontinuidades_con_su_contrato(self):
        malos, global_ = self._discontinuos("motor/territorios/nac47/config/nac47_2025.yaml")
        self.assertEqual(malos, [])
        self.assertEqual(global_, 1)

    def test_sin_el_puente_47175_sigue_discontinuo(self):
        # Control negativo: el contrato sin el puente de Tudela deja a Tudela de Duero en dos componentes.
        cfg = yaml.safe_load((ROOT / "motor/territorios/nac47/config/nac47_2025.yaml").read_text(encoding="utf-8"))
        cfg["modulos"]["modulo_02_construir_adyacencias"]["topology_bridges"] = [
            b for b in cfg["modulos"]["modulo_02_construir_adyacencias"]["topology_bridges"] if (str(b["u"]), str(b["v"])) != PUENTE]
        tmp = ROOT / "motor/territorios/nac47/config/_t718b_sin_puente.yaml"
        tmp.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
        try:
            malos, _ = self._discontinuos("motor/territorios/nac47/config/_t718b_sin_puente.yaml")
        finally:
            tmp.unlink()
        self.assertEqual(malos, ["47/47175"])


if __name__ == "__main__":
    unittest.main()
