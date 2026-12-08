# PROYECTO: Diputado de Distrito
# CLASE: test (T-613: funciones de la 00 antigua en P00 Campaña y su cadena)
# VERSIÓN: 1.0.1 · FECHA: 2026-12-01 · ESTADO: candidato
# CAMBIOS 1.0.1: T-591a-3c (D-251): las comparaciones con la 00 y la Legislatura (en retirada) pasan a valores fijos.
# ANTERIOR: archivo/legacy/tests/test_t613_funciones_p00_v1.0.0_20261201.py
# MOTIVO: D-245 retira la 00 (`ejecucion-completa-proyecto.yml`) y la Legislatura (`preparacion-legislatura-vigente.yml`).
#   Las cuatro funciones que el Planificador conserva y FROM_START_CONTRACT_BLOCK tienen sitio en p00-campana.yml o
#   p00-cadena.yml; aquí, los equivalentes de las aserciones de la 00 que las fijaban (las de la 00 siguen en sus tests
#   mientras el fichero exista). Sin red, sin R2 y sin escribir en motor/territorios/: almacén y git temporales.
import json
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows"
sys.path.insert(0, str(ROOT))
from herramientas import p00_funciones as pf  # noqa: E402

REC = "Recuperar resultados ya calculados"


def cargar(nombre):
    return yaml.safe_load((WF / nombre).read_text(encoding="utf-8"))


def paso(job, ident):
    return next(s for s in job["steps"] if s.get("id") == ident)


# T-591a-3c: entradas con que la 00 (retirada) llamaba a P72; la P00 llama con las mismas.
ENTRADAS_P72 = {"artifact_name", "artifact_sha256", "confirm_recovery", "data_edition", "expected_context_fingerprint",
                "source_commit", "source_run_id", "territory_id"}

class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.campana = cargar("p00-campana.yml")
        cls.cadena = cargar("p00-cadena.yml")
        cls.j = cls.cadena["jobs"]
        cls.c = cls.campana["jobs"]


class TerritorialOnlyP00(Base):
    """`territorial_only` de la 00 → «Qué producir: Solo el mapa»; `cadena_electoral` → «Mapa y resultados»."""

    def test_selector_sin_parametros_tecnicos_y_por_defecto_como_hoy(self):
        e = self.campana[True]["workflow_dispatch"]["inputs"]["alcance"]
        self.assertEqual((e["description"], e["type"], e["default"], e["options"]),
                         ("Qué producir", "choice", "Mapa y resultados", ["Mapa y resultados", "Solo el mapa"]))
        self.assertEqual(self.c["cadena"]["with"]["alcance"],
                         "${{ inputs.alcance == 'Solo el mapa' && 'territorial' || 'completo' }}")
        self.assertEqual(self.cadena[True]["workflow_call"]["inputs"]["alcance"]["default"], "completo")

    def test_solo_el_mapa_omite_lo_electoral_y_no_toca_lo_territorial(self):
        self.assertIn("needs.plan.outputs.electoral == 'true'", self.j["p12"]["if"])
        self.assertIn("needs.plan.outputs.electoral == 'true'", self.j["puerta_03"]["if"])
        self.assertIn("needs.puerta_03.result == 'success'", self.j["p30"]["if"])  # sin puerta 03 no hay P30 ni puerta 04
        self.assertIn("needs.p30.result == 'success'", self.j["puerta_04"]["if"])
        for job in ("p11", "puerta_01", "acreditar", "p20", "puerta_02", "cerrar_p20"):
            self.assertNotIn("electoral", self.j[job]["if"], job)  # la parte territorial no depende del alcance
        self.assertNotIn("puerta_03", self.j["p20"]["needs"])  # como `generar` de la 00: 02 no espera a 03
        env10 = paso(self.j["cerrar_p10"], "cerrar")["env"]
        self.assertEqual(env10["OBLIGATORIOS"],
                         "${{ needs.plan.outputs.electoral == 'false' && 'plan p11 puerta_01' || 'plan p11 puerta_01 p12' }}")
        cerrar, territorial = paso(self.j["cerrar_p30"], "cerrar"), paso(self.j["cerrar_p30"], "cerrar_territorial")
        self.assertEqual(cerrar["env"]["OBLIGATORIOS"], "puerta_03 p30 puerta_04")  # con parte electoral, como la 1.1.0
        # T-591b: además, la parte electoral pendiente (fuente no apta o par incompatible) cierra por `cerrar_territorial`
        self.assertEqual((cerrar["if"], territorial["if"]), (
            "${{ needs.plan.outputs.electoral != 'false' && needs.cerrar_p10.outputs.electoral_pendiente != 'true' }}",
            "${{ needs.plan.outputs.electoral == 'false' || needs.cerrar_p10.outputs.electoral_pendiente == 'true' }}"))
        self.assertEqual((territorial["env"]["OBLIGATORIOS"], territorial["run"]), ("", cerrar["run"]))
        self.assertEqual(self.j["cerrar_p30"]["outputs"]["sano"],
                         "${{ steps.cerrar.outputs.sano || steps.cerrar_territorial.outputs.sano }}")
        self.assertIn('"alcance":"{6}"', env10["HUELLAS"])
        self.assertIn("needs.plan.outputs.alcance", env10["HUELLAS"])

    def test_el_alcance_se_resuelve_antes_de_los_jobs_electorales(self):
        pasos = [s.get("id") for s in self.j["plan"]["steps"]]
        self.assertLess(pasos.index("plan"), pasos.index("funciones"))
        self.assertEqual(self.j["plan"]["outputs"]["electoral"], "${{ steps.funciones.outputs.electoral }}")
        self.assertEqual(pf.plan_funciones({}, alcance="territorial", reutilizar=True, modo_p20="x", acreditar=False,
                                           root_dir=ROOT)["electoral"], False)
        self.assertEqual(pf.plan_funciones({}, alcance="completo", reutilizar=True, modo_p20="x", acreditar=False,
                                           root_dir=ROOT)["electoral"], True)
        with self.assertRaisesRegex(pf.BloqueoPlan, "ALCANCE_NO_VALIDO"):
            pf.plan_funciones({}, alcance="territorial_only", reutilizar=True, modo_p20="x", acreditar=False, root_dir=ROOT)

    def test_cadena_electoral_en_el_mismo_run_sin_relanzar_ni_publicar(self):
        """Lo que `encadenar_par_y_04` hacía relanzando la 00: P30 tras la puerta 02 en la misma cadena."""
        self.assertIn("puerta_02", self.j["p30"]["needs"])
        self.assertIn("needs.cerrar_p20.outputs.sano == 'true'", self.j["puerta_03"]["if"])
        texto = (WF / "p00-cadena.yml").read_text(encoding="utf-8")
        self.assertNotIn("dispatches", texto)  # NO HACE: lanzar ejecuciones por la API
        self.assertNotIn("p40-publicacion.yml", texto)  # el eslabón electoral nunca publica: solo la campaña, tras el cierre
        self.assertEqual(self.cadena["permissions"], {"contents": "read", "actions": "read"})
        self.assertEqual(self.j["p20"]["with"]["motor"], "motor2")  # hereda motor2, como la cadena electoral de la 00


class FromStartContractBlock(Base):
    PLAN = {"execution_mode": "from_start", "run_prepare_territorial": True, "pre_m04_accreditation_planned": True,
            "run_generate": True, "run_prepare_electoral": True, "run_incorporate": True,
            "electoral_activation": {"execution": "EXECUTE"}}

    def llamar(self, plan, reutilizar=False, alcance="completo"):
        return pf.plan_funciones(plan, alcance=alcance, reutilizar=reutilizar, modo_p20="Ejecutar desde el principio",
                                 acreditar=True, root_dir=ROOT)

    def test_contrato_completo_pasa(self):
        self.assertFalse(self.llamar(dict(self.PLAN))["replan"])

    def test_omitir_una_fase_obligatoria_bloquea(self):
        for k in ("run_prepare_territorial", "pre_m04_accreditation_planned", "run_generate", "run_prepare_electoral",
                  "run_incorporate"):
            with self.subTest(k=k), self.assertRaisesRegex(pf.BloqueoPlan, f"FROM_START_CONTRACT_BLOCK: .*{k}"):
                self.llamar({**self.PLAN, k: False})

    def test_solo_el_mapa_no_exige_las_fases_electorales(self):
        self.llamar({**self.PLAN, "run_prepare_electoral": False, "run_incorporate": False}, alcance="territorial")

    def test_no_consume_fuentes_preparadas(self):
        with self.assertRaisesRegex(pf.BloqueoPlan, "FROM_START_CONTRACT_BLOCK: from_start no puede consumir"):
            self.llamar(dict(self.PLAN), reutilizar=True)

    def test_regenerar_acredita_siempre(self):
        """T-744: con evidencia válida en main el plan de Regenerar daba acreditar=false y P20 caía en CAP_PRE_M04_EVIDENCE."""
        plan = {"execution_mode": "catalog_source", "pre_m04_accreditation_planned": False}
        r = pf.plan_funciones(plan, alcance="completo", reutilizar=True, modo_p20="Ejecutar desde el principio",
                              acreditar=False, root_dir=ROOT)
        self.assertEqual((r["modo_p20"], r["acreditar"], r["replan"]), ("Ejecutar desde el principio", True, False))
        self.assertIs(plan["pre_m04_accreditation_planned"], True)

    def test_otros_modos_no_se_tocan(self):
        for modo in ("reuse", "from_start"):
            with self.subTest(modo=modo):
                plan = {"execution_mode": modo, "pre_m04_accreditation_planned": False}
                if modo == "from_start":
                    plan = {**self.PLAN}
                r = pf.plan_funciones(plan, alcance="completo", reutilizar=modo == "reuse",
                                      modo_p20="Ejecutar desde el principio", acreditar=modo == "from_start", root_dir=ROOT)
                self.assertEqual((r["modo_p20"], r["acreditar"], r["replan"]),
                                 ("Ejecutar desde el principio", modo == "from_start", False))
                self.assertIs(plan["pre_m04_accreditation_planned"], modo == "from_start")

    def test_cli_sale_con_2_y_el_codigo_impreso(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            plan = Path(d) / "plan.json"
            plan.write_text(json.dumps({**self.PLAN, "run_generate": False}), encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT / "motor/herramientas/p00_funciones.py"), "plan", "--plan", str(plan),
                                "--reutilizar", "false", "--modo-p20", "Ejecutar desde el principio", "--acreditar", "true"],
                               capture_output=True, text=True, cwd=d)
        self.assertEqual(r.returncode, 2)
        self.assertIn("::error::FROM_START_CONTRACT_BLOCK", r.stderr)
        self.assertEqual(r.stdout, "")

    def test_la_cadena_lo_ejecuta_antes_de_cualquier_fase(self):
        f = paso(self.j["plan"], "funciones")
        self.assertIn("motor/herramientas/p00_funciones.py plan --plan .ddd-cadena/plan.json", f["run"])
        self.assertEqual(self.j["p11"]["needs"], "plan")
        self.assertIn('"Ejecutar desde el principio") modo=from_start; reutilizar=false', paso(self.j["plan"], "plan")["run"])


class Replanificacion(Base):
    def test_compatible_o_sin_producto_no_replanifica(self):
        for reuse in ({"available": False, "compatible": False}, {"available": True, "compatible": True}):
            with self.subTest(reuse=reuse):
                plan = {"execution_mode": "reuse", "optimization_algorithm": "Canónico"}
                r = pf.plan_funciones(plan, alcance="completo", reutilizar=True, modo_p20="Reutilizar progreso existente",
                                      acreditar=False, root_dir=ROOT, territorial={"geometric_reuse": reuse})
                self.assertEqual((r["replan"], r["modo_p20"]), (False, "Reutilizar progreso existente"))

    def test_solo_con_reutilizar(self):
        for modo in ("catalog_source", "from_start"):
            self.assertFalse(pf.replanificar({"execution_mode": modo}, {"geometric_reuse": {"available": True}}, root_dir=ROOT))

    def test_recibo_ilegible_con_producto_previo_falla_cerrado(self):
        """Revisión de #1162: sin recibo no se sabe si el producto previo es reutilizable; no se respalda en silencio."""
        import tempfile
        plan = {"execution_mode": "reuse", "territory_name": "Territorio que no existe", "edition": "2025",
                "optimization_algorithm": "Canónico",
                "existing": {"territorial_product": {"run_id": 123, "artifact_name": "ddd-state-123-M06"}}}
        with self.assertRaisesRegex(pf.BloqueoPlan, "TERRITORIAL_REPLAN_BLOCK: recibo territorial no legible con producto previo 123"):
            pf.recibo_territorial(plan, root_dir=ROOT)
        with tempfile.TemporaryDirectory() as d:  # por la CLI: código 2 y la causa impresa, sin salidas
            ruta = Path(d) / "plan.json"
            ruta.write_text(json.dumps(plan), encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT / "motor/herramientas/p00_funciones.py"), "plan", "--plan", str(ruta),
                                "--reutilizar", "true", "--modo-p20", "Reutilizar progreso existente", "--acreditar", "false",
                                "--root-dir", str(ROOT)], capture_output=True, text=True, cwd=d)
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertIn("::error::TERRITORIAL_REPLAN_BLOCK", r.stderr)
        # Control negativo: sin producto previo no hay nada que replanificar y se sigue como hoy.
        plan["existing"] = {"territorial_product": {}}
        self.assertIsNone(pf.recibo_territorial(plan, root_dir=ROOT))

    def test_misma_funcion_que_la_00(self):
        texto = (ROOT / "motor/herramientas/p00_funciones.py").read_text(encoding="utf-8")
        self.assertIn("from herramientas.resolver_ejecucion_completa import replan_generation_for_incompatible_product", texto)
        self.assertIn("resolve_territorial_source", texto)  # el recibo territorial, como `resolve-territorial` de la 00

    def test_la_cadena_usa_el_modo_replanificado(self):
        out = self.j["plan"]["outputs"]
        self.assertEqual((out["modo_p20"], out["acreditar"]),
                         ("${{ steps.funciones.outputs.modo_p20 }}", "${{ steps.funciones.outputs.acreditar }}"))
        self.assertEqual(self.j["p20"]["with"]["execution_mode"], "${{ needs.plan.outputs.modo_p20 }}")
        self.assertIn("needs.plan.outputs.acreditar == 'true'", self.j["acreditar"]["if"])


class ParLegislaturaP00(Base):
    """`registrar_par` de la Legislatura (prepare_one) → job `par` de la cadena, en ensayo."""

    def test_par_tras_las_dos_fuentes_y_antes_de_p20(self):
        par = self.j["par"]
        self.assertEqual(par["needs"], ["plan", "p11", "puerta_01", "p12"])
        self.assertIn("needs.p12.result == 'success'", par["if"])
        self.assertIn("par", self.j["cerrar_p10"]["needs"])
        env = paso(self.j["cerrar_p10"], "cerrar")["env"]
        self.assertIn('"par":"{4}"', env["RESULTADOS"])  # un fallo aparta (FALLO_NO_CONTROLADO); saltado no
        self.assertNotIn("par", env["OBLIGATORIOS"])
        self.assertIn("needs.par.outputs.pair_sha256", env["HUELLAS"])

    def test_mismo_registro_que_la_legislatura(self):
        par = self.j["par"]["steps"]
        verif = lambda pasos: next(s["run"] for s in pasos if s.get("name") == "Verificar artefactos efectivos completos")
        # T-591a-3c: la Legislatura se retira; la igualdad con su paso pasa a las frases del paso (abajo).
        for frase in ('[[ "$total" == "$received" ]]', "exit 63", "exit 64", '[[ "$digest" == "$expected" ]]'):
            self.assertIn(frase, verif(par))
        self.assertEqual(verif(par).count("gh api --paginate --slurp"), 1)
        texto = "\n".join(s.get("run", "") for s in par)
        for frase in ("resolver_preparacion_legislatura.py", '.plans[0].electoral_action == "REUSE"',
                      "registrar_par_fuentes_legislatura.py", "--persist --target-branch main --max-attempts 4",
                      "catalogo_preparacion.py --root-dir . validate", "--verify-only"):
            self.assertIn(frase, texto)

    def test_en_ensayo_sin_escribir_en_github(self):
        par = self.j["par"]
        self.assertNotIn("environment", par)
        self.assertNotIn("permissions", par)  # hereda contents: read de la cadena (D-163)
        texto = "\n".join(s.get("run", "") for s in par["steps"])
        self.assertNotIn("DDD_REGISTRO_APP", json.dumps(par, ensure_ascii=False))
        self.assertTrue(self.cadena[True]["workflow_call"]["inputs"]["campana"]["required"])
        self.assertIn("campana_registro.py ensayo", texto)
        self.assertIn("--antes 13", texto)
        self.assertIn("--orden 13 --nombre par", texto)
        self.assertEqual(par["steps"][0]["with"]["persist-credentials"], False)
        for s in par["steps"]:
            if "run" in s:
                subprocess.run(["bash", "-n"], input=s["run"], text=True, check=True)

    def test_orden_de_captura_entre_p12_y_p20(self):
        p10 = (WF / "p10-fuentes.yml").read_text(encoding="utf-8")
        p20 = (WF / "p20-distritos.yml").read_text(encoding="utf-8")
        self.assertIn("--orden 12 --nombre p12_registrar", p10)
        self.assertIn("--antes 20)", p20)  # P20 re-aplica el par (13 < 20)

    def test_las_rutas_del_par_se_pueden_capturar(self):
        sys.path.insert(0, str(ROOT / "motor/herramientas"))
        import campana_estado as ce
        import campana_registro as cr
        patron = ce.rutas_robot(ROOT)
        self.assertTrue(cr._admitida("motor/territorios/aut11/evidencia/pares_fuentes/2025/" + "a" * 64 + ".json", patron))
        self.assertTrue(cr._admitida("motor/configuracion/catalogo_preparacion.yaml", patron))


class RecuperacionP00(Base):
    """`detectar_recuperacion_electoral` + `recuperar_electoral` de la 00 → «Cómo empezar: Recuperar…» de P00."""

    def test_opcion_en_castellano_llano(self):
        self.assertIn(REC, self.campana[True]["workflow_dispatch"]["inputs"]["inicio"]["options"])
        self.assertIn(f"inputs.inicio != '{REC}'", self.c["cadena"]["if"])
        for job in ("cierre_main", "cierre_rama"):
            self.assertIn(f"inputs.inicio != '{REC}'", self.c[job]["if"], job)

    def test_detector_identico_al_de_la_00(self):
        rec = self.c["recuperacion"]
        # T-591a-3c: la 00 se retira; su paso «detect» (idéntico hasta hoy) queda fijado por sus frases.
        self.assertIn("Resolver y acreditar candidato huérfano", [p.get("name") for p in rec["steps"]])
        self.assertEqual(paso(rec, "detect")["run"].count("gh api --paginate --slurp"), 2)
        self.assertIn("detectar_producto_electoral_huerfano resolve", paso(rec, "detect")["run"])
        self.assertNotIn("environment", rec)  # solo lee: la app de registro solo en cierre_main (3b)
        self.assertNotIn("DDD_REGISTRO_APP", json.dumps(rec, ensure_ascii=False))
        self.assertEqual(rec["permissions"], {"contents": "read", "actions": "read"})
        self.assertIn("github.ref == 'refs/heads/main'", rec["if"])
        self.assertIn("RECUPERACION_UN_TERRITORIO", paso(rec, "ctx")["run"])

    def test_p72_con_las_mismas_entradas_que_la_00(self):
        r = self.c["recuperar"]
        self.assertEqual(r["uses"], "./.github/workflows/p70-archivo.yml")  # T-591a-3c: antes, igual que la 00
        self.assertEqual(set(r["with"]), ENTRADAS_P72)
        self.assertIs(r["with"]["confirm_recovery"], True)
        self.assertIn("needs.recuperacion.outputs.recover == 'true'", r["if"])
        self.assertEqual(r["permissions"], {"contents": "write", "actions": "read"})
        p70 = cargar("p70-archivo.yml")
        for job in p70["jobs"].values():  # un reutilizable no puede pedir más que el llamador (startup_failure)
            for k, v in (job.get("permissions") or {}).items():
                if v == "write":
                    self.assertEqual(r["permissions"].get(k), "write", k)

    def test_resultado_cuenta_la_recuperacion(self):
        res = self.c["resultado"]
        self.assertTrue({"recuperacion", "recuperar"} <= set(res["needs"]))
        run = next(s for s in res["steps"] if s.get("name") == "Resultado de la campaña")["run"]
        self.assertIn('if [[ "$RECUPERAR" == true ]]', run)
        self.assertLess(run.index('if [[ "$RECUPERAR" == true ]]'), run.index("campana_estado.py resultado"))
        subprocess.run(["bash", "-n"], input=run, text=True, check=True)


class ManifiestoTerritorial(unittest.TestCase):
    """El cierre escribe un manifiesto `territorial_only` (como el de la 00) para «Solo el mapa»."""

    def test_argumentos_del_manifiesto(self):
        import tempfile
        sys.path.insert(0, str(ROOT / "motor/herramientas"))
        import campana_estado as ce
        import campana_registro as cr
        from tests.test_t379_3b_campana_registro import huellas_cadena
        with tempfile.TemporaryDirectory() as d:
            alm = ce.almacen(f"dir:{d}/alm")
            ce.guardar_semaforo(alm, "900", ce.comprobar("aut11", "vigente"))
            h = huellas_cadena("aut11")
            h["P10"]["alcance"] = "territorial"
            h["P30"] = {"alcance": "territorial"}
            for p in ce.PASOS:
                ce.empezar(alm, "900", "aut11", p, 1)
                ce.registrar(alm, "900", "aut11", p, 1, "ok", huellas=h[p])
            args = cr.argumentos_manifiesto(alm, "900", "aut11", "900", "a" * 40, Path(d) / "o.json")
            self.assertEqual(args[args.index("--publication-mode-effective") + 1], "territorial_only")
            self.assertEqual(args[args.index("--incorporate-executed") + 1], "false")
            self.assertEqual(args[args.index("--prepare-electoral-result") + 1], "skipped")
            self.assertNotIn("--electoral-product-run-id", args)
            out = Path(d) / "m.json"
            subprocess.run([sys.executable, str(cr.ESCRITOR), *args, "--root-dir", str(ROOT), "--output", str(out)],
                           check=True, capture_output=True, text=True)
            m = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(m["publication_mode_effective"], "territorial_only")
            self.assertEqual(m["status"], "SUCCESS")
            # Control negativo: con alcance completo y sin puertas 03/04 sigue fallando cerrado.
            h["P10"]["alcance"] = "completo"
            ce.empezar(alm, "900", "aut11", "P10", 2)
            ce.registrar(alm, "900", "aut11", "P10", 2, "ok", huellas=h["P10"])
            with self.assertRaisesRegex(cr.RegistroError, "CIERRE_MANIFIESTO_INCOMPLETO"):
                cr.argumentos_manifiesto(alm, "900", "aut11", "900", "a" * 40, Path(d) / "o.json")


if __name__ == "__main__":
    unittest.main()
