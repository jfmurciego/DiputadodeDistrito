"""T-655: la puerta de validación pasa de workflow reutilizable a acción compuesta, con paridad paso a paso.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-16 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
La copia congelada del workflow 1.6.1 (`fixtures/t655/`, con sha256) es la referencia: la acción compuesta debe llevar los mismos
pasos, con los mismos `run:`, el mismo `env` (las claves de R2 y las variables entran por entradas de la acción: una acción no lee
`secrets` ni `vars`) y las mismas salidas. Los cinco llamadores (cuatro puertas de P00 y `validar_m08` de P70) pasan las mismas entradas
que antes y exponen las mismas salidas; el workflow reutilizable ya no existe. No ejecuta nada.
"""
from __future__ import annotations

import hashlib
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
VIEJO = ROOT / "pruebas/tests/fixtures/t655/_reutilizable-puerta-validacion_1.6.1.yml"
SHA_VIEJO = "c14c209e5ae5f40d58f446ff1f90a776db2d097aac2257c4e9dca124a6738a4b"
ACCION = ROOT / ".github/actions/puerta-validacion/action.yml"
LLAMADORES = {"p00-cadena.yml": ("puerta_01", "puerta_02", "puerta_03", "puerta_04"), "p70-archivo.yml": ("validar_m08",)}
SALIDAS = ("decision", "artifact_digest", "phase_decision", "run_id", "artifact_name")
SECRETOS = {
    "${{ secrets.R2_ACCESS_KEY_ID }}": "${{ inputs.r2_access_key_id }}",
    "${{ secrets.R2_SECRET_ACCESS_KEY }}": "${{ inputs.r2_secret_access_key }}",
    "${{ secrets.R2_ACCESS_KEY_ID != '' && (vars.R2_ACCOUNT_ID || secrets.R2_ACCOUNT_ID) || '' }}":
        "${{ inputs.r2_access_key_id != '' && inputs.r2_account_id || '' }}",
    "${{ secrets.R2_ACCESS_KEY_ID != '' && vars.R2_BUCKET || '' }}": "${{ inputs.r2_access_key_id != '' && inputs.r2_bucket || '' }}",
    "${{ vars.R2_ACCOUNT_ID || secrets.R2_ACCOUNT_ID }}": "${{ inputs.r2_account_id }}",
    "${{ vars.R2_BUCKET }}": "${{ inputs.r2_bucket }}",
}


def _cargar(ruta: Path) -> dict:
    return yaml.safe_load(ruta.read_text(encoding="utf-8"))


class Paridad(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.viejo = _cargar(VIEJO)
        cls.accion = _cargar(ACCION)
        cls.pasos_viejos = cls.viejo["jobs"]["validar"]["steps"]
        cls.pasos = cls.accion["runs"]["steps"]

    def test_copia_congelada_y_workflow_retirado(self):
        self.assertTrue(VIEJO.is_file())
        self.assertIn("VERSIÓN: 1.6.1", VIEJO.read_text(encoding="utf-8"))
        self.assertFalse((ROOT / ".github/workflows/_reutilizable-puerta-validacion.yml").exists())
        self.assertEqual(self.accion["runs"]["using"], "composite")
        self.assertEqual(hashlib.sha256(VIEJO.read_bytes()).hexdigest(), SHA_VIEJO)  # la referencia no se toca

    def test_mismas_entradas_y_salidas(self):
        entradas_viejas = self.viejo[True]["workflow_call"]["inputs"]
        for k, v in entradas_viejas.items():
            self.assertEqual(self.accion["inputs"][k]["required"], v["required"], k)
            self.assertEqual(self.accion["inputs"][k].get("default"), v.get("default"), k)
        extra = set(self.accion["inputs"]) - set(entradas_viejas)
        self.assertEqual(extra, {"r2_access_key_id", "r2_secret_access_key", "r2_account_id", "r2_bucket"})
        for k in extra:
            self.assertEqual(self.accion["inputs"][k]["default"], "", k)  # sin claves: la puerta sigue (PUERTA_EVIDENCIA_SIN_R2)
        self.assertEqual(set(self.viejo[True]["workflow_call"]["outputs"]), set(SALIDAS))
        for k in SALIDAS:
            self.assertEqual(self.accion["outputs"][k]["value"], "${{ steps.gate.outputs.%s }}" % k)
            self.assertEqual(self.viejo[True]["workflow_call"]["outputs"][k]["value"], "${{ jobs.validar.outputs.%s }}" % k)
            self.assertEqual(self.viejo["jobs"]["validar"]["outputs"][k], "${{ steps.gate.outputs.%s }}" % k)

    def test_mismos_pasos_con_el_mismo_run(self):
        viejos = [s for s in self.pasos_viejos if not str(s.get("uses", "")).startswith("actions/checkout")]
        nuevos = [s for s in self.pasos if not str(s.get("uses", "")).startswith("actions/checkout")]
        self.assertEqual([s.get("name") for s in nuevos], [s.get("name") for s in viejos])
        self.assertEqual([s.get("id") for s in nuevos], [s.get("id") for s in viejos])
        self.assertEqual([s.get("if") for s in nuevos], [s.get("if") for s in viejos])
        for n, v in zip(nuevos, viejos):
            self.assertEqual(n["run"], v["run"], v.get("name"))
            self.assertEqual(n["shell"], "bash", v.get("name"))

    def test_mismo_env_con_las_claves_por_entrada(self):
        viejos = [s for s in self.pasos_viejos if "env" in s]
        nuevos = {s.get("name"): s for s in self.pasos if "env" in s}
        for v in viejos:
            n = nuevos[v["name"]]
            esperado = {k: SECRETOS.get(x, x) for k, x in v["env"].items()}
            esperado["PYTHONPATH"] = self.viejo["env"]["PYTHONPATH"]  # antes `env` del workflow; ahora en cada paso
            self.assertEqual(n["env"], esperado, v["name"])
        for n in self.pasos:
            if n.get("shell"):
                self.assertEqual(n["env"]["PYTHONPATH"], self.viejo["env"]["PYTHONPATH"], n.get("name"))
        cuerpo = ACCION.read_text(encoding="utf-8").split("\nruns:", 1)[1]
        self.assertNotRegex(cuerpo, r"\$\{\{[^}]*\b(secrets|vars)\.")  # una acción no lee `secrets` ni `vars`: todo entra por `inputs`

    def test_checkout_del_codigo_a_validar_y_evidencia_siempre(self):
        co = next(s for s in self.pasos if str(s.get("uses", "")).startswith("actions/checkout@"))
        co_viejo = next(s for s in self.pasos_viejos if str(s.get("uses", "")).startswith("actions/checkout@"))
        self.assertEqual(co["with"], co_viejo["with"])
        self.assertEqual(co["uses"].split(" ")[0], co_viejo["uses"].split(" ")[0])  # misma versión fijada por sha
        evidencia = next(s for s in self.pasos if s.get("name") == "Conservar evidencia de la puerta")
        self.assertEqual(evidencia["if"], "always()")
        self.assertEqual(self.pasos[-1]["name"], "Conservar evidencia de la puerta")


class Llamadores(unittest.TestCase):
    def test_cada_llamador_pasa_las_mismas_entradas_y_expone_las_mismas_salidas(self):
        for fichero, jobs in LLAMADORES.items():
            doc = _cargar(ROOT / ".github/workflows" / fichero)["jobs"]
            for j in jobs:
                with self.subTest(fichero=fichero, job=j):
                    job = doc[j]
                    self.assertNotIn("uses", job)
                    self.assertNotIn("environment", job)
                    self.assertEqual(job["permissions"], {"contents": "read", "actions": "read"})
                    self.assertEqual(set(job["outputs"]), set(SALIDAS))
                    for k in SALIDAS:
                        self.assertEqual(job["outputs"][k], "${{ steps.puerta.outputs.%s }}" % k)
                    pasos = job["steps"]
                    self.assertEqual(pasos[0]["with"], {"sparse-checkout": ".github/actions"})
                    puerta = pasos[1]
                    self.assertEqual((puerta["id"], puerta["uses"]), ("puerta", "./.github/actions/puerta-validacion"))
                    con = puerta["with"]
                    accion = _cargar(ACCION)["inputs"]
                    self.assertEqual(set(con) - set(accion), set(), "entrada inexistente")
                    for req in ("phase", "territory_id", "data_edition", "run_id", "artifact_name"):
                        self.assertIn(req, con)
                    self.assertEqual(con["r2_access_key_id"], "${{ secrets.R2_ACCESS_KEY_ID }}")
                    self.assertEqual(con["r2_secret_access_key"], "${{ secrets.R2_SECRET_ACCESS_KEY }}")
                    self.assertEqual(con["r2_account_id"], "${{ vars.R2_ACCOUNT_ID || secrets.R2_ACCOUNT_ID }}")
                    self.assertEqual(con["r2_bucket"], "${{ vars.R2_BUCKET }}")

    def test_las_fases_de_la_cadena_no_cambian(self):
        doc = _cargar(ROOT / ".github/workflows/p00-cadena.yml")["jobs"]
        fases = [doc[j]["steps"][1]["with"]["phase"] for j in LLAMADORES["p00-cadena.yml"]]
        self.assertEqual(fases, ["territorial_source", "territorial_product", "electoral_source", "electoral_product"])

    def test_nadie_usa_ya_el_workflow_reutilizable(self):
        for f in sorted((ROOT / ".github/workflows").glob("*.yml")):
            codigo = "\n".join(l for l in f.read_text(encoding="utf-8").splitlines() if not l.lstrip().startswith("#"))  # las cabeceras lo citan
            self.assertNotIn("_reutilizable-puerta-validacion", codigo, f.name)

    def test_los_consumidores_leen_las_mismas_salidas(self):
        """Todo `needs.<puerta>.outputs.X` de los workflows existe en las salidas del llamador."""
        for fichero, jobs in LLAMADORES.items():
            texto = (ROOT / ".github/workflows" / fichero).read_text(encoding="utf-8")
            for j in jobs:
                for m in re.finditer(rf"needs\.{j}\.outputs\.(\w+)", texto):
                    self.assertIn(m.group(1), SALIDAS, (fichero, j))


if __name__ == "__main__":
    unittest.main()
