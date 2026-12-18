#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: tests de los puentes marítimos — `source` resoluble y puerta de conectividad pre-M04 (M-A2-14)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: El `source` de un puente debe existir y listar el par
FECHA: 2026-12-18
ESTADO: candidato
QUÉ HACE: (1) `ddd_core.topology_preflight.validate_topology_bridges` rechaza un puente cuyo `source` (`<ruta>#<clave>`) apunta a un fichero
  inexistente o a una clave que no lista el par `u,v` (los dos puentes de prueba de la auditoría: Menorca–Formentera con fichero inexistente y
  Mallorca–Menorca ausente del registro), acepta el registro real de `particiones_insulares_2025.json` y deja la distancia entre extremos como
  dato sin umbral; (2) ningún contrato del árbol (`motor/territorios/*/config/*.yaml`) tiene un `source` con forma de referencia que no
  resuelva; (3) un grafo sintético desconexo con `require_one_graph_component_per_province` y `require_connected_municipalities` en false pasa
  M03 (código de salida 0) pero la puerta pre-M04 de `_resolver_ejecucion_completa_core` lo da por BLOQUEADO.
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría del 18-12 (H-A2-12, H-A2-05) comprobó que M02 aceptaba los dos puentes de prueba y que nadie había ejecutado la puerta que
  debe parar un grafo desconexo cuando el contrato no exige conectividad. Los valores esperados son literales: ids de sección de 10 cifras
  de los municipios de Baleares (07001 Mallorca, 07002 Menorca, 07024 Formentera, 07026 Ibiza), un grafo de 4 secciones en 2 componentes
  y las distancias que se pasan a mano; el par Formentera–Ibiza es el que lista el registro real (se lee de él, no se copia).
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import geopandas as gpd
import yaml
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[2]
MOTOR = ROOT / "motor"
if str(MOTOR) not in sys.path:
    sys.path.insert(0, str(MOTOR))

from ddd_core.topology_preflight import resolve_bridge_source, validate_topology_bridges  # noqa: E402
from herramientas.materializar_evidencia_pre_m04 import build_evidence  # noqa: E402
from herramientas.resolver_ejecucion_completa import generation_enablement  # noqa: E402
from tests.test_pre_m04_evidence_pipeline import COMMIT, SHA_A, SHA_B, SHA_C, SHA_D, write_fixture  # noqa: E402

REGISTRO = "configuracion/particiones_insulares_2025.json"
MALLORCA, MENORCA, FORMENTERA, IBIZA = "0700101001", "0700201001", "0702401001", "0702601001"


def seccion(provincia="07"):
    return {"province": provincia, "municipality": "07000", "multipart": False}


def puente(u, v, source, **extra):
    data = {"u": u, "v": v, "admin_scope": "province:07", "edge_type": "maritime_group",
            "reason": "puente de prueba", "source": source}
    data.update(extra)
    return data


def validar(bridges, **kw):
    units = {s: seccion() for s in (MALLORCA, MENORCA, FORMENTERA, IBIZA)}
    return validate_topology_bridges(units=units, bridges=bridges, base_edges=[], **kw)


class RegistroReal(unittest.TestCase):
    """Los dos puentes de prueba de la auditoría, contra el registro gobernado real."""

    @classmethod
    def setUpClass(cls):
        registro = json.loads((MOTOR / REGISTRO).read_text(encoding="utf-8"))
        cls.listado = registro["territories"]["nac07"]["bridges"][0]  # el único puente de Baleares

    def test_puente_registrado_se_acepta(self):
        b = puente(self.listado["u"], self.listado["v"], f"{REGISTRO}#nac07")
        units = {self.listado["u"]: seccion(), self.listado["v"]: seccion()}
        accepted, rejected, _ = validate_topology_bridges(units=units, bridges=[b], base_edges=[])
        self.assertEqual((len(accepted), rejected), (1, []))

    def test_menorca_formentera_con_source_inexistente_se_rechaza(self):
        b = puente(MENORCA, FORMENTERA, "fichero_que_no_existe.json#nada")
        accepted, rejected, _ = validar([b])
        self.assertEqual(accepted, [])
        self.assertIn("source file does not exist: fichero_que_no_existe.json", rejected[0]["rejection_reason"])
        # sin la comprobación (política «off», el comportamiento de 1.2.0) el mismo puente se aceptaba
        self.assertEqual(len(validar([b], source_policy="off")[0]), 1)

    def test_mallorca_menorca_no_registrado_se_rechaza(self):
        b = puente(MALLORCA, MENORCA, f"{REGISTRO}#nac07")
        accepted, rejected, _ = validar([b])
        self.assertEqual(accepted, [])
        self.assertIn("bridge pair is not listed under source key nac07", rejected[0]["rejection_reason"])
        self.assertEqual(len(validar([b], source_policy="off")[0]), 1)

    def test_clave_inexistente_y_ruta_fuera_de_la_raiz_se_rechazan(self):
        for source, trozo in ((f"{REGISTRO}#no_existe", "source key does not exist"),
                              ("../LICENSE#x", "source path leaves the root"),
                              ("/etc/hostname#x", "source path leaves the root"),
                              (f"{REGISTRO}#", "source must be")):
            _, rejected, _ = validar([puente(MENORCA, FORMENTERA, source)])
            self.assertIn(trozo, rejected[0]["rejection_reason"], source)


class RegistroSintetico(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "reg.json").write_text(json.dumps({"territories": {"t1": {"bridges": [{"u": MENORCA, "v": MALLORCA}]}}}), encoding="utf-8")
        # contrato gobernado en YAML: los ids sin comillas pierden el cero inicial al leerse como enteros
        (self.root / "contrato.yaml").write_text(
            "modulos:\n  modulo_02_construir_adyacencias:\n    topology_bridges:\n"
            "      - {u: 700201001, v: 700101001, source: x}\n", encoding="utf-8")

    def test_registro_y_contrato_gobernado_resuelven_el_par_en_cualquier_orden(self):
        for source in ("reg.json#t1", "contrato.yaml#modulos.modulo_02_construir_adyacencias.topology_bridges"):
            r = resolve_bridge_source(source, MALLORCA, MENORCA, root=self.root)
            self.assertEqual(r["status"], "resolved", source)
            r = resolve_bridge_source(source, MENORCA, MALLORCA, root=self.root)
            self.assertEqual(r["status"], "resolved", source)
            r = resolve_bridge_source(source, MENORCA, FORMENTERA, root=self.root)
            self.assertEqual(r["status"], "unresolved", source)

    def test_politicas(self):
        libre = puente(MENORCA, MALLORCA, "auditoría geométrica CYL-02")
        mal = puente(MENORCA, MALLORCA, "reg.json#t2")
        ok = puente(MENORCA, MALLORCA, "reg.json#t1")
        kw = {"source_root": self.root}
        self.assertEqual(len(validar([libre], **kw)[0]), 1)            # «references»: el texto libre se acepta como hasta 1.2.0
        self.assertEqual(len(validar([ok], **kw)[0]), 1)
        self.assertEqual(len(validar([mal], **kw)[1]), 1)              # una referencia que no resuelve se rechaza
        self.assertEqual(len(validar([libre], source_policy="strict", **kw)[1]), 1)
        self.assertEqual(len(validar([ok], source_policy="strict", **kw)[0]), 1)
        self.assertEqual(len(validar([mal], source_policy="off", **kw)[0]), 1)
        with self.assertRaises(ValueError):
            validar([ok], source_policy="otra", **kw)

    def test_distancia_entre_extremos_es_un_dato_sin_umbral(self):
        ok = puente(MENORCA, MALLORCA, "reg.json#t1")
        con, _, _ = validar([ok], source_root=self.root, endpoint_distance_m={tuple(sorted((MENORCA, MALLORCA))): 36123.4567})
        sin, _, _ = validar([ok], source_root=self.root)
        self.assertEqual(con[0]["endpoint_distance_m"], 36123.457)      # 36 km y se acepta: no hay distancia máxima
        self.assertNotIn("endpoint_distance_m", sin[0])                 # sin el parámetro la salida es la de 1.2.0
        self.assertEqual({k: v for k, v in con[0].items() if k != "endpoint_distance_m"}, sin[0])


class ContratosDelArbol(unittest.TestCase):
    def test_ningun_contrato_tiene_una_referencia_que_no_resuelva(self):
        total = referencias = 0
        for f in sorted((MOTOR / "territorios").glob("*/config/*.yaml")):
            data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
            m02 = ((data.get("modulos") or {}).get("modulo_02_construir_adyacencias") or {}) if isinstance(data, dict) else {}
            for b in m02.get("topology_bridges") or []:
                total += 1
                r = resolve_bridge_source(b.get("source"), b.get("u"), b.get("v"))
                self.assertNotEqual(r["status"], "unresolved", f"{f.relative_to(ROOT)}: {b.get('u')}-{b.get('v')}: {r.get('reason')}")
                referencias += r["status"] == "resolved"
        self.assertGreater(total, 0)
        self.assertGreater(referencias, 0, "control positivo: los contratos insulares (nac07, nac35, nac38) citan el registro")


class PuertaDeConectividad(unittest.TestCase):
    """Grafo desconexo + contrato sin `require_*`: M03 sale con 0 y la puerta pre-M04 debe BLOQUEAR."""

    def m03_sintetico(self, d: Path, aristas):
        x0, y0 = 500000.0, 4600000.0
        filas = [("0100101001", box(x0, y0, x0 + 1000, y0 + 1000)), ("0100101002", box(x0 + 1000, y0, x0 + 2000, y0 + 1000)),
                 ("0100201001", box(x0 + 5000, y0, x0 + 6000, y0 + 1000)), ("0100201002", box(x0 + 6000, y0, x0 + 7000, y0 + 1000))]
        gdf = gpd.GeoDataFrame({"CUSEC_KEY": [f[0] for f in filas], "CUMUN": ["01001", "01001", "01002", "01002"], "CPRO": "01",
                                "NMUN": "x", "POP_2025": [100, 100, 100, 100]}, geometry=[f[1] for f in filas], crs=25830)
        (d / "s.geojson").write_text(gdf.to_json(), encoding="utf-8")
        with zipfile.ZipFile(d / "s.geojson.zip", "w") as z:
            z.write(d / "s.geojson", "s.geojson")
        (d / "e.jsonl").write_text("".join(json.dumps({"u": u, "v": v, "edge_type": "geometric"}) + "\n" for u, v in aristas), encoding="utf-8")
        estado = d / "m03-state"
        estado.mkdir()
        contrato = {
            "meta": {"year": 2025, "territory_id": "synth", "source_population_year": 2025, "source_section_year": 2025},
            "validation": {"require_one_graph_component_per_province": False, "require_connected_municipalities": False},
            "modulos": {"modulo_03_construir_grafo": {
                "in_geojson": str(d / "s.geojson.zip"), "in_edges_jsonl": str(d / "e.jsonl"), "id_field": "CUSEC_KEY",
                "pop_field": "POP_2025", "out_graph_json": str(d / "g.json"), "out_report": str(estado / "report.json")}},
        }
        (d / "c.yaml").write_text(yaml.safe_dump(contrato), encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "PYTHONHASHSEED"}
        p = subprocess.run([sys.executable, str(MOTOR / "modulos/03_construir_grafo.py"), "--params", str(d / "c.yaml")],
                           capture_output=True, text=True, env=env)
        return p, estado

    def construir(self, root: Path, aristas, nombre):
        """Ejecuta M03 sobre el grafo sintético y arma la evidencia pre-M04 de «demo» con su informe."""
        carpeta = root / nombre
        carpeta.mkdir()
        p, estado = self.m03_sintetico(carpeta, aristas)
        self.assertEqual(p.returncode, 0, p.stderr[-400:])  # M03 deja pasar el grafo: el contrato no exige conectividad

        def evidencia():
            with patch("herramientas.materializar_evidencia_pre_m04._git_head", return_value=COMMIT):
                return build_evidence(
                    root_dir=root, territory_id="demo", edition="2025", run_id=123,
                    contract_path="territorios/demo/config/demo_2025.yaml", m03_state_dir=estado,
                    partition_job=root / "job.json", m03_artifact_sha256=SHA_C, m03u_artifact_sha256=SHA_D,
                    partition_artifact_sha256=SHA_A)

        return json.loads((estado / "report.json").read_text(encoding="utf-8")), evidencia

    def puerta(self, root, evidence):
        prep = {"run_id": 123, "artifact_name": "ddd-source-package-demo-2025-123", "artifact_sha256": SHA_A,
                "package_sha256": SHA_B, "compatibility_identity_sha256": SHA_C, "population_year": 2025, "section_year": 2025}
        return generation_enablement(
            root_dir=root, contract_path="territorios/demo/config/demo_2025.yaml", territory_id="demo",
            certified_product_ready=False, first_generation_evidence=evidence, preparation_evidence=prep, require_source=True)

    def test_grafo_desconexo_sin_require_queda_bloqueado_y_el_conexo_pasa(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_fixture(root, partitioned=False)  # contrato «demo»: 4 secciones y 400 habitantes en el baseline de la fuente
            conexo, evidencia_conexa = self.construir(
                root, [("0100101001", "0100101002"), ("0100101002", "0100201001"), ("0100201001", "0100201002")], "conexo")
            desconexo, evidencia_desconexa = self.construir(
                root, [("0100101001", "0100101002"), ("0100201001", "0100201002")], "desconexo")
            self.assertEqual(conexo["global_component_audit"]["components"], 1)
            self.assertEqual(desconexo["global_component_audit"]["components"], 2)  # dos islas de dos secciones
            self.assertEqual(desconexo["nodes"], conexo["nodes"])  # mismo nº de secciones y población: solo cambia la conectividad
            self.assertEqual(desconexo["total_pop"], conexo["total_pop"])

            # control positivo: con el grafo conexo la misma puerta deja pasar
            evidencia = evidencia_conexa()
            self.assertEqual(evidencia["graph"]["global_components"], 1)
            self.assertEqual(self.puerta(root, evidencia), {"allowed": True, "route": "validated_pre_m04_topology"})

            # con el desconexo, `build_evidence` ya se niega a materializar la evidencia
            with self.assertRaisesRegex(ValueError, "grafo territorial no supera conectividad administrativa"):
                evidencia_desconexa()

            # y si alguien arma esa evidencia a mano con los contadores del informe desconexo, la puerta la bloquea
            evidencia["graph"]["global_components"] = desconexo["global_component_audit"]["components"]
            gate = self.puerta(root, evidencia)
            self.assertFalse(gate["allowed"])
            self.assertEqual(gate["capability"], "CAP_PRE_M04_EVIDENCE")
            self.assertIn("grafo territorial no supera conectividad administrativa", gate["reason"])


if __name__ == "__main__":
    unittest.main()
