"""T-517: los escenarios de evaluación por rol son válidos y están anclados en su skill."""
import json
import re
import unittest
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CASOS = sorted((ROOT / "pruebas/evals/roles/casos").glob("*.json"))
ROLES = {"planificador", "coordinador", "operador", "implementador", "ingeniero-motor"}


def _n(t):
    t = unicodedata.normalize("NFKD", t.casefold())
    return re.sub(r"\s+", " ", "".join(c for c in t if not unicodedata.combining(c)))


class EvalsRoles(unittest.TestCase):
    def setUp(self):
        self.casos = [json.loads(f.read_text(encoding="utf-8")) | {"_f": f.stem} for f in CASOS]

    def test_tres_por_rol(self):
        self.assertEqual(Counter(c["rol"] for c in self.casos), {r: 3 for r in ROLES})

    def test_esquema(self):
        for c in self.casos:
            self.assertEqual(c["id"], c["_f"])
            self.assertTrue(c["entrada"]["escenario"].strip(), c["id"])
            e = c["esperado"]
            self.assertTrue(e["regla"] and e["acciones_prohibidas"], c["id"])
            self.assertTrue(1 <= e["min_claves"] <= len(e["claves"]), c["id"])
            self.assertTrue((ROOT / c["skill"]).is_file(), c["id"])

    def test_claves_salen_de_la_skill_o_la_regla(self):
        for c in self.casos:
            base = _n((ROOT / c["skill"]).read_text(encoding="utf-8") + c["esperado"]["regla"])
            for k in c["esperado"]["claves"]:
                self.assertIn(_n(k), base, f"{c['id']}: {k}")


if __name__ == "__main__":
    unittest.main()
