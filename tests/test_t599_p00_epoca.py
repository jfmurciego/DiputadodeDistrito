"""T-599 PR 2b: la opción «Distritos de su época (ensayo)» de P00 Campaña, sin cambiar lo que P00 hace con «los de hoy».

Pruebas estáticas del workflow (YAML) y de la herramienta por su interfaz de línea de órdenes.
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github/workflows/p00-campana.yml"
EPOCA = "los de su época (ensayo)"
MATRIZ = ("historico_prueba", "historico", "historico_2")


def _wf():
    return yaml.safe_load(WF.read_text(encoding="utf-8"))


class Formulario(unittest.TestCase):
    def test_el_formulario_aprobado_no_cambia(self):
        ins = _wf()[True]["workflow_dispatch"]["inputs"]
        self.assertEqual(list(ins), ["territorios", "eleccion", "inicio", "alcance", "modo", "publicar"])  # D-235: ni una entrada nueva
        self.assertEqual(ins["eleccion"]["options"], ["legislatura vigente", "generales 2019-11", "generales 2019-04", "generales 2016",
                                                      "generales 2015", "generales 2011"])
        self.assertEqual(ins["publicar"]["default"], "no")


class Equivalencia(unittest.TestCase):
    """Con los códigos de siempre la fila no trae `epoca`, EPOCA queda vacío y el paso A y su guardado en R2 se ejecutan como en 1.4.5."""

    def test_el_paso_a_solo_se_salta_en_el_ensayo(self):
        for job in MATRIZ:
            pasos = {p.get("name"): p for p in _wf()["jobs"][job]["steps"] if p.get("name")}
            a = pasos["Paso A del histórico (reagregación → M07/M08) con puerta"]
            self.assertEqual(a["if"], "${{ env.EPOCA != 'true' }}", job)
            g = pasos["Guardar el producto del histórico en R2 (TB, tema 6)"]
            self.assertEqual(g["if"], "${{ always() && github.event_name != 'pull_request' && env.EPOCA != 'true' }}", job)

    def test_el_paso_a_sigue_siendo_el_penultimo_paso(self):
        for job in MATRIZ:  # test_t591a_paridad_historica lo lee así: los pasos del ensayo van antes
            self.assertIn("historico_campana.py ejecutar", _wf()["jobs"][job]["steps"][-2]["run"], job)

    def test_las_condiciones_de_los_trabajos_no_cambian(self):
        j = _wf()["jobs"]
        self.assertEqual(j["historico_plan"]["if"], "${{ github.event_name == 'workflow_dispatch' && inputs.eleccion != 'legislatura vigente' }}")
        self.assertEqual(j["historico_prueba"]["if"], "${{ needs.historico_plan.outputs.prueba != '' }}")
        self.assertEqual(j["historico"]["if"], "${{ success() && needs.historico_plan.outputs.resto != '' }}")
        self.assertEqual(j["historico_2"]["if"], "${{ success() && needs.historico_plan.outputs.resto2 != '' }}")
        self.assertNotIn("EPOCA", j["cadena"]["if"])  # la cadena de la legislatura vigente no sabe de la época

    def test_epoca_sale_de_la_fila_de_la_matriz(self):
        for job in MATRIZ:
            self.assertEqual(_wf()["jobs"][job]["env"]["EPOCA"], "${{ matrix.epoca }}", job)


class Ensayo(unittest.TestCase):
    def test_los_pasos_del_ensayo_solo_corren_con_epoca_y_el_de_r2_sin_prueba_de_humo(self):
        for job in MATRIZ:
            pasos = {p.get("name"): p for p in _wf()["jobs"][job]["steps"] if p.get("name")}
            cadena = pasos["Distritos de su época (ensayo) - fuentes, cadena y producto"]
            subida = pasos["Distritos de su época (ensayo) - subir el producto a R2"]
            self.assertEqual(cadena["if"], "${{ env.EPOCA == 'true' && github.event_name != 'pull_request' }}")
            # T-552: sin llaves de R2 en la prueba de humo; p00 1.5.3: el ensayo en seco (solo corre `historico_prueba`) no escribe en R2
            esperado = "${{ env.EPOCA == 'true' && github.event_name != 'pull_request' }}"
            if job == "historico_prueba":
                esperado = "${{ env.EPOCA == 'true' && github.event_name != 'pull_request' && inputs.modo != 'Ensayo en seco de la época' }}"
            self.assertEqual(subida["if"], esperado)
            self.assertEqual(set(subida["env"]), {"AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_DEFAULT_REGION", "R2_ACCOUNT_ID", "R2_BUCKET"})
            run = cadena["run"]
            for esperado in ("bajar_fuentes.sh", "contrato_historico_epoca.py cadena", "historico_epoca_r2.py desde-cadena", '--run "$GITHUB_RUN_ID"'):
                self.assertIn(esperado, run, job)
            self.assertIn("historico_epoca_r2.py subir producto_epoca", subida["run"])

    def test_el_ensayo_no_publica_ni_toca_p40_ni_el_visor(self):
        texto = WF.read_text(encoding="utf-8")
        i = texto.index("Distritos de su época (ensayo) - fuentes, cadena y producto")
        self.assertNotIn("p40-publicacion", texto[i:i + 3000])
        self.assertNotIn("publicaciones_visor", texto[i:i + 3000])
        run = next(p["run"] for p in _wf()["jobs"]["historico_plan"]["steps"] if p.get("id") == "plan")
        self.assertIn("Los distritos de su época son un ensayo: no se publican.", run)  # «Publicar = sí» se rechaza

    def test_el_plan_aparta_antes_de_lanzar_y_en_solo_comprobar(self):
        run = next(p["run"] for p in _wf()["jobs"]["historico_plan"]["steps"] if p.get("id") == "plan")
        self.assertLess(run.index("historico_epoca_r2.py filtrar"), run.index("Solo comprobar: plan en seco hecho"))  # también «Solo comprobar» enseña las apartadas
        self.assertIn("cp filas_ok.json filas.json", run)
        self.assertIn('epoca: "true"', run)
        self.assertLess(run.index("historico_epoca_r2.py ids"), run.index("gestor_campanas_2.py plan"))


class Herramienta(unittest.TestCase):
    def _cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "motor/herramientas/historico_epoca_r2.py"), *args], capture_output=True, text=True, cwd=ROOT)

    def test_ids_de_epoca_por_la_linea_de_ordenes(self):
        r = self._cli("ids", "--territorios", "nac22_h2019_11, nac28_h2019_11")
        self.assertEqual((r.returncode, json.loads(r.stdout)), (0, {"epoca": True, "clave": "201911", "territorios": "nac22, nac28"}))
        for vigente in ("nac22, nac28", "congreso", "todos", ""):
            r = self._cli("ids", "--territorios", vigente)
            self.assertEqual((r.returncode, json.loads(r.stdout)), (0, {"epoca": False}), vigente)

    def test_ids_de_epoca_mezclados_o_de_varias_elecciones_fallan_cerrado(self):
        for malo, texto in (("nac22_h2019_11, nac28", "MEZCLA_EPOCA"), ("nac22_h2019_11, nac28_h2019_04", "VARIAS_ELECCIONES_EPOCA"),
                            ("nac22_h2023_07", "CLAVE_SIN_CONTRATO"), ("nac99_h2019_11", "desconocido")):
            r = self._cli("ids", "--territorios", malo)
            with self.subTest(malo=malo):
                self.assertEqual(r.returncode, 1)
                self.assertIn(texto, r.stderr)

    def test_eleccion_de_clave_por_la_linea_de_ordenes(self):
        r = self._cli("eleccion-de-clave", "201911")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "2019-11"))
        r = self._cli("eleccion-de-clave", "202307")
        self.assertEqual(r.returncode, 1)
        self.assertIn("CLAVE_SIN_CONTRATO", r.stderr)

    def test_filtrar_por_la_linea_de_ordenes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            filas = Path(d) / "filas.json"
            filas.write_text(json.dumps([{"territorio": "nac22", "provincia": "22"}]), encoding="utf-8")
            r = self._cli("filtrar", "--clave", "201911", "--filas", str(filas), "--salida", str(Path(d) / "ok.json"), "--apartadas", str(Path(d) / "fuera.json"))
            self.assertEqual(r.returncode, 0, r.stderr)
            resumen = json.loads(r.stdout)
            self.assertEqual(resumen["lanzables"] + len(resumen["apartadas"]), 1)  # cada fila queda lanzable o apartada, nunca perdida


if __name__ == "__main__":
    unittest.main()


class SubcomandosDelWorkflow(unittest.TestCase):
    def test_todo_subcomando_de_historico_epoca_r2_que_usa_el_workflow_existe(self):
        import re
        sys.path.insert(0, str(ROOT / "motor"))
        from herramientas import historico_epoca_r2 as h
        usados = set(re.findall(r"historico_epoca_r2\.py\s+([a-z][a-z-]*)", WF.read_text(encoding="utf-8")))
        self.assertTrue({"desde-cadena", "resumen", "subir", "ids", "filtrar", "eleccion-de-clave"} <= usados)
        for cmd in usados:
            with self.subTest(cmd=cmd):
                with self.assertRaises(SystemExit) as cm:  # sin argumentos: un subcomando válido pide los suyos (rc 2), pero no «invalid choice»
                    import io, contextlib
                    err = io.StringIO()
                    with contextlib.redirect_stderr(err):
                        h.main([cmd])
                self.assertNotIn("invalid choice", err.getvalue())
        import io, contextlib
        err = io.StringIO()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(err):  # control negativo
            h.main(["no-existe"])
        self.assertIn("invalid choice", err.getvalue())
