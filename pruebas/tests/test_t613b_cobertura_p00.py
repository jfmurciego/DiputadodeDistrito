# PROYECTO: Diputado de Distrito
# CLASE: test (T-613b / T-591a-3c: lo que la cadena de P00 Campaña hace donde la 00 antigua tenía pasos propios)
# VERSIÓN: 1.0.3 · FECHA: 2026-12-02 · ESTADO: candidato
# CAMBIOS 1.0.3: T-598b: el paso de P10 baja el paquete registrado con producto_r2.py (sin R2, de Actions); la guarda del
#   caducado es `[[ "$bajada" == 0 ]] ||`.
# ANTERIOR (1.0.2): archivo/legacy/tests/test_t613b_cobertura_p00_v1.0.2_20261202.py
# CAMBIOS 1.0.2: T-591a-3c PR 2 (D-245 4, decisión 1 del Planificador): `SinPaqueteElectoral` demuestra que sin paquete
#   electoral el territorio se aparta en el cierre de P10 y P20 no corre (gemelo de `WorkflowPlanificar`); el paquete
#   caducado se prueba ejecutando el paso real de P10 con `gh` simulado (revisión de #1168: la frase estaba en un comentario).
# ANTERIOR: archivo/legacy/tests/test_t613b_cobertura_p00_v1.0.1_20261201.py
# CAMBIO 1.0.1 (T-625): el bloque explícito se busca al nivel superior del script («\nif»), no en el `if` anidado
#   de la rama de checkpoint (con su propio exit 46), y acaba en `validate_candidate "$PREPARED…` (ya sin `if`): si no,
#   el trozo llegaba al exit 46 final y ocultaba la mutación del control negativo.
# MOTIVO: D-251 (Planificador). Al borrar la 00 (`ejecucion-completa-proyecto.yml`) se quedan sin llamador
#   `herramientas.consumir_par_fuentes_legislatura` («Verificar bytes de la fuente territorial acreditada») y
#   la puerta temprana del paquete electoral (retirada en T-633, copia en archivo/legacy/herramientas).
#   - Bytes de la fuente territorial: HUECO ABIERTO (revisión de #1168). Nada en la cadena compara el sha256 de los
#     bytes que P20 descarga con el digest acreditado: P20 solo valida el paquete con `seleccionar_paquete_fuentes` y el
#     job `par` compara el digest de la API con el del recibo. Aquí no se da por cubierto; lo decide el Planificador.
#   - Paquete electoral: la cadena corre P12 antes de P20 y lo exige en el cierre de P10 (con alcance completo).
#   Además, las entradas de la cadena que hacen de gemelo de aserciones de la 00 (motor, edición y años). Cada test
#   lleva su control negativo sobre el YAML real mutado en memoria.
import copy
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows"


def cargar(nombre):
    return yaml.safe_load((WF / nombre).read_text(encoding="utf-8"))


def paso(job, nombre):
    return next(p for p in job["steps"] if p.get("name") == nombre)


# --- comprobaciones (cada una recibe el YAML para poder mutarlo en los controles negativos)

def p12_antes_de_p20(j):
    assert "puerta_01" in j["p12"]["needs"]
    assert j["p12"]["uses"] == "./.github/workflows/p10-fuentes.yml" and j["p12"]["with"]["tipo"] == "electorales"
    assert "p12" in j["cerrar_p10"]["needs"] and "cerrar_p10" in j["p20"]["needs"]


def p12_obligatorio_con_alcance_completo(j):
    obligatorios = paso(j["cerrar_p10"], "Cerrar P10 en R2")["env"]["OBLIGATORIOS"]
    assert obligatorios == "${{ needs.plan.outputs.electoral == 'false' && 'plan p11 puerta_01' || 'plan p11 puerta_01 p12' }}", obligatorios


def p12_saltado_con_alcance_territorial(j):
    assert "needs.plan.outputs.electoral == 'true'" in j["p12"]["if"], j["p12"]["if"]


def par_sale_65_si_el_digest_no_coincide(j):
    run = paso(j["par"], "Verificar artefactos efectivos completos")["run"]
    assert '[[ "$digest" == "$expected" ]] || { echo "::error::Digest remoto contradictorio para $kind"; exit 65; }' in run


def p20_sale_46_sin_sustituir_un_paquete_explicito(p20):
    run = paso(p20["jobs"]["resolver_interfaz"], "Resolver paquete territorial preparado")["run"]
    explicito = run.split('\nif [[ -n "$OVERRIDE_SOURCE_RUN_ID"', 1)[1].split('validate_candidate "$PREPARED_SOURCE_RUN_ID"', 1)[0]
    assert "se prohíbe sustituirlo por el catálogo" in explicito and "exit 46" in explicito, explicito


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.j = cargar("p00-cadena.yml")["jobs"]
        cls.p20 = cargar("p20-distritos.yml")

    def falla(self, comprobacion, dato):
        with self.assertRaises(AssertionError):
            comprobacion(dato)


class PaqueteElectoral(Base):
    def test_p12_corre_antes_de_p20(self):
        p12_antes_de_p20(self.j)

    def test_p12_es_obligatorio_en_el_cierre_de_p10_con_alcance_completo(self):
        p12_obligatorio_con_alcance_completo(self.j)

    def test_p12_se_salta_con_alcance_territorial(self):
        p12_saltado_con_alcance_territorial(self.j)

    def test_control_negativo_sin_p12_en_obligatorios(self):
        j = copy.deepcopy(self.j)
        env = paso(j["cerrar_p10"], "Cerrar P10 en R2")["env"]
        env["OBLIGATORIOS"] = env["OBLIGATORIOS"].replace(" p12", "")
        self.falla(p12_obligatorio_con_alcance_completo, j)

    def test_control_negativo_p20_sin_esperar_a_p12(self):
        j = copy.deepcopy(self.j)
        j["cerrar_p10"]["needs"] = [n for n in j["cerrar_p10"]["needs"] if n != "p12"]
        self.falla(p12_antes_de_p20, j)

    def test_control_negativo_p12_sin_condicion_de_alcance(self):
        j = copy.deepcopy(self.j)
        j["p12"]["if"] = "${{ !cancelled() && needs.puerta_01.result == 'success' }}"
        self.falla(p12_saltado_con_alcance_territorial, j)


def paso_previo_p10():
    jobs = cargar("p10-fuentes.yml")["jobs"]
    return next(p for j in jobs.values() for p in j.get("steps", []) if p.get("name") == "Recuperar paquete electoral registrado")


def ejecutar_previo(run, artefactos):
    """Ejecuta el paso real de P10 con un `gh` simulado que devuelve `artefactos` como inventario del run registrado."""
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "bin").mkdir()
        gh = d / "bin" / "gh"
        gh.write_text("#!/bin/sh\ncat \"$INVENTARIO\"\n", encoding="utf-8")
        gh.chmod(0o755)
        (d / "inventario.json").write_text(__import__("json").dumps({"artifacts": artefactos}), encoding="utf-8")
        env = {**os.environ, "PATH": f"{d / 'bin'}:{os.environ['PATH']}", "INVENTARIO": str(d / "inventario.json"),
               "REGISTERED_RUN_ID": "7", "REGISTERED_ARTIFACT_NAME": "ddd-electoral-package-aut11-2025-7",
               "REGISTERED_ARTIFACT_SHA256": "a" * 64, "TERRITORY_ID": "aut11", "EDITION": "2025",
               "GITHUB_REPOSITORY": "x/y", "GITHUB_STEP_SUMMARY": str(d / "resumen"), "GITHUB_OUTPUT": str(d / "salida")}
        run = run.replace("motor/herramientas/producto_r2.py", str(ROOT / "motor/herramientas" / "producto_r2.py"))  # T-598b: sin R2, Actions
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", run], cwd=d, env=env, capture_output=True, text=True)
        salida = (d / "salida").read_text(encoding="utf-8") if (d / "salida").exists() else ""
        return r.returncode, r.stdout + r.stderr, salida


class PaqueteElectoralCaducado(unittest.TestCase):
    """P10 vuelve a preparar un paquete electoral registrado que caducó: el paso «previo» sale 0 sin reutilizarlo."""

    def test_caducado_no_se_reutiliza_y_se_prepara_de_nuevo(self):
        rc, log, salida = ejecutar_previo(paso_previo_p10()["run"], [{"name": "ddd-electoral-package-aut11-2025-7", "expired": True}])
        self.assertEqual(rc, 0, log)
        self.assertIn("se prepara de nuevo", log)
        self.assertNotIn("run_id=", salida)  # al reutilizar, el paso escribe run_id= y artifact_name= (revisión de #1178)
        self.assertNotIn("artifact_name=", salida)

    def test_control_negativo_sin_la_guarda_del_caducado_falla(self):
        run = paso_previo_p10()["run"]
        guarda = next(l for l in run.splitlines() if l.lstrip().startswith('[[ "$bajada" == 0 ]] ||'))  # T-598b
        rc, log, _ = ejecutar_previo(run.replace(guarda, ""), [{"name": "ddd-electoral-package-aut11-2025-7", "expired": True}])
        self.assertNotEqual(rc, 0, log)


class SinPaqueteElectoral(Base):
    """Gemelo de `WorkflowPlanificar` (D-245 4, decisión 1): si falta el paquete electoral y P12 no lo prepara, el
    territorio se aparta al cerrar P10 y P20 no corre (con alcance completo)."""

    def _cerrar_p10(self, resultados, obligatorios):
        from herramientas import campana_estado as ce
        with tempfile.TemporaryDirectory() as td:
            alm = ce.AlmacenLocal(Path(td))
            ce.guardar_semaforo(alm, "900", ce.comprobar("aut11", "vigente"))
            ce.empezar(alm, "900", "aut11", "P10", 1)
            return ce.cerrar_paso(alm, "900", "aut11", "P10", 1, resultados, obligatorios)

    def _obligatorios(self, electoral):
        expr = paso(self.j["cerrar_p10"], "Cerrar P10 en R2")["env"]["OBLIGATORIOS"]
        cuerpo = expr.strip("${} ")
        si, no = cuerpo.split("&&", 1)[1].split("||")
        return (no if electoral == "true" else si).strip().strip("'").split()

    def test_p12_fallido_aparta_el_territorio_y_p20_no_corre(self):
        from tests.test_t591b_cadena_huecos import condicion
        obligatorios = self._obligatorios("true")
        self.assertIn("p12", obligatorios)
        r = self._cerrar_p10({"plan": "success", "p11": "success", "puerta_01": "success", "p12": "failure", "par": "skipped"},
                             obligatorios)
        self.assertFalse(r["sano"], r)
        v = {"needs.cerrar_p10.result": "success", "needs.cerrar_p10.outputs.sano": str(r["sano"]).lower(),
             "needs.acreditar.result": "skipped", "needs.plan.outputs.acreditar": "false"}
        self.assertFalse(condicion(self.j["p20"]["if"], v))
        v["needs.cerrar_p10.outputs.sano"] = "true"
        self.assertTrue(condicion(self.j["p20"]["if"], v))  # control: con el cierre sano, P20 sí corre

    def test_control_negativo_sin_p12_obligatorio_el_territorio_seguiria(self):
        r = self._cerrar_p10({"plan": "success", "p11": "success", "puerta_01": "success", "p12": "skipped", "par": "skipped"},
                             self._obligatorios("false"))
        self.assertTrue(r["sano"], r)


class SalidasDeBloqueo(Base):
    """Hechos de la cadena y de P20 (no prueban que los bytes consumidos sean los acreditados: hueco abierto, arriba)."""

    def test_el_par_sale_65_si_el_digest_remoto_no_coincide_con_el_recibo(self):
        par_sale_65_si_el_digest_no_coincide(self.j)

    def test_p20_sale_46_sin_sustituir_un_paquete_explicito(self):
        p20_sale_46_sin_sustituir_un_paquete_explicito(self.p20)

    def test_control_negativo_par_sin_exit_65(self):
        j = copy.deepcopy(self.j)
        p = paso(j["par"], "Verificar artefactos efectivos completos")
        p["run"] = p["run"].replace("exit 65", "exit 0")
        self.falla(par_sale_65_si_el_digest_no_coincide, j)

    def test_control_negativo_p20_sin_exit_46(self):
        p20 = copy.deepcopy(self.p20)
        p = paso(p20["jobs"]["resolver_interfaz"], "Resolver paquete territorial preparado")
        p["run"] = p["run"].replace("se prohíbe sustituirlo por el catálogo.\"\n  exit 46", "se prohíbe sustituirlo por el catálogo.\"\n  exit 0")
        self.assertNotEqual(p["run"], paso(self.p20["jobs"]["resolver_interfaz"], "Resolver paquete territorial preparado")["run"])
        self.falla(p20_sale_46_sin_sustituir_un_paquete_explicito, p20)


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

    def test_control_negativo_motor_m05(self):
        j = copy.deepcopy(self.j)
        j["p20"]["with"]["motor"] = "m05"
        t = EntradasDeLaCadena("test_p20_con_deslinde_y_el_canonico")
        t.j = j
        with self.assertRaises(AssertionError):
            t.test_p20_con_deslinde_y_el_canonico()


if __name__ == "__main__":
    unittest.main()
