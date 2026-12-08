"""T-599 PR 2 (diseño T-395 §4, D-256): producto de un mapa por época en R2: empaquetado, MANIFEST, semáforo, medidas y subida.

Raíz sintética con su propio contrato por elección; sin red ni R2 (la subida usa un `ejecutar` simulado).
"""
import hashlib
import json
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

from herramientas import historico_epoca_r2 as h

CONTRATO = {"eleccion": "2019-11", "fecha": "2019-11-10", "seccionado": {"anio": 2020}, "poblacion": {"anio_referencia": 2020},
            "provincias": {
                "22": {"territorio": "nac22", "K": 3, "estado": "LISTA", "poblacion": {"pct_no_dato": "0.0000"}},
                "28": {"territorio": "nac28", "K": 3, "estado": "LISTA", "poblacion": {"pct_no_dato": "2.5000", "sin_poblacion_resuelto": {"x": 1}}}}}


def _geojson(pobs):
    return json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": None, "properties": {"district_id": i, "district_pop": p, "winner_party": "PSOE"}} for i, p in enumerate(pobs)]}).encode()


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.tmp = Path(self._t.name)
        self.root = self.tmp / "raiz"
        (self.root / "motor/configuracion/historico_epoca").mkdir(parents=True)
        (self.root / "motor/configuracion/historico_epoca/contrato_2019_11.json").write_text(json.dumps(CONTRATO), encoding="utf-8")
        self.src = self.tmp / "src"
        self.src.mkdir()

    def entradas(self, territorio="nac22", pobs=(1000, 1000, 1000), estado="PASS", k_m08=3):
        (self.src / "m06.geojson").write_bytes(_geojson(pobs))
        (self.src / "m08.geojson").write_bytes(_geojson([1] * k_m08))
        (self.src / "puerta.json").write_text(json.dumps({"estado": estado, "m07": "PASS"}), encoding="utf-8")
        (self.src / "resumen.csv").write_text("distrito,ganador\n0,PSOE\n", encoding="utf-8")
        (self.src / "comp.csv").write_text("seccion,distrito\n1,0\n", encoding="utf-8")
        return dict(m06=self.src / "m06.geojson", m08=self.src / "m08.geojson", puerta=self.src / "puerta.json",
                    resumen=self.src / "resumen.csv", composicion=self.src / "comp.csv")

    def empaquetar(self, territorio="nac22", run="1001", destino=None, **kw):
        e = self.entradas(territorio, **kw)
        return h.empaquetar("2019-11", territorio, run, destino=destino or self.tmp / f"out_{territorio}_{run}", segundos=12.34, root=self.root, **e)


class Empaquetado(Base):
    def test_manifiesto_con_lo_que_pide_el_registro(self):
        m = self.empaquetar()
        self.assertEqual((m["historico_id"], m["territory_id"], m["run_id"], m["election_date"], m["clave"]),
                         ("nac22_h2019_11", "nac22", "1001", "2019-11-10", "productos/nac22_h2019_11/1001/"))
        self.assertEqual(m["datos_epoca"], {"seccionado": "2020", "padron": "2020", "k_oficial": 3})
        self.assertEqual((m["expected_districts"], m["semaforo"], m["aviso_epoca"]), (3, "verde", None))
        self.assertEqual(m["puerta"]["estado"], "PASS")
        self.assertEqual(sorted(m["ficheros"]), ["PUERTA_nac22_2019_11.json", "composicion_m06.csv", "nac22_h2019_11_m06_distritos.geojson.zip",
                                                  "nac22_h2019_11_m08_distritos_resultados.geojson.zip", "resumen_electoral.csv"])

    def test_el_zip_lleva_un_geojson_y_el_linaje_es_su_sha256(self):
        d = self.tmp / "out"
        m = self.empaquetar(destino=d)
        z06 = d / "nac22_h2019_11_m06_distritos.geojson.zip"
        with zipfile.ZipFile(z06) as z:
            self.assertEqual(z.namelist(), ["nac22_h2019_11_m06_distritos.geojson"])
        self.assertEqual(m["linaje"]["m06_sha256"], hashlib.sha256(z06.read_bytes()).hexdigest())

    def test_identidad_estable_entre_repeticiones(self):
        self.assertEqual(self.empaquetar(destino=self.tmp / "a")["identidad"], self.empaquetar(destino=self.tmp / "b")["identidad"])

    def test_medidas_del_ensayo(self):
        m = self.empaquetar(pobs=(1000, 1100, 900))  # media 1000: desvío máximo 10 %
        self.assertEqual(m["medidas"], {"segundos": 12.3, "distritos": 3, "desvio_max_pct": 10.0})

    def test_zip_de_entrada_tambien_vale(self):
        e = self.entradas()
        z = self.src / "m06.zip"
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("x.geojson", e["m06"].read_bytes())
        e["m06"] = z
        m = h.empaquetar("2019-11", "nac22", "7", destino=self.tmp / "z", root=self.root, **e)
        self.assertEqual(m["medidas"]["distritos"], 3)


class Rechazos(Base):
    def test_puerta_que_no_es_pass(self):
        with self.assertRaisesRegex(h.ErrorProducto, "PUERTA_NO_PASS"):
            self.empaquetar(estado="FAIL")

    def test_distritos_distintos_de_k(self):
        with self.assertRaisesRegex(h.ErrorProducto, "DISTRITOS_NO_CUADRAN"):
            self.empaquetar(pobs=(1, 2))
        with self.assertRaisesRegex(h.ErrorProducto, "DISTRITOS_NO_CUADRAN"):
            self.empaquetar(k_m08=2)

    def test_territorio_fuera_del_contrato_y_run_invalido(self):
        with self.assertRaisesRegex(h.ErrorProducto, "no está en el contrato"):
            self.empaquetar(territorio="nac01")
        with self.assertRaisesRegex(h.ErrorProducto, "run_id inválido"):
            self.empaquetar(run="../x")


class Semaforo(unittest.TestCase):
    def test_verde_y_ambar_con_aviso(self):
        self.assertEqual(h.semaforo({"pct_no_dato": "0.0000"}), ("verde", None))
        sem, aviso = h.semaforo({"pct_no_dato": "2.5000", "sin_seccionado_resuelto": {"asignadas": [1]}})
        self.assertEqual(sem, "ambar")
        self.assertIn("2.50 % de la población sin dato", aviso)
        self.assertIn("asignadas a la sección que las contiene", aviso)

    def test_ambar_solo_por_marca(self):
        self.assertEqual(h.semaforo({"pct_no_dato": "0.0000", "sin_cuadre_municipal": [1]})[0], "ambar")


class Ambar(Base):
    def test_provincia_ambar_lleva_aviso_en_el_manifiesto(self):
        m = self.empaquetar(territorio="nac28")
        self.assertEqual(m["semaforo"], "ambar")
        self.assertTrue(m["aviso_epoca"].startswith("Parte de la población de esta época es estimada"))


class Relectura(Base):
    def test_comprobar_acepta_lo_empaquetado_y_rechaza_cambios(self):
        d = self.tmp / "p"
        self.empaquetar(destino=d)
        self.assertEqual(h.comprobar_manifiesto(d)["historico_id"], "nac22_h2019_11")
        (d / "resumen_electoral.csv").write_text("alterado\n", encoding="utf-8")
        with self.assertRaisesRegex(h.ErrorProducto, "FICHERO_DISTINTO"):
            h.comprobar_manifiesto(d)

    def test_resumen_junta_los_manifiestos(self):
        self.empaquetar(destino=self.tmp / "t" / "a")
        self.empaquetar(territorio="nac28", destino=self.tmp / "t" / "b")
        csv_txt, md = h.resumen([self.tmp / "t"])
        self.assertEqual(csv_txt.splitlines()[0], "eleccion,historico_id,K,puerta,semaforo,segundos,desvio_max_pct")
        self.assertEqual(csv_txt.splitlines()[1:], ["2019-11,nac22_h2019_11,3,PASS,verde,12.3,0.0", "2019-11,nac28_h2019_11,3,PASS,ambar,12.3,0.0"])
        self.assertIn("| 2019-11 | nac28_h2019_11 | 3 | PASS | ambar | 12.3 | 0.0 |", md)


class DesdeCadena(Base):
    def _montar(self, territorio="nac22"):
        rn = f"{territorio}_h2019_11"
        pre = self.root / f"motor/territorios/{territorio}/.cache/ddd/preparacion/{rn}"
        m07 = self.root / f"motor/territorios/{territorio}/.cache/ddd/historico_epoca/{rn}/m07"
        sal = self.tmp / "salida"
        for d in (pre, m07, sal / "2019-11" / territorio):
            d.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(pre / f"{rn}_m06_distritos.geojson.zip", "w") as z:
            z.writestr("x.geojson", _geojson([1000, 1000, 1000]))
        with zipfile.ZipFile(m07 / "m08_distritos_resultados.geojson.zip", "w") as z:
            z.writestr("y.geojson", _geojson([1, 1, 1]))
        (pre / f"{rn}_m06_composicion_distritos.csv").write_text("seccion,distrito\n1,0\n", encoding="utf-8")
        (sal / "2019-11" / territorio / "resumen_electoral.csv").write_text("distrito,ganador\n0,PSOE\n", encoding="utf-8")
        (sal / f"PUERTA_{territorio}_2019_11.json").write_text(json.dumps({"estado": "PASS", "m07": "PASS"}), encoding="utf-8")
        return sal

    def test_localiza_lo_que_deja_la_cadena(self):
        sal = self._montar()
        m = h.desde_cadena("2019-11", "nac22", "55", sal, self.tmp / "p", segundos=40.0, root=self.root)
        self.assertEqual((m["historico_id"], m["clave"], m["medidas"]["segundos"], m["semaforo"]), ("nac22_h2019_11", "productos/nac22_h2019_11/55/", 40.0, "verde"))
        h.comprobar_manifiesto(self.tmp / "p")

    def test_sin_algo_de_lo_que_deja_la_cadena_falla(self):
        sal = self._montar()
        (sal / "PUERTA_nac22_2019_11.json").unlink()
        with self.assertRaises(FileNotFoundError):
            h.desde_cadena("2019-11", "nac22", "55", sal, self.tmp / "p", root=self.root)

    def _cli(self, sal):
        args = ["desde-cadena", "--eleccion", "2019-11", "--territorio", "nac22", "--run", "55", "--salida", str(sal),
                "--destino", str(self.tmp / "p"), "--segundos", "40", "--raiz", str(self.root)]
        return h.main(args)

    def test_cli_desde_cadena_con_los_argumentos_del_workflow(self):
        sal = self._montar()
        self.assertEqual(self._cli(sal), 0)
        self.assertEqual(h.comprobar_manifiesto(self.tmp / "p")["clave"], "productos/nac22_h2019_11/55/")

    def test_cli_desde_cadena_control_negativo(self):
        sal = self._montar()
        (sal / "PUERTA_nac22_2019_11.json").unlink()
        with self.assertRaises(FileNotFoundError):
            self._cli(sal)


class Matriz(Base):
    LATERAL = """schema: ddd-preparation-catalog/1.1
default_edition: '2025'
territories:
- territory_id: nac22_h2019_11
  name: Congreso Huesca (2019-11)
  editions:
    2019-11:
      territory_declared: true
      historico_epoca: {estado: LISTA}
- territory_id: nac28_h2019_11
  name: Congreso Madrid (2019-11)
  editions:
    2019-11:
      territory_declared: false
      historico_epoca: {estado: BLOQUEADA_RELLENO}
"""

    def test_clave_a_eleccion(self):
        self.assertEqual(h.eleccion_de_clave("201911"), "2019-11")
        self.assertEqual(h.eleccion_de_clave("201111"), "2011-11")
        for mala in ("202307", "2019", "x", "201912"):
            with self.subTest(mala=mala), self.assertRaises(h.ErrorProducto):
                h.eleccion_de_clave(mala)

    def test_filtrar_aparta_lo_no_declarado_con_su_causa(self):
        (self.root / "motor/configuracion/catalogo_preparacion_historico.yaml").write_text(self.LATERAL, encoding="utf-8")
        filas = [{"territorio": "nac22", "provincia": "22"}, {"territorio": "nac28", "provincia": "28"}, {"territorio": "nac99", "provincia": "99"}]
        ok, fuera = h.filtrar("201911", filas, root=self.root)
        self.assertEqual([f["territorio"] for f in ok], ["nac22"])
        self.assertEqual([(f["territorio"], f["causa"]) for f in fuera], [("nac28", "BLOQUEADA_RELLENO"), ("nac99", "SIN_FILA_EN_EL_CATALOGO_HISTORICO")])


class Subida(Base):
    CFG = {"AWS_ACCESS_KEY_ID": "a", "AWS_SECRET_ACCESS_KEY": "b", "R2_ACCOUNT_ID": "c", "R2_BUCKET": "bk"}
    NO_EXISTE = "An error occurred (404) when calling the HeadObject operation: Not Found"

    class R:
        def __init__(self, rc=0, stdout="", stderr=""):
            self.returncode, self.stdout, self.stderr = rc, stdout, stderr

    def test_sube_los_ficheros_y_el_manifiesto_el_ultimo(self):
        d = self.tmp / "p"
        self.empaquetar(destino=d)
        llamadas = []

        def ej(args):
            llamadas.append(args)
            return self.R(255, stderr=self.NO_EXISTE) if args[1] == "head-object" else self.R(0)
        clave = h.subir(d, ej, self.CFG)
        self.assertEqual(clave, "productos/nac22_h2019_11/1001/")
        destinos = [a[3] for a in llamadas if a[:2] == ["s3", "cp"]]
        self.assertEqual(destinos[-1], "s3://bk/productos/nac22_h2019_11/1001/MANIFEST.json")
        self.assertEqual(len(destinos), 6)

    def test_misma_identidad_no_reescribe_y_otra_identidad_falla(self):
        d = self.tmp / "p"
        man = self.empaquetar(destino=d)
        llamadas = []

        def ej_igual(args):
            llamadas.append(args)
            return self.R(0, json.dumps({"identidad": man["identidad"]}))
        self.assertEqual(h.subir(d, ej_igual, self.CFG), man["clave"])
        self.assertFalse([a for a in llamadas if a[:2] == ["s3", "cp"] and a[2] != f"s3://bk/{man['clave']}MANIFEST.json"])
        with self.assertRaises(SystemExit) as cm:
            h.subir(d, lambda a: self.R(0, json.dumps({"identidad": "0" * 64})), self.CFG)
        self.assertEqual(cm.exception.code, 45)

    def test_por_el_cableado_real_de_aws_r2_la_rama_idempotente_no_revienta(self):
        """El revisor vio que `.stdout` era None sin captura: aquí pasa por `aws_r2.ejecutar` con un lanzador simulado que exige capture_output y text."""
        d = self.tmp / "p"
        man = self.empaquetar(destino=d)
        vistos = []

        def run(argv, timeout=None, capture_output=False, text=False, **kw):
            vistos.append((argv[1:3], capture_output, text))
            if not (capture_output and text):  # sin captura, como antes de la corrección: stdout None
                return subprocess.CompletedProcess(argv, 0, None, None)
            if argv[2] == "head-object":
                return subprocess.CompletedProcess(argv, 0, "{}", "")
            return subprocess.CompletedProcess(argv, 0, json.dumps({"identidad": man["identidad"]}), "")
        self.assertEqual(h.subir(d, cfg=self.CFG, run=run), man["clave"])
        self.assertTrue(vistos and all(v[1] and v[2] for v in vistos))
        with self.assertRaises(SystemExit) as cm:
            h.subir(d, cfg=self.CFG, run=lambda argv, **kw: subprocess.CompletedProcess(
                argv, 0, json.dumps({"identidad": "1" * 64}) if argv[2] != "head-object" else "{}", ""))
        self.assertEqual(cm.exception.code, 45)

    def test_un_head_object_que_falla_por_otra_causa_no_sobrescribe(self):
        d = self.tmp / "p"
        self.empaquetar(destino=d)
        llamadas = []

        def ej(args):
            llamadas.append(args)
            return self.R(255, stderr="An error occurred (403) when calling the HeadObject operation: Forbidden")
        with self.assertRaisesRegex(h.ErrorProducto, "HEAD_FALLA"):
            h.subir(d, ej, self.CFG)
        self.assertEqual([a for a in llamadas if a[:2] == ["s3", "cp"]], [])  # nada subido

    def test_la_lectura_del_manifiesto_existente_que_falla_no_sobrescribe(self):
        d = self.tmp / "p"
        self.empaquetar(destino=d)
        with self.assertRaisesRegex(h.ErrorProducto, "LECTURA_FALLA"):
            h.subir(d, lambda a: self.R(0) if a[1] == "head-object" else self.R(1, stderr="boom"), self.CFG)

    def test_un_manifiesto_manipulado_no_cambia_la_clave_ni_los_nombres(self):
        d = self.tmp / "p"
        self.empaquetar(destino=d)
        m = json.loads((d / "MANIFEST.json").read_text(encoding="utf-8"))
        casos = {
            "clave ajena": dict(m, clave="productos/otro/1001/"),
            "clave con subida": dict(m, clave="productos/../x/"),
            "run con barra": dict(m, run_id="1/2"),
            "historico_id raro": dict(m, historico_id="x_h2019_11"),
            "nombre con ruta": dict(m, ficheros={**m["ficheros"], "../fuera.json": {"sha256": "0" * 64, "bytes": 1}}),
        }
        for nombre, falso in casos.items():
            (d / "MANIFEST.json").write_text(json.dumps(falso), encoding="utf-8")
            with self.subTest(nombre), self.assertRaises(h.ErrorProducto):
                h.subir(d, lambda a: self.R(0), self.CFG)

    def test_un_fallo_de_aws_sale_con_mensaje_de_actions_y_rc_1(self):
        import io
        from contextlib import redirect_stderr
        from unittest import mock
        from herramientas import aws_r2
        d = self.tmp / "p"
        self.empaquetar(destino=d)
        with mock.patch.dict("os.environ", self.CFG), mock.patch.object(h, "subir", side_effect=aws_r2.AwsFallo("AWS_TIMEOUT", "s3 cp: sin respuesta")):
            err = io.StringIO()
            with redirect_stderr(err):
                rc = h.main(["subir", str(d)])
        self.assertEqual(rc, 1)
        self.assertIn("::error::", err.getvalue())

    def test_sin_claves_de_r2_es_configuracion(self):
        d = self.tmp / "p"
        self.empaquetar(destino=d)
        with self.assertRaises(SystemExit) as cm:
            h.subir(d, lambda a: self.R(0), {k: "" for k in self.CFG})
        self.assertEqual(cm.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
