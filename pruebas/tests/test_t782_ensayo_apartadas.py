"""PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.2 · FECHA: 2026-12-14 · ESTADO: candidato
CAMBIOS: 1.0.2: P00 1.5.8 (ensayo autonómico); la prueba espera la 1.5.8.
CAMBIOS: 1.0.1 (T-783, D-298): 24, 27, 32 y 33 pasan a LISTA; solo la 03 sigue APARTADA_VOTOS y la huella del contrato es la nueva.
ANTERIOR: archivo/legacy/tests/test_t782_ensayo_apartadas_v1.0.1_20261214.py
T-782 (D-158 con datos): el «Ensayo en seco de la época» acepta las provincias APARTADA_VOTOS SOLO en seco y deja la tabla de pérdidas
antes/después del reparto de votos a la sucesora. Sin red; valores esperados literales."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor"))
sys.path.insert(0, str(ROOT / "motor/herramientas"))

import contrato_historico_epoca as ch  # noqa: E402
import historico_epoca_r2 as h  # noqa: E402

CONTRATO = ROOT / "motor/configuracion/historico_epoca/contrato_2011_11.json"
APARTADAS = ["03"]  # foto: 2026-12-09 D-298: de las cinco de D-158 solo queda la 03 (24, 27, 32 y 33 pasan a LISTA)

LATERAL = """territories:
- territory_id: nac03_h2011_11
  editions:
    2011-11:
      territory_declared: false
      historico_epoca: {estado: APARTADA_VOTOS}
- territory_id: nac04_h2011_11
  editions:
    2011-11:
      territory_declared: true
      historico_epoca: {estado: LISTA}
- territory_id: nac28_h2011_11
  editions:
    2011-11:
      territory_declared: false
      historico_epoca: {estado: BLOQUEADA_RELLENO}
- territory_id: nac08_h2011_11
  editions:
    2011-11:
      territory_declared: false
      historico_epoca: {estado: APARTADA}
"""
FILAS = [{"territorio": t, "provincia": t[3:]} for t in ("nac03", "nac04", "nac28", "nac08", "nac99")]


class FiltrarEnSeco(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "motor/configuracion").mkdir(parents=True)
        (self.root / "motor/configuracion/catalogo_preparacion_historico.yaml").write_text(LATERAL, encoding="utf-8")

    def test_modo_real_apartada_votos_sigue_apartada(self):
        ok, fuera = h.filtrar("201111", FILAS, root=self.root)
        self.assertEqual([f["territorio"] for f in ok], ["nac04"])
        self.assertIn(("nac03", "APARTADA_VOTOS"), [(f["territorio"], f["causa"]) for f in fuera])

    def test_en_seco_se_acepta_apartada_votos(self):
        ok, fuera = h.filtrar("201111", FILAS, root=self.root, en_seco=True)
        self.assertEqual([f["territorio"] for f in ok], ["nac03", "nac04"])
        self.assertEqual([(f["territorio"], f["causa"]) for f in fuera],
                         [("nac28", "BLOQUEADA_RELLENO"), ("nac08", "APARTADA"), ("nac99", "SIN_FILA_EN_EL_CATALOGO_HISTORICO")])  # control negativo

    def test_la_fila_aceptada_en_seco_no_cambia_el_catalogo(self):
        antes = (self.root / "motor/configuracion/catalogo_preparacion_historico.yaml").read_bytes()
        h.filtrar("201111", FILAS, root=self.root, en_seco=True)
        self.assertEqual((self.root / "motor/configuracion/catalogo_preparacion_historico.yaml").read_bytes(), antes)


def _contrato() -> dict:
    return json.loads(CONTRATO.read_text(encoding="utf-8"))


def bloqueadas_en_modo_real() -> list[str]:
    """Provincias del contrato 2011-11 que `_exigir_lista` rechaza sin `en_seco` (lo que hace el modo real)."""
    out = []
    for cpro, p in sorted(_contrato()["provincias"].items()):
        try:
            ch._exigir_lista(p, p["territorio"], "2011-11")
        except ch.ErrorContrato:
            out.append(cpro)
    return out


class ModoRealYSeco(unittest.TestCase):
    def test_modo_real_las_cinco_siguen_bloqueadas_y_no_lanzables(self):
        c = _contrato()
        self.assertEqual([k for k, p in c["provincias"].items() if p["estado"] == "APARTADA_VOTOS"], APARTADAS)  # foto: 2026-12-09 estado del contrato 2011-11
        self.assertEqual(bloqueadas_en_modo_real(), APARTADAS)
        with self.assertRaisesRegex(ch.ErrorContrato, "PROVINCIA_NO_LISTA nac03 2011-11: APARTADA_VOTOS"):
            ch.materializar("2011-11", "nac03", ROOT / "no_existe")

    def test_en_seco_pasan_las_cinco(self):
        for cpro in APARTADAS:
            p = _contrato()["provincias"][cpro]
            ch._exigir_lista(p, p["territorio"], "2011-11", en_seco=True)  # no lanza

    def test_en_seco_materializar_pasa_la_puerta_de_estado(self):
        # sin fuentes falla DESPUÉS de la comprobación de estado: el motivo ya no es PROVINCIA_NO_LISTA
        with self.assertRaises(SystemExit) as cm:
            ch.materializar("2011-11", "nac03", ROOT / "no_existe", en_seco=True)
        self.assertNotIn("PROVINCIA_NO_LISTA", str(cm.exception))

    def test_control_negativo_en_seco_solo_se_admite_apartada_votos(self):
        for estado in ("BLOQUEADA_RELLENO", "BLOQUEADA_SIN_DATO", "APARTADA", "OTRO"):
            with self.subTest(estado=estado), self.assertRaises(ch.ErrorContrato):
                ch._exigir_lista({"estado": estado}, "nac03", "2011-11", en_seco=True)
        ch._exigir_lista({"estado": "LISTA"}, "nac04", "2011-11")

    def test_mutacion_un_permiso_siempre_se_detecta(self):
        original = ch._exigir_lista
        mutaciones = {"sin comprobar": lambda p, t, e, en_seco=False: None,
                      "siempre en seco": lambda p, t, e, en_seco=False: original(p, t, e, True)}
        for nombre, mutante in mutaciones.items():
            with self.subTest(mutacion=nombre), mock.patch.object(ch, "_exigir_lista", mutante):
                self.assertNotEqual(bloqueadas_en_modo_real(), APARTADAS)  # el test del modo real fallaría con esta mutación

    def test_el_contrato_y_el_catalogo_no_cambian_de_estado(self):
        # foto: 2026-12-09 huella del contrato 2011-11 declarada en el catálogo lateral: esta tarea no la mueve
        self.assertEqual(hashlib.sha256(CONTRATO.read_bytes()).hexdigest(), "fad991968ec21b681303b65183f5f1cdb13f3b8f0d519d2bdad9f724108a3222")
        self.assertEqual(ch.APARTADAS_POR_VOTOS, ("2011-11",))


def _sec(votos: dict[str, int]) -> dict:
    return {s: {"votos": {"A": v}, "censo": 0, "votantes": 0, "votos_candidaturas": v} for s, v in votos.items()}


class Tabla(unittest.TestCase):
    VOTOS = {"0300100001": 600, "0300100002": 300, "0300199901": 70, "0300199902": 30}  # 1000 en total; las dos últimas no están en el M06
    VALIDAS = {"0300100001", "0300100002"}
    INFORME = {"reasignados": [{"seccion": "0300199901", "votos": 70, "sucesora": "0300100001", "donante_anio": 2012}],
               "no_resueltos": [{"seccion": "0300199902", "votos": 30, "motivo": "sin donante con su geometría"}]}

    def tabla(self, **kw):
        return ch.tabla_perdidas_antes_despues("2011-11", "nac03", "03", _sec(self.VOTOS), self.VALIDAS, self.INFORME, kw.get("rec"), 0.001, kw.get("pu"))

    def test_antes_y_despues_con_votos_porcentaje_tope_y_secciones(self):
        t = self.tabla()
        self.assertEqual(t["votos_provincia"], 1000)
        self.assertEqual(t["tope_general_pct"], "0.1")
        self.assertEqual(t["antes"], {"votos_sin_asignar": 100, "pct": "10.0000", "secciones": 2, "supera_tope": True})
        self.assertEqual(t["despues"], {"votos_sin_asignar": 30, "pct": "3.0000", "secciones": 1, "supera_tope": True})
        self.assertEqual((t["reparto"]["secciones_repartidas"], t["reparto"]["votos_repartidos"], t["reparto"]["secciones_no_resueltas"]), (1, 70, 1))
        self.assertEqual(t["reparto"]["no_resueltas"], [{"seccion": "0300199902", "votos": 30, "motivo": "sin donante con su geometría"}])

    def test_sin_reparto_antes_es_igual_a_despues_y_por_debajo_del_tope_no_supera(self):
        t = ch.tabla_perdidas_antes_despues("2011-11", "nac03", "03", _sec({"0300100001": 100000, "0300199901": 50}), {"0300100001"}, None, None, 0.001)
        self.assertEqual((t["antes"]["votos_sin_asignar"], t["despues"]["votos_sin_asignar"], t["antes"]["supera_tope"]), (50, 50, False))
        self.assertEqual(t["reparto"]["secciones_repartidas"], 0)

    def test_con_m07_y_puerta_trae_lo_que_mide_el_motor(self):
        t = self.tabla(rec={"status": "PASS_WITH_DECLARED_EXCEPTIONS", "ddd_unassigned_votes": 30, "source_votes": 1000},
                       pu={"estado": "PASS", "tope_perdidos": 1877, "excepcion_d70": True})
        self.assertEqual(t["m07"], {"estado": "PASS_WITH_DECLARED_EXCEPTIONS", "votos_sin_asignar": 30, "votos_fuente": 1000, "pct": "3.0000"})
        self.assertEqual(t["puerta"], {"estado": "PASS", "tope_perdidos": 1877, "excepcion_d70": True})
        md = ch.tabla_md(t)
        for esperado in ("| ANTES | 100 | 10.0000 | 0.1 % | 2 | sí |", "| DESPUÉS | 30 | 3.0000 | 0.1 % | 1 | sí |", "0300199902 · 30 votos · sin donante con su geometría",
                         "Repartidas a la sucesora: 1 secciones, 70 votos", "excepción D-70"):
            self.assertIn(esperado, md)

    def test_escribe_json_md_y_resumen_del_job(self):
        with tempfile.TemporaryDirectory() as d:
            resumen = Path(d) / "resumen.md"
            with mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(resumen)}):
                ch.escribir_tabla_seco(Path(d) / "2011-11/nac03", self.tabla())
            self.assertEqual(json.loads((Path(d) / "2011-11/nac03/perdidas_antes_despues.json").read_text(encoding="utf-8"))["antes"]["votos_sin_asignar"], 100)
            self.assertIn("| ANTES | 100 |", (Path(d) / "2011-11/nac03/perdidas_antes_despues.md").read_text(encoding="utf-8"))
            md = resumen.read_text(encoding="utf-8")
            self.assertIn("| DESPUÉS | 30 |", md)
            self.assertIn('"schema": "ddd.perdidas-antes-despues/1.0"', md)  # el JSON entero queda en el resumen del job

    def test_las_tres_acciones_de_la_cadena_reciben_en_seco_y_por_defecto_es_falso(self):
        for accion in ("cadena", "materializar", "electoral"):
            for flag, esperado in ((["--en-seco"], True), ([], False)):
                with self.subTest(accion=accion, flag=flag), mock.patch.object(ch, accion, return_value=0) as m, \
                        mock.patch("builtins.print"):
                    ch.main([accion, "--eleccion", "2011-11", "--territorio", "nac03", "--fuentes", "f"] + flag)
                    self.assertIs(m.call_args.kwargs["en_seco"], esperado)

    def test_reutiliza_el_reparto_de_t780_sin_duplicar_su_logica(self):
        import inspect
        fuente = inspect.getsource(ch.tabla_perdidas_antes_despues)
        self.assertNotIn("asignar_sin_seccionado", fuente)  # la tabla solo lee el informe de `repartir_votos_sin_geometria`
        self.assertIn("repartir_votos_sin_geometria(sec, candidatas", inspect.getsource(ch.electoral))


P00 = yaml.safe_load((ROOT / ".github/workflows/p00-campana.yml").read_text(encoding="utf-8"))
SECO = "Ensayo en seco de la época"


def _paso(job: str, nombre: str) -> dict:
    return next(s for s in P00["jobs"][job]["steps"] if nombre in s.get("name", ""))


class Workflow(unittest.TestCase):
    def _flag(self, trozo: str, variable: str, valor: str) -> str:
        """Ejecuta con bash la línea `FLAG_SECO=…` del yaml con el valor del botón y devuelve el flag."""
        linea = next(x for x in trozo.splitlines() if x.lstrip().startswith("FLAG_SECO=\"\";"))
        r = subprocess.run(["bash", "-c", linea.split("  #")[0] + '\nprintf %s "$FLAG_SECO"'], env={variable: valor, "PATH": os.environ["PATH"]},
                           capture_output=True, text=True, check=True)
        return r.stdout

    def test_el_plan_pasa_en_seco_a_filtrar_solo_en_el_ensayo_en_seco(self):
        plan = next(s for s in P00["jobs"]["historico_plan"]["steps"] if s.get("id") == "plan")["run"]
        self.assertIn("--salida filas_ok.json --apartadas apartadas.json $FLAG_SECO;", plan)
        self.assertEqual(plan.count("--en-seco"), 1)
        self.assertEqual(self._flag(plan, "MODO", SECO), "--en-seco")
        for otro in ("Solo comprobar", "Comprobar y lanzar"):
            self.assertEqual(self._flag(plan, "MODO", otro), "")

    def test_la_cadena_de_historico_prueba_pasa_en_seco_solo_en_el_ensayo_en_seco(self):
        paso = _paso("historico_prueba", "fuentes, cadena y producto")
        self.assertEqual(paso["env"]["MODO_BOTON"], "${{ inputs.modo }}")
        self.assertIn("--fuentes fuentes_epoca --salida salida_epoca $FLAG_SECO || rc=$?", paso["run"])
        self.assertEqual(self._flag(paso["run"], "MODO_BOTON", SECO), "--en-seco")
        self.assertEqual(self._flag(paso["run"], "MODO_BOTON", "Comprobar y lanzar"), "")

    def test_las_campanas_reales_no_reciben_en_seco(self):
        for job in ("historico", "historico_2"):
            texto = yaml.safe_dump(P00["jobs"][job])
            self.assertNotIn("--en-seco", texto)
            self.assertNotIn("FLAG_SECO", texto)
        self.assertEqual(yaml.safe_dump(P00["jobs"]["historico_plan"]).count("--en-seco"), 1)

    def test_sin_artefactos_ni_r2_nuevos_en_seco(self):
        self.assertNotIn("upload-artifact", yaml.safe_dump(P00))
        subir = _paso("historico_prueba", "subir el producto a R2")
        self.assertIn(SECO, subir["if"])  # el paso de subir sigue excluido en seco

    def test_el_workflow_declara_el_cambio_y_su_copia_anterior(self):
        cab = (ROOT / ".github/workflows/p00-campana.yml").read_text(encoding="utf-8").splitlines()[:4]
        self.assertIn("VERSIÓN: 1.5.8", cab[2])  # autonómicas subió la 1.5.7 de T-784 a 1.5.8
        self.assertTrue((ROOT / cab[3].split("ANTERIOR: ")[1]).is_file())


if __name__ == "__main__":
    unittest.main()
