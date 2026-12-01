# PROYECTO: Diputado de Distrito
# CLASE: test (T-613b / T-591a-3c: cobertura en P00 Campaña de lo que la 00 antigua comprobaba por su cuenta)
# VERSIÓN: 1.0.0 · FECHA: 2026-12-01 · ESTADO: candidato
# ANTERIOR: ninguna (fichero nuevo)
# MOTIVO: D-251 (Planificador). Al borrar la 00 (`ejecucion-completa-proyecto.yml`) se quedan sin llamador
#   `herramientas.consumir_par_fuentes_legislatura` («Verificar bytes de la fuente territorial acreditada») y
#   `herramientas.comprobar_paquete_electoral_remoto` (paso temprano del paquete electoral). Las dos cubrían un riesgo de la
#   00 que la P00 evita por construcción: aquí se fija esa construcción, para que no se pierda sin aviso.
#   (1) Bytes de la fuente: la 00 podía consumir el paquete territorial de un run ANTERIOR y por eso lo verificaba contra
#   el recibo del commit. La cadena consume siempre el paquete de P11 de ESTE run, acreditado por la puerta 01 con su
#   digest; P20 lo descarga por nombre, lo valida con `seleccionar_paquete_fuentes` y, si no vale, sale 46 sin sustituirlo
#   por otro; y el job `par` compara el digest remoto con el del recibo (sale 65 si no coincide).
#   (2) Paquete electoral: la 00 con «Reutilizar» no ejecutaba la 03 y podía llegar con un paquete caducado a la puerta 03
#   tras gastar M04-M06. En la cadena P12 corre siempre antes de P20 (cerrar_p10 espera a P12 y al par) y P10 vuelve a
#   preparar el paquete registrado si caducó o se borró.
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows"


def cargar(nombre):
    return yaml.safe_load((WF / nombre).read_text(encoding="utf-8"))


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.j = cargar("p00-cadena.yml")["jobs"]


class BytesDeLaFuenteTerritorial(Base):
    def test_p20_consume_el_paquete_de_p11_de_este_run_con_el_digest_de_la_puerta_01(self):
        w = self.j["p20"]["with"]
        self.assertEqual(self.j["p20"]["uses"], "./.github/workflows/p20-distritos.yml")
        self.assertEqual(w["source_package_run_id"], "${{ github.run_id }}")
        self.assertEqual(w["source_package_artifact_name"], "${{ needs.puerta_01.outputs.artifact_name }}")
        self.assertEqual(w["source_package_artifact_sha256"], "${{ needs.puerta_01.outputs.artifact_digest }}")
        self.assertIn("puerta_01", self.j["p20"]["needs"])
        self.assertEqual(self.j["acreditar"]["with"]["source_package_run_id"], "${{ github.run_id }}")

    def test_p20_valida_los_bytes_y_no_sustituye_un_paquete_explicito(self):
        pasos = cargar("p20-distritos.yml")["jobs"]["resolver_interfaz"]["steps"]
        run = next(p["run"] for p in pasos if p.get("name") == "Resolver paquete territorial preparado")
        self.assertIn('gh run download "$run_id" --repo "$GITHUB_REPOSITORY" --name "$artifact_name"', run)
        self.assertIn("python -m herramientas.seleccionar_paquete_fuentes", run)
        explicito = run.split('if [[ -n "$OVERRIDE_SOURCE_RUN_ID"', 1)[1].split('if validate_candidate "$PREPARED_SOURCE_RUN_ID"', 1)[0]
        self.assertIn("se prohíbe sustituirlo por el catálogo", explicito)
        self.assertIn("exit 46", explicito)

    def test_el_par_compara_el_digest_remoto_con_el_del_recibo(self):
        run = next(p["run"] for p in self.j["par"]["steps"] if p.get("name") == "Verificar artefactos efectivos completos")
        for frase in ("gh api --paginate --slurp", '[[ "$digest" == "$expected" ]]', "exit 65", "verify_kind territorial"):
            self.assertIn(frase, run)


class PaqueteElectoralAntesDeP20(Base):
    def test_p12_corre_antes_de_p20(self):
        self.assertIn("puerta_01", self.j["p12"]["needs"])
        self.assertEqual(self.j["p12"]["uses"], "./.github/workflows/p10-fuentes.yml")
        self.assertEqual(self.j["p12"]["with"]["tipo"], "electorales")
        self.assertIn("p12", self.j["cerrar_p10"]["needs"])
        self.assertIn("par", self.j["cerrar_p10"]["needs"])
        self.assertIn("cerrar_p10", self.j["p20"]["needs"])

    def test_p10_vuelve_a_preparar_un_paquete_electoral_caducado(self):
        texto = (WF / "p10-fuentes.yml").read_text(encoding="utf-8")
        self.assertIn("Artefacto electoral registrado no disponible (caducado o eliminado)", texto)
        self.assertIn("caducado o eliminado no contradice la identidad registrada: se prepara de nuevo", texto)


class EntradasDeLaCadena(Base):
    def test_p20_con_deslinde_y_el_canonico(self):  # gemelo de «la 00 pasa motor2 a la 02» (T-234, D-82)
        self.assertEqual(self.j["p20"]["with"]["motor"], "motor2")
        self.assertEqual(self.j["p20"]["with"]["optimization_algorithm"], "Canónico")

    def test_p12_recibe_la_misma_edicion_que_p11(self):  # gemelo de «la 00 pasa la misma edición a la 03»
        edicion = "${{ needs.plan.outputs.edition }}"
        self.assertEqual(self.j["p11"]["with"]["data_edition"], edicion)
        self.assertEqual(self.j["p12"]["with"]["data_edition"], edicion)

    def test_p11_recibe_los_anos_del_plan(self):  # gemelo de los años de la Legislatura (prepare_one)
        w = self.j["p11"]["with"]
        self.assertEqual(w["population_year"], "${{ needs.plan.outputs.population_year }}")
        self.assertEqual(w["section_year"], "${{ needs.plan.outputs.section_year }}")


class ControlesNegativos(Base):
    """Los tests de arriba fallan si la cadena vuelve a consumir un paquete de otro run o deja de esperar a P12."""

    def _falla(self, clase, metodo, jobs):
        t = clase(metodo)
        t.j = jobs
        with self.assertRaises(AssertionError):
            getattr(t, metodo)()

    def test_un_paquete_de_otro_run_se_detecta(self):
        import copy
        j = copy.deepcopy(self.j)
        j["p20"]["with"]["source_package_run_id"] = "${{ inputs.run_previo }}"
        self._falla(BytesDeLaFuenteTerritorial, "test_p20_consume_el_paquete_de_p11_de_este_run_con_el_digest_de_la_puerta_01", j)

    def test_p20_sin_esperar_a_p12_se_detecta(self):
        import copy
        j = copy.deepcopy(self.j)
        j["cerrar_p10"]["needs"] = [n for n in j["cerrar_p10"]["needs"] if n != "p12"]
        self._falla(PaqueteElectoralAntesDeP20, "test_p12_corre_antes_de_p20", j)


if __name__ == "__main__":
    unittest.main()
