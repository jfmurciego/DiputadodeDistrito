"""T-599: «Ensayo en seco de la época» (p00-campana.yml 1.5.3). Tres condiciones del Planificador, demostradas sobre el workflow real:
(1) no publica; (2) no escribe en R2 productos de campaña; (3) no cuenta como intento (ni `lanzar`, ni cierre, ni estado de campaña).
Valores esperados literales; lee el yaml y ejecuta con bash las dos líneas del plan que deciden la fila única. Sin red.
"""
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
P00 = ROOT / ".github/workflows/p00-campana.yml"
SECO = "Ensayo en seco de la época"
WF = yaml.safe_load(P00.read_text(encoding="utf-8"))
JOBS = WF["jobs"]


def texto(obj) -> str:
    return yaml.safe_dump(obj)


class Opcion(unittest.TestCase):
    def test_es_la_tercera_opcion_de_que_hacer_y_las_otras_dos_no_cambian(self):
        self.assertEqual(WF[True]["workflow_dispatch"]["inputs"]["modo"]["options"], ["Solo comprobar", "Comprobar y lanzar", SECO])
        self.assertEqual(WF[True]["workflow_dispatch"]["inputs"]["modo"]["default"], "Solo comprobar")

    def test_solo_desde_main_y_solo_con_ids_de_epoca(self):
        plan = next(s for s in JOBS["historico_plan"]["steps"] if s.get("id") == "plan")["run"]
        self.assertIn("""[[ "$MODO" != 'Solo comprobar' && "$GITHUB_REF_NAME" != main ]]""", plan)
        self.assertIn("""[[ "$MODO" != 'Ensayo en seco de la época' || "$EPOCA" == true ]]""", plan)

    def test_la_fila_unica_y_sin_resto(self):
        """Ejecuta con bash las líneas reales que parten `filas.json` en prueba/resto."""
        plan = next(s for s in JOBS["historico_plan"]["steps"] if s.get("id") == "plan")["run"]
        lineas = [l for l in plan.splitlines() if l.strip().startswith(("jq -c '[first", "jq -c '.[1:]'", "[[ \"$MODO\" != 'Ensayo en seco de la época' ]]"))]
        self.assertEqual(len(lineas), 3)
        with tempfile.TemporaryDirectory() as d:
            Path(d, "filas.json").write_text(json.dumps([{"provincia": "22"}, {"provincia": "50"}, {"provincia": "44"}]))
            for modo, resto in ((SECO, []), ("Comprobar y lanzar", [{"provincia": "50"}, {"provincia": "44"}])):
                subprocess.run(["bash", "-c", "set -euo pipefail\n" + "\n".join(lineas)], cwd=d, env={"MODO": modo, "PATH": "/usr/bin:/bin"}, check=True)
                self.assertEqual(json.loads(Path(d, "pruebas.json").read_text()), [{"provincia": "22"}], modo)
                self.assertEqual(json.loads(Path(d, "resto.json").read_text()), resto, modo)


class NoPublica(unittest.TestCase):
    def test_la_opcion_no_activa_lanzar_y_todo_lo_que_publica_depende_de_el(self):
        semaforo = next(s for s in JOBS["comprobar"]["steps"] if s.get("id") == "semaforo")
        self.assertIn("(inputs.modo == 'Comprobar y lanzar' && 'comprobar y lanzar' || 'solo comprobar')", semaforo["env"]["MODO"])
        self.assertIn("""[[ "$rc" == 0 && "$MODO" == 'comprobar y lanzar' &&""", semaforo["run"])
        for j in ("cadena", "recuperacion", "cierre_main", "cierre_rama"):
            self.assertIn("needs.comprobar.outputs.lanzar == 'true'", JOBS[j]["if"], j)
        self.assertIn("needs.cierre_main.result == 'success'", JOBS["publicar"]["if"])  # sin cierre_main (lanzar) no hay publicación
        self.assertEqual(JOBS["recuperar"]["needs"], "recuperacion")

    def test_los_ids_de_epoca_no_se_publican_nunca(self):
        plan = next(s for s in JOBS["historico_plan"]["steps"] if s.get("id") == "plan")["run"]
        self.assertIn("""[[ "$PUBLICAR" != 'sí' ]] || { echo "::error::Los distritos de su época son un ensayo: no se publican."; exit 22; }""", plan)


class NoEscribeEnR2(unittest.TestCase):
    def test_el_paso_de_subir_el_producto_no_corre_en_el_ensayo_en_seco(self):
        subir = [s for s in JOBS["historico_prueba"]["steps"] if "historico_epoca_r2.py subir" in s.get("run", "")]
        self.assertEqual(len(subir), 1)
        self.assertIn("inputs.modo != 'Ensayo en seco de la época'", subir[0]["if"])

    def test_ningun_paso_del_job_con_put_o_subida_corre_sin_esa_condicion(self):
        for s in JOBS["historico_prueba"]["steps"]:
            if re.search(r"\bsubir\b|\bput\b|s3 cp [^\n]*s3://", s.get("run", "")):
                self.assertTrue("inputs.modo != 'Ensayo en seco de la época'" in s.get("if", "") or "env.EPOCA != 'true'" in s.get("if", ""), s.get("name"))

    def test_las_tandas_del_resto_no_corren_y_no_hay_otro_job_que_escriba_en_el_ensayo_en_seco(self):
        # `historico` e `historico_2` solo corren si el plan emite `historico_resto*`, y en el ensayo en seco resto.json = []
        self.assertIn("resto != ''", JOBS["historico"]["if"])
        self.assertIn("resto2 != ''", JOBS["historico_2"]["if"])
        self.assertNotIn("subir", " ".join(s.get("run", "") for s in JOBS["historico_plan"]["steps"]))
        self.assertNotIn("subir", " ".join(s.get("run", "") for s in JOBS["comprobar"]["steps"]))

    def test_la_comprobacion_solo_lee_r2(self):
        hechos = next(s for s in JOBS["comprobar"]["steps"] if s.get("name", "").startswith("Hechos de campaña"))["run"]
        self.assertIn("s3api list-objects-v2", hechos)
        self.assertNotRegex(hechos, r"s3api put|s3 cp|s3 sync|\bput-object\b")


class NoCuentaComoIntento(unittest.TestCase):
    def test_sin_estado_de_campana_ni_issue(self):
        issue = next(s for s in JOBS["comprobar"]["steps"] if s.get("id") == "issue")
        self.assertIn("inputs.modo != 'Ensayo en seco de la época'", issue["if"])
        # `campana_estado.py` con efectos (resultado/cerrar/registrar) solo en jobs que exigen `lanzar`, o en `resultado` DESPUÉS de la salida del histórico
        for nombre, job in JOBS.items():
            for s in job.get("steps", []):
                for orden in re.findall(r"campana_estado\.py (resultado|cerrar|registrar)", s.get("run", "")):
                    if nombre == "resultado":
                        run = s["run"]
                        self.assertLess(run.index('if [[ "$HISTORICO" == true ]]'), run.index("campana_estado.py " + orden))
                        self.assertIn('Ensayo en seco de la época terminado: pasó entero', run)
                        self.assertLess(run.index("Ensayo en seco de la época terminado"), run.index("campana_estado.py " + orden))
                    else:
                        self.assertIn("lanzar", job.get("if", ""), f"{nombre}: {orden} sin depender de `lanzar`")

    def test_resultado_exige_la_prueba_en_verde_tambien_en_el_ensayo_en_seco(self):
        run = next(s for s in JOBS["resultado"]["steps"] if s.get("name") == "Resultado de la campaña")["run"]
        self.assertIn("""if [[ "$MODO_BOTON" == 'Solo comprobar' ]]; then echo "Histórico, solo comprobar: plan en seco hecho."; exit 0; fi""", run)
        self.assertLess(run.index('[[ "$H_PRUEBA" == success ]]'), run.index("Ensayo en seco de la época terminado"))


class Evidencia(unittest.TestCase):
    def test_el_resumen_trae_versiones_y_sha256_de_las_fuentes(self):
        pasos = JOBS["historico_prueba"]["steps"]
        runs = "\n".join(s.get("run", "") for s in pasos)
        self.assertIn("shapely,geopandas,pyproj,pyogrio,pandas,numpy,yaml", runs)
        self.assertIn("sha256sum", runs)
        huellas = next(s for s in pasos if "huellas de las fuentes" in s.get("name", ""))
        self.assertTrue(huellas["if"].startswith("${{ always()"))  # también si la cadena falla

    def test_cabecera_con_copia_anterior(self):
        t = P00.read_text(encoding="utf-8")
        self.assertIn("# VERSIÓN: 1.5.3", t)
        self.assertIn("# ANTERIOR: legacy/workflows/p00-campana_v1.5.2_20261207.yml", t)
        copia = ROOT / "legacy/workflows/p00-campana_v1.5.2_20261207.yml"
        if copia.exists():
            self.assertIn("# VERSIÓN: 1.5.2", copia.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
