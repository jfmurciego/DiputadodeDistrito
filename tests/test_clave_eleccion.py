"""Clave de elección: INE ↔ matrícula, expansión elección → territorios y simulación en seco (T-03)."""
from pathlib import Path
import copy
import re
import unittest

import yaml

from herramientas import clave_eleccion as ce
from ddd_core.territorio_ids import es_nacional, ids_nuevos, id_legacy  # noqa: E402  (T-220)

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github/workflows"


def _options(workflow: str, field: str) -> list[str]:
    data = yaml.safe_load((WF / workflow).read_text(encoding="utf-8"))
    return data.get(True, data.get("on"))["workflow_dispatch"]["inputs"][field]["options"]


class ClaveEleccion(unittest.TestCase):
    """T-594: las claves de 2023 se comprueban sobre el registro de 2023 congelado (tests/fixtures/t568_2023); la vigente
    de 2026, sobre el registro vivo (ClaveEleccionVigente2026)."""

    @classmethod
    def setUpClass(cls):
        import tempfile
        from tests.test_t568_vigente_2026 import raiz_2023
        with tempfile.TemporaryDirectory() as td:
            cls.units = ce.load_units(raiz_2023(Path(td)))

    def test_registro_sin_colisiones(self):
        self.assertEqual(ce.validate(self.units), [])

    def test_ine_y_matricula_resuelven_al_mismo_canonico(self):
        for key in ("ES-NAC-22-20230723", "ES-NAC-HU-20230723", "es/nac/hu/2023-07-23", "ES NAC 22 20230723"):
            self.assertEqual(ce.canonical(key, self.units), "ES-NAC-22-20230723")
        self.assertEqual(ce.canonical("ES-NAC-PM-20230723", self.units), "ES-NAC-07-20230723")
        self.assertEqual(ce.canonical("ES-NAC-GE-20230723", self.units), "ES-NAC-17-20230723")
        self.assertEqual(ce.canonical("ES-NAC-OR-20230723", self.units), "ES-NAC-32-20230723")
        for foreign in ("IB", "GI", "OU"):
            with self.assertRaises(ce.ClaveError):
                ce.canonical(f"ES-NAC-{foreign}-20230723", self.units)
        self.assertEqual(ce.canonical("ES-NAC-BI-20230723", self.units), "ES-NAC-48-20230723")
        self.assertEqual(ce.canonical("ES-NAC-9-20230723", self.units), "ES-NAC-09-20230723")
        rows = ce.expand("ES-NAC-HU-20230723", self.units)
        self.assertEqual([r["territory_id"] for r in rows], ["nac22"])

    def test_claves_invalidas(self):
        for key in ("ES-NAC-22-20231399", "ES-XX-22-20230723", "nac-22-20230723", ""):
            with self.assertRaises(ce.ClaveError):
                ce.parse(key)
        with self.assertRaises(ce.ClaveError):
            ce.canonical("ES-NAC-QQ-20230723", self.units)

    def test_eleccion_nacional_expande_a_52_provincias(self):
        rows = ce.expand("ES-NAC-20230723", self.units)
        self.assertEqual(len(rows), 52)
        self.assertEqual(len({r["territory_id"] for r in rows}), 52)
        self.assertEqual([r["code"] for r in rows], [f"{i:02d}" for i in range(1, 53)])
        self.assertTrue(all(es_nacional(r["territory_id"]) for r in rows))

    def test_autonomicas_con_la_misma_clave(self):
        self.assertEqual([r["territory_id"] for r in ce.expand("ES-AUT-02-20260208", self.units)], ["aut02"])
        same_day = ce.expand("ES-AUT-20230528", self.units)
        self.assertGreater(len(same_day), 1)
        self.assertTrue(all(r["scope"] == "AUT" for r in same_day))
        with self.assertRaises(ce.ClaveError):
            ce.expand("ES-AUT-02-20230528", self.units)

    def test_fecha_distinta_no_resuelve_a_la_eleccion_vigente(self):
        with self.assertRaises(ce.ClaveError):
            ce.expand("ES-NAC-22-20190428", self.units)
        with self.assertRaises(ce.ClaveError):
            ce.expand("ES-NAC-20190428", self.units)

    def test_dos_elecciones_no_colisionan(self):
        huesca = next(u for u in self.units if u["territory_id"] == "nac22")
        old = copy.deepcopy(huesca)
        old.update(territory_id="congreso_huesca_20190428", election_date="2019-04-28",
                   key="ES-NAC-22-20190428", aliases=["ES-NAC-HU-20190428"])
        units = self.units + [old]
        self.assertEqual(ce.validate(units), [])
        self.assertEqual([r["territory_id"] for r in ce.expand("ES-NAC-HU-20190428", units)],
                         ["congreso_huesca_20190428"])
        self.assertEqual(len(ce.expand("ES-NAC-20230723", units)), 52)
        self.assertEqual(len(ce.expand("ES-NAC-20190428", units)), 1)
        # Reutilizar el mismo territory_id o la misma clave para otra elección sí colisiona.
        clash = copy.deepcopy(old); clash["territory_id"] = "nac22"
        self.assertTrue(ce.validate(self.units + [clash]))
        dup = copy.deepcopy(huesca); dup["territory_id"] = "otro"
        self.assertTrue(ce.validate(self.units + [dup]))

    def test_filtro_solo(self):
        rows = ce.expand("ES-NAC-20230723", self.units, ["HU", "08", "Vizcaya", "La Coruña"])
        self.assertEqual([r["code"] for r in rows], ["08", "15", "22", "48"])
        with self.assertRaises(ce.ClaveError):
            ce.expand("ES-NAC-20230723", self.units, ["Aragón"])

    def test_simulacion_en_seco_del_00_por_eleccion(self):
        # T-591a-3a: la 00 por territorio pasa a UNA «P00 Campaña» con los 52 códigos (D-130), «Solo comprobar» y sin
        # publicar; `inicio` y `modo` se pueden pedir y deben ser opciones del botón. (Antes: 52 dispatches de la 00 con
        # `lanzado_por_eleccion=true` y `data_edition` de su selector.)
        p = ce.plan("ES-NAC-20230723", "completa", self.units, inputs={"inicio": "Reutilizar lo ya hecho"})
        self.assertEqual((p["election"], p["count"], len(p["dispatches"])), ("ES-NAC-20230723", 52, 1))
        d = p["dispatches"][0]
        self.assertEqual(d["workflow"], "p00-campana.yml")
        codigos = [c.strip() for c in d["inputs"]["territorios"].split(",")]
        self.assertEqual(len(codigos), 52)
        self.assertTrue(all(re.fullmatch(r"nac\d{2}", c) for c in codigos), codigos)
        for campo in ("eleccion", "inicio", "modo", "publicar"):
            self.assertIn(d["inputs"][campo], _options("p00-campana.yml", campo), campo)
        self.assertEqual((d["inputs"]["modo"], d["inputs"]["publicar"]), ("Solo comprobar", "no"))
        self.assertNotIn("lanzado_por_eleccion", d["inputs"])

    def test_todos_los_territorios_son_lanzables_en_cada_fase(self):
        for phase, (workflow, field, _fixed) in ce.PHASES.items():
            if workflow == "p00-campana.yml":  # T-591a-3a: códigos canónicos en `territorios` (sin selector)
                self.assertEqual(_options(workflow, "eleccion")[0], "legislatura vigente")
                for u in self.units:
                    if u["variant"] == "congreso_350":
                        continue
                    self.assertRegex(u["territory_id"], r"^(nac|aut)\d{2}$", phase)
                continue
            if workflow == "p10-fuentes.yml":  # T-375: códigos canónicos (no selector por nombre)
                # T-449: la 3.ª opción (espejo de fuente oficial) no lanza fases por territorio; T-462: tampoco las dos de imágenes de distritos
                self.assertEqual(_options(workflow, "tipo"), ["P11 territoriales", "P12 electorales", "Espejo de fuente oficial",
                                                              "Imágenes de distritos (hoja de contactos)", "Imágenes de distritos y subir a R2"])
                for u in self.units:
                    if u["variant"] == "congreso_350":  # el registro aún guarda su id viejo; los 350 están retirados de los flujos (D-76)
                        continue
                    self.assertRegex(u["territory_id"], r"^(nac|aut)\d{2}$", phase)
                continue
            options = set(_options(workflow, field))
            for u in self.units:
                self.assertIn(u["dispatch_name"], options, f"{phase}: {u['dispatch_name']}")

    def test_workflow_de_activacion_por_eleccion_retirado(self):
        self.assertFalse((WF / "activacion-por-eleccion.yml").exists())  # T-589: retirado (copia en legacy/workflows)
        full = (WF / "ejecucion-completa-proyecto.yml").read_text(encoding="utf-8")
        self.assertIn("(github.actor != 'github-actions[bot]' || inputs.lanzado_por_eleccion)", full)
        # El relanzamiento interno del 00 no pasa la entrada: el encadenado ocurre como mucho una vez.
        relaunch = full.split("encadenar_par_y_04:", 1)[1]
        self.assertNotIn("lanzado_por_eleccion]", relaunch)


class ClaveEleccionVigente2026(unittest.TestCase):
    """Registro vivo (T-594): la elección general del 29-11-2026 expande a las 52 provincias; la de 2023 ya no está registrada."""

    def test_eleccion_2026_expande_a_52_y_2023_no_registrada(self):
        units = ce.load_units(ROOT)
        self.assertEqual(ce.validate(units), [])
        rows = ce.expand("ES-NAC-20261129", units)
        self.assertEqual(len(rows), 52)
        self.assertEqual({r["election_date"] for r in rows}, {"2026-11-29"})
        self.assertEqual(ce.canonical("ES-NAC-HU-20261129", units), "ES-NAC-22-20261129")
        with self.assertRaises(ce.ClaveError):
            ce.expand("ES-NAC-20230723", units)


if __name__ == "__main__":
    unittest.main()
