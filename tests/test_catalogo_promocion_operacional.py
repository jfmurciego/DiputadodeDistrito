"""Regresión de promoción automática del catálogo operativo."""
import json
import tempfile
import unittest
from pathlib import Path

import yaml

from herramientas.promover_catalogo_operacional import promote
from herramientas.catalogo_preparacion import validate_repository


class CatalogOperationalPromotionTests(unittest.TestCase):
    def fixture(self, root: Path):
        (root / "motor/configuracion").mkdir(parents=True)
        (root / "motor/territorios/demo/config/elecciones").mkdir(parents=True)
        (root / "motor/configuracion/catalogo_preparacion.yaml").write_text(yaml.safe_dump({
            "schema": "ddd-preparation-catalog/1.1",
            "default_edition": "2025",
            "territories": [{
                "territory_id": "demo",
                "name": "Demo",
                "editions": {"2025": {
                    "territory_declared": True,
                    "preparation_status": "READY",
                    "contract_path": "motor/territorios/demo/config/demo_2025.yaml",
                    "territorial_source_declaration": "motor/territorios/demo/config/fuentes_oficiales.yaml",
                    "electoral_source_declaration": None,
                    "territorial_sources_prepared": True,
                    "territorial_contract_complete": True,
                    "territorial_product_available": False,
                    "electoral_source_prepared": False,
                    "electoral_product_available": False,
                    "territorial_certification": "NOT_CERTIFIED",
                    "production_authorization": "AUTHORIZED",
                    "last_valid_checkpoint": None,
                }},
            }],
        }, sort_keys=False), encoding="utf-8")
        decl = root / "motor/territorios/demo/config/elecciones/demo.yaml"
        decl.write_text(yaml.safe_dump({
            "schema": "ddd-election-official-source-declaration/1.0",
            "territory_id": "demo",
            "election_id": "demo_2025",
            "election_date": "2025-01-01",
        }, sort_keys=False), encoding="utf-8")
        return decl

    def test_territorial_plus_electoral_source_enables_incorporation(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            decl = self.fixture(root)
            first = promote(
                root_dir=root, kind="territorial_product", territory_id="demo", edition="2025",
                run_id=100, artifact_name="ddd-state-100-M06", artifact_sha256="a" * 64,
                decision="PASS_WITH_EXCEPTIONS", source_commit="1" * 40,
            )
            self.assertFalse(first["incorporation_enabled"])
            second = promote(
                root_dir=root, kind="electoral_source", territory_id="demo", edition="2025",
                run_id=101, artifact_name="ddd-electoral-package-demo-2025-101", artifact_sha256="b" * 64,
                declaration=str(decl.relative_to(root)), election_id="demo_2025", source_commit="2" * 40,
            )
            self.assertTrue(second["incorporation_enabled"])
            catalog = yaml.safe_load((root / "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))
            state = catalog["territories"][0]["editions"]["2025"]
            self.assertTrue(state["territorial_product_available"])
            self.assertTrue(state["electoral_source_prepared"])
            self.assertEqual(state["last_valid_checkpoint"], {"run_id": 100, "stage": "M06"})
            receipt = root / state["evidence"]["electoral_source"]
            payload = json.loads(receipt.read_text(encoding="utf-8"))
            self.assertEqual(payload["artifact_name"], "ddd-electoral-package-demo-2025-101")
            self.assertFalse((root / ".github").exists())

    def test_new_m06_drops_lineage_of_previous_product(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            self.fixture(root)
            catalog_path = root / "motor/configuracion/catalogo_preparacion.yaml"
            catalog = yaml.safe_load(catalog_path.read_text(encoding="utf-8"))
            catalog["territories"][0]["editions"]["2025"]["evidence"] = {
                "territorial_product_source_lineage": "motor/territorios/demo/evidencia/linaje_producto_territorial/90.json",
            }
            catalog_path.write_text(yaml.safe_dump(catalog, sort_keys=False), encoding="utf-8")
            promote(
                root_dir=root, kind="territorial_product", territory_id="demo", edition="2025",
                run_id=100, artifact_name="ddd-state-100-M06", artifact_sha256="a" * 64,
                decision="PASS_WITH_EXCEPTIONS", source_commit="1" * 40,
            )
            state = yaml.safe_load(catalog_path.read_text(encoding="utf-8"))["territories"][0]["editions"]["2025"]
            self.assertNotIn("territorial_product_source_lineage", state["evidence"])
            self.assertEqual(state["last_valid_checkpoint"], {"run_id": 100, "stage": "M06"})

    def test_electoral_source_rejects_mismatched_declaration_identity(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            decl = self.fixture(root)
            data = yaml.safe_load(decl.read_text(encoding="utf-8"))
            data["election_id"] = "otra_eleccion"
            decl.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no corresponde a la elección promovida"):
                promote(
                    root_dir=root, kind="electoral_source", territory_id="demo", edition="2025",
                    run_id=101, artifact_name="ddd-electoral-package-demo-2025-101", artifact_sha256="b" * 64,
                    declaration=str(decl.relative_to(root)), election_id="demo_2025", source_commit="2" * 40,
                )

    def test_electoral_source_alone_does_not_enable_incorporation(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            decl = self.fixture(root)
            result = promote(
                root_dir=root, kind="electoral_source", territory_id="demo", edition="2025",
                run_id=101, artifact_name="ddd-electoral-package-demo-2025-101", artifact_sha256="b" * 64,
                declaration=str(decl.relative_to(root)), election_id="demo_2025", source_commit="2" * 40,
            )
            self.assertFalse(result["incorporation_enabled"])
            catalog = yaml.safe_load((root / "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))
            state = catalog["territories"][0]["editions"]["2025"]
            self.assertTrue(state["electoral_source_prepared"])
            self.assertFalse(state["territorial_product_available"])
            self.assertFalse((root / ".github").exists())

    def test_territorial_product_plus_electoral_source_enables_incorporation(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            decl = self.fixture(root)
            promote(
                root_dir=root, kind="electoral_source", territory_id="demo", edition="2025",
                run_id=101, artifact_name="ddd-electoral-package-demo-2025-101", artifact_sha256="b" * 64,
                declaration=str(decl.relative_to(root)), election_id="demo_2025", source_commit="2" * 40,
            )
            result = promote(
                root_dir=root, kind="territorial_product", territory_id="demo", edition="2025",
                run_id=100, artifact_name="ddd-state-100-M06", artifact_sha256="a" * 64,
                decision="PASS_WITH_EXCEPTIONS", source_commit="1" * 40,
            )
            self.assertTrue(result["incorporation_enabled"])
            catalog = yaml.safe_load((root / "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))
            state = catalog["territories"][0]["editions"]["2025"]
            self.assertTrue(state["electoral_source_prepared"])
            self.assertTrue(state["territorial_product_available"])
            self.assertFalse((root / ".github").exists())

    def test_materialized_election_contract_precedes_common_registry(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            self.fixture(root)
            params = root / "motor/territorios/demo/config/demo_2025.yaml"
            contract = root / "motor/territorios/demo/config/elecciones/materialized.json"
            contract.write_text(json.dumps({
                "territory_id": "demo",
                "election_id": "demo_2025",
                "election_date": "2025-01-01",
            }), encoding="utf-8")
            params.write_text(yaml.safe_dump({
                "modulos": {
                    "modulo_07_agregar_resultados_electorales": {
                        "election_contract": "motor/territorios/demo/config/elecciones/materialized.json",
                    }
                }
            }, sort_keys=False), encoding="utf-8")
            (root / "motor/configuracion/registro_electoral.yaml").write_text(yaml.safe_dump({
                "schema": "ddd-election-registry/1.0",
                "edition": "2025",
                "territories": {
                    "demo": {
                        "name": "Demo",
                        "election_id": "demo_2025",
                        "election_date": "2025-01-01",
                    }
                },
            }, sort_keys=False), encoding="utf-8")
            promote(
                root_dir=root, kind="electoral_source", territory_id="demo", edition="2025",
                run_id=101, artifact_name="ddd-electoral-package-demo-2025-101",
                artifact_sha256="b" * 64, declaration=None,
                election_id="demo_2025", source_commit="2" * 40,
            )
            catalog = yaml.safe_load((root / "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))
            state = catalog["territories"][0]["editions"]["2025"]
            receipt = json.loads((root / state["evidence"]["electoral_source"]).read_text(encoding="utf-8"))
            self.assertEqual(
                receipt["election_contract"],
                "motor/territorios/demo/config/elecciones/materialized.json",
            )
            self.assertIn("election_contract_sha256", receipt)
            self.assertNotIn("election_registry", receipt)

    def test_common_registry_receipt_passes_full_catalog_validation(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            self.fixture(root)
            (root / "motor/configuracion/catalogo_territorios_espana_2025.yaml").write_text(
                yaml.safe_dump({
                    "territories": [{"territory_id": "demo", "name": "Demo"}],
                }, sort_keys=False),
                encoding="utf-8",
            )
            (root / "motor/territorios/demo/config/fuentes_oficiales.yaml").write_text(
                yaml.safe_dump({
                    "territory": {"id": "demo", "edition": "2025"},
                }, sort_keys=False),
                encoding="utf-8",
            )
            (root / "motor/territorios/demo/config/demo_2025.yaml").write_text(
                yaml.safe_dump({
                    "meta": {
                        "territory_id": "demo",
                        "year": 2025,
                        "production_authorization": "AUTHORIZED",
                        "contract_level": "production_m01_m06",
                    },
                    "modulos": {},
                }, sort_keys=False),
                encoding="utf-8",
            )
            (root / "motor/configuracion/registro_electoral.yaml").write_text(
                yaml.safe_dump({
                    "schema": "ddd-election-registry/1.0",
                    "edition": "2025",
                    "territories": {
                        "demo": {
                            "name": "Demo",
                            "election_id": "demo_2025",
                            "election_date": "2025-01-01",
                        }
                    },
                }, sort_keys=False),
                encoding="utf-8",
            )
            promote(
                root_dir=root,
                kind="electoral_source",
                territory_id="demo",
                edition="2025",
                run_id=101,
                artifact_name="ddd-electoral-package-demo-2025-101",
                artifact_sha256="b" * 64,
                declaration=None,
                election_id="demo_2025",
                source_commit="2" * 40,
            )
            self.assertEqual(
                validate_repository(
                    root / "motor/configuracion/catalogo_preparacion.yaml",
                    root,
                ),
                [],
            )

    def test_electoral_product_closes_catalog_state(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            self.fixture(root)
            promote(
                root_dir=root, kind="electoral_product", territory_id="demo", edition="2025",
                run_id=200, artifact_name="ddd-state-200-M08", artifact_sha256="c" * 64,
                source_commit="3" * 40,
            )
            catalog = yaml.safe_load((root / "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))
            state = catalog["territories"][0]["editions"]["2025"]
            self.assertTrue(state["electoral_product_available"])
            self.assertEqual(state["last_valid_checkpoint"], {"run_id": 200, "stage": "M08"})


if __name__ == "__main__":
    unittest.main()
