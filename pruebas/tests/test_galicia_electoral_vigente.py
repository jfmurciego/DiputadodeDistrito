from __future__ import annotations
import json,tempfile,unittest
from email.message import Message
from pathlib import Path
import yaml

from herramientas.comprobar_fuente_electoral_oficial import check_declaration
from herramientas.preparar_fuente_electoral import merge_delimited_sources
from herramientas.resolver_eleccion_vigente import resolve

ROOT=Path(__file__).resolve().parents[2]
WF=ROOT/"pruebas/tests/fixtures/p10_vistas/_p12-electorales.yml"
DECL=ROOT/"motor/territorios/aut12/config/elecciones/galicia_parlamento_vigente.yaml"

class FakeResponse:
    def __init__(self,data:bytes):
        self._data=data; self.status=200; self.headers=Message(); self.headers["Content-Type"]="text/csv"
    def read(self,n=-1): return self._data if n<0 else self._data[:n]
    def __enter__(self): return self
    def __exit__(self,*args): return False

class GaliciaElectoralVigente(unittest.TestCase):
    # foto: 2026-12-05 «2025» es la edición del proyecto (clave), no un cierre; el resto son invariantes de la declaración
    def test_galicia_2025_resolves_2024_without_user_year(self):
        row=resolve("Galicia",root_dir=ROOT)
        self.assertEqual(row["territory_id"],"aut12")
        self.assertEqual(row["territorial_edition"],"2025")
        self.assertEqual(row["election_id"],"galicia_parlamento_2024")
        self.assertEqual(row["election_date"],"2024-02-18")
        d=yaml.safe_load(DECL.read_text(encoding="utf-8"))
        self.assertEqual(d["selection_mode"],"all_required")
        self.assertEqual(len(d["sources"]),4)
        self.assertTrue(all(s["required"] for s in d["sources"]))

    def test_workflow_uses_common_territorial_edition_and_current_election_resolver(self):
        d=yaml.safe_load(WF.read_text(encoding="utf-8"))
        trigger=d.get("on") or d.get(True)
        # T-375: el botón es P10 Fuentes; la edición va fijada en el código (2025) y el reutilizable la recibe por `data_edition`.
        p10=yaml.safe_load((ROOT/".github/workflows/p10-fuentes.yml").read_text(encoding="utf-8"))
        inputs=(p10.get("on") or p10.get(True))["workflow_dispatch"]["inputs"]
        self.assertEqual(list(inputs),["tipo","territorio","eleccion","regenerar"])
        self.assertIn("data_edition",trigger["workflow_call"]["inputs"])
        self.assertNotIn("confirmar_preparacion",inputs)
        text=WF.read_text(encoding="utf-8")
        self.assertIn("resolver_eleccion_vigente.py",text)
        self.assertIn("--edition \"$EDITION\"",text)
        self.assertIn("inputs.data_edition",text)

    def test_all_required_files_must_be_ready(self):
        declaration={
            "schema":"ddd-election-official-source-declaration/1.0",
            "territory_id":"aut12",
            "election_id":"galicia_parlamento_2024",
            "election_date":"2024-02-18",
            "selection_mode":"all_required",
            "minimum_resolution":"polling_station",
            "allowed_official_hosts":["official.example"],
            "sources":[
                {"id":"p1","publisher":"Official","url":"https://official.example/p1.csv","required":True,"declared_resolution":"polling_station","granularity_markers":["mesa"]},
                {"id":"p2","publisher":"Official","url":"https://official.example/p2.csv","required":True,"declared_resolution":"polling_station","granularity_markers":["mesa"]},
            ],
        }
        def opener(request,timeout=0):
            return FakeResponse(b"mesa;censo;votos\n01;100;50\n")
        with tempfile.TemporaryDirectory() as td:
            result=check_declaration(declaration,td,opener=opener)
            self.assertEqual(result["decision"],"READY")
            self.assertIsNone(result["selected_source"])
            self.assertEqual(len(result["selected_sources"]),2)
            self.assertTrue(all(x["status"]=="READY" for x in result["selected_sources"]))

    def test_multifile_merge_preserves_union_of_columns(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            a=root/"a.csv"; b=root/"b.csv"; out=root/"merged.csv"
            a.write_text("mesa;censo;A\n01;100;10\n",encoding="utf-8")
            b.write_text("mesa;censo;B\n02;120;20\n",encoding="utf-8")
            info=merge_delimited_sources(
                [a,b],
                out,
                source_ids=["raw_a","raw_b"],
            )
            self.assertEqual(info["records"],2)
            self.assertEqual(info["columns"],["mesa","censo","A","B"])
            text=out.read_text(encoding="utf-8")
            self.assertIn("01;100;10;",text)
            self.assertIn("02;120;;20",text)

            sidecar=Path(info["structural_provenance_path"])
            provenance=json.loads(sidecar.read_text(encoding="utf-8"))
            self.assertEqual(
                provenance["schema"],
                "ddd-electoral-structural-provenance/1.0",
            )
            self.assertEqual(
                [row["source_id"] for row in provenance["sources"]],
                ["raw_a","raw_b"],
            )
            self.assertEqual(
                provenance["sources"][0]["original_columns"],
                ["mesa","censo","A"],
            )
            self.assertEqual(
                provenance["sources"][1]["original_columns"],
                ["mesa","censo","B"],
            )
            self.assertEqual(
                provenance["merged_source"]["columns"],
                ["mesa","censo","A","B"],
            )

    def test_multifile_merge_rejects_ambiguous_raw_structure(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            duplicate=root/"duplicate.csv"
            duplicate.write_text(
                "mesa;A;A\n01;1;2\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(
                ValueError,
                r"cabecera vacía o duplicada",
            ):
                merge_delimited_sources(
                    [duplicate],
                    root/"duplicate-out.csv",
                    source_ids=["duplicate"],
                )

            wide=root/"wide.csv"
            wide.write_text(
                "mesa;A\n01;1;extra\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(
                ValueError,
                r"anchura inválida",
            ):
                merge_delimited_sources(
                    [wide],
                    root/"wide-out.csv",
                    source_ids=["wide"],
                )

if __name__=="__main__":
    unittest.main()
