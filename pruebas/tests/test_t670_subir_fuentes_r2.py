"""T-670: subir a R2 las fuentes del índice que faltan (motor/herramientas/subir_fuentes_r2.py 1.0.0 y P70 1.3.0).

Un índice y un R2 simulados (sin red ni credenciales). Los valores esperados son literales (las huellas de la prueba), no
recalculados con el código bajo prueba, salvo la huella de unos bytes de prueba, que sale de hashlib.
"""
import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import subir_fuentes_r2 as S  # noqa: E402

CONT_A = b"PK\x03\x04 censo por seccion de prueba"
CONT_B = b"PK\x03\x04 cartografia de prueba, algo mas larga"
CONT_C = b"codigo;valor\n1;2\n"
URL_A, URL_B, URL_C = S.URLS_PADRON[1], S.URLS_PADRON[2], S.URLS_PADRON[0]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def indice(**cambios):
    f = {
        "a.zip": {"clave": "arc-e/fuentes/ine/a_" + sha(CONT_A)[:12] + ".zip", "sha256": sha(CONT_A), "bytes": len(CONT_A), "origen_url": URL_A},
        "b.zip": {"clave": "fuentes/ine/2011/b.zip", "sha256": sha(CONT_B), "bytes": len(CONT_B), "origen_url": URL_B},
        "c.csv": {"clave": "arc-e/fuentes/ine/c_" + sha(CONT_C)[:12] + ".csv", "sha256": sha(CONT_C), "bytes": len(CONT_C), "origen_url": URL_C},
        "otra.zip": {"clave": "arc-e/fuentes/ine/otra.zip", "sha256": "0" * 64, "bytes": 1, "origen_url": "https://www.ine.es/prodyser/cartografia/seccionado_2020.zip"},
    }
    for k, v in cambios.items():
        if v is None:
            f.pop(k)
        else:
            f[k].update(v)
    return {"fuentes": f}


class R2Falso:
    """R2 en memoria: clave -> (bytes, sha256 o None)."""

    def __init__(self, objetos=None):
        self.objetos = dict(objetos or {})
        self.puestos = []

    def head(self, clave):
        if clave not in self.objetos:
            return None
        n, s = self.objetos[clave]
        return {"bytes": n, "sha256": s}

    def put(self, ruta, clave, sha256):
        data = Path(ruta).read_bytes()
        self.puestos.append(clave)
        self.objetos[clave] = (len(data), sha256)


class Descargas:
    def __init__(self, contenidos):
        self.contenidos = contenidos
        self.pedidas = []

    def __call__(self, url, destino):
        self.pedidas.append(url)
        data = self.contenidos[url]
        Path(destino).write_bytes(data)
        return hashlib.sha256(data).hexdigest(), len(data)


class SubirFuentes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ix = indice()
        self.piezas = S.seleccionar_piezas(self.ix)
        self.web = Descargas({URL_A: CONT_A, URL_B: CONT_B, URL_C: CONT_C})

    def correr(self, r2, web=None):
        return S.subir_faltantes(self.piezas, r2, Path(self.tmp.name) / "w", web or self.web)

    def estados(self, inf):
        return {r.pieza: r.estado for r in inf.resultados}

    # --- selección
    def test_solo_el_grupo_padron_con_el_filtro_de_url(self):
        self.assertEqual(sorted(p.nombre for p in self.piezas), ["a.zip", "b.zip", "c.csv"])

    def test_sin_una_pieza_o_con_ficha_incompleta_falla_cerrado(self):
        with self.assertRaises(S.FuentesError) as c:
            S.seleccionar_piezas(indice(**{"b.zip": None}))
        self.assertIn("FUENTES_PIEZAS_INCOMPLETAS", str(c.exception))
        with self.assertRaises(S.FuentesError) as c:
            S.seleccionar_piezas(indice(**{"b.zip": {"sha256": ""}}))
        self.assertIn("FUENTES_FICHA_INCOMPLETA", str(c.exception))

    def test_clave_fuera_de_fuentes_se_rechaza(self):
        for mala in ("interno/x.zip", "fuentes/../interno/x.zip", "/fuentes/x.zip"):
            with self.assertRaises(S.FuentesError, msg=mala):
                S.seleccionar_piezas(indice(**{"b.zip": {"clave": mala}}))

    # --- si falta, sube
    def test_si_falta_baja_verifica_sube_y_comprueba(self):
        r2 = R2Falso({self.piezas[2].clave: (len(CONT_C), sha(CONT_C))})  # c.csv ya está
        inf = self.correr(r2)
        self.assertEqual(self.estados(inf), {"a.zip": "subida", "b.zip": "subida", "c.csv": "saltada"})
        self.assertEqual(inf.codigo, 0)
        self.assertEqual(sorted(r2.puestos), sorted([self.piezas[0].clave, self.piezas[1].clave]))
        self.assertEqual(r2.objetos["fuentes/ine/2011/b.zip"], (len(CONT_B), sha(CONT_B)))  # metadato sha256 y bytes
        self.assertEqual(sorted(self.web.pedidas), sorted([URL_A, URL_B]))  # lo que está no se baja
        self.assertEqual((inf.cuenta("subida"), inf.cuenta("saltada"), inf.cuenta("fallida")), (2, 1, 0))
        self.assertFalse(list((Path(self.tmp.name) / "w").glob("*.part")))  # sin restos

    # --- si es igual, salta
    def test_si_es_igual_salta_sin_bajar_ni_subir(self):
        r2 = R2Falso({p.clave: (p.bytes, p.sha256) for p in self.piezas})
        inf = self.correr(r2)
        self.assertEqual(set(self.estados(inf).values()), {"saltada"})
        self.assertEqual((r2.puestos, self.web.pedidas, inf.codigo), ([], [], 0))

    def test_sin_metadato_sha256_para_aunque_los_bytes_coincidan(self):
        # mismos bytes sin huella que comparar no prueban mismo contenido (D-198): PARA como «distinta», sin bajar ni subir
        r2 = R2Falso({"fuentes/ine/2011/b.zip": (len(CONT_B), None)})
        inf = self.correr(r2)
        self.assertEqual(inf.codigo, S.SALIDA_INMUTABLE)
        self.assertEqual(self.estados(inf), {"a.zip": "subida", "b.zip": "fallida", "c.csv": "subida"})  # T-747c: cada pieza con su resultado; solo b queda parada
        self.assertIn("objeto en R2 sin huella verificable: verificar a mano", next(r.detalle for r in inf.resultados if r.estado == "fallida"))
        self.assertEqual(sorted(r2.puestos), sorted([self.piezas[0].clave, self.piezas[2].clave]))
        self.assertEqual(sorted(self.web.pedidas), sorted([URL_A, URL_C]))  # b no se baja ni se sube
        self.assertEqual(r2.objetos["fuentes/ine/2011/b.zip"], (len(CONT_B), None), "no se pisa")

    # --- si es distinto, para (D-198)
    def test_si_hay_otra_huella_esa_pieza_para_y_las_demas_siguen(self):
        for malo in ({"sha256": "f" * 64, "bytes": len(CONT_B)}, {"sha256": sha(CONT_B), "bytes": len(CONT_B) + 1}, {"sha256": None, "bytes": len(CONT_B) + 1}):
            r2 = R2Falso({"fuentes/ine/2011/b.zip": (malo["bytes"], malo["sha256"])})
            web = Descargas({URL_A: CONT_A, URL_B: CONT_B, URL_C: CONT_C})
            inf = self.correr(r2, web)
            self.assertEqual(inf.codigo, S.SALIDA_INMUTABLE, malo)
            self.assertEqual(self.estados(inf), {"a.zip": "subida", "b.zip": "fallida", "c.csv": "subida"})  # T-747c: la pieza D-198 para, las demás siguen
            self.assertEqual(sorted(r2.puestos), sorted([self.piezas[0].clave, self.piezas[2].clave]), "solo sube las que sí faltaban, nunca la distinta")
            self.assertEqual(sorted(web.pedidas), sorted([URL_A, URL_C]))
            self.assertIn("D-198", next(r.detalle for r in inf.resultados if r.estado == "fallida"))
            self.assertEqual(r2.objetos["fuentes/ine/2011/b.zip"], (malo["bytes"], malo["sha256"]), "no se pisa")

    # --- si la huella descargada no coincide, no sube
    def test_huella_descargada_distinta_no_sube_y_dice_la_medida(self):
        web = Descargas({URL_A: CONT_A, URL_B: CONT_B + b"x", URL_C: CONT_C})
        r2 = R2Falso()
        inf = self.correr(r2, web)
        self.assertEqual(inf.codigo, S.SALIDA_FALLO)
        self.assertEqual(self.estados(inf)["b.zip"], "fallida")
        self.assertNotIn("fuentes/ine/2011/b.zip", r2.puestos)  # put nunca se llama con la huella descargada distinta
        self.assertNotIn("fuentes/ine/2011/b.zip", r2.objetos)
        det = next(r.detalle for r in inf.resultados if r.pieza == "b.zip")
        self.assertIn(sha(CONT_B + b"x"), det)  # la huella medida
        self.assertIn(f"bytes={len(CONT_B) + 1}", det)
        self.assertEqual((self.estados(inf)["a.zip"], self.estados(inf)["c.csv"]), ("subida", "subida"))  # las demás siguen

    def test_si_tras_subir_r2_no_cuadra_la_pieza_falla(self):
        class R2Roto(R2Falso):
            def put(self, ruta, clave, sha256):
                super().put(ruta, clave, sha256)
                self.objetos[clave] = (1, sha256)  # objeto parcial

        inf = self.correr(R2Roto())
        self.assertEqual(inf.cuenta("subida"), 0)
        self.assertEqual(inf.cuenta("fallida"), 3)
        self.assertEqual(inf.codigo, S.SALIDA_FALLO)

    def test_resumen_cuenta_subidas_saltadas_y_fallidas(self):
        r2 = R2Falso({self.piezas[2].clave: (len(CONT_C), sha(CONT_C))})
        web = Descargas({URL_A: CONT_A, URL_B: CONT_B + b"x", URL_C: CONT_C})
        txt = S.resumen(self.correr(r2, web))
        self.assertIn("Subidas: 1 · saltadas: 1 · fallidas: 1", txt)


class CliAws(unittest.TestCase):
    """`R2Aws` contra una CLI `aws` falsa: 404 = falta; el metadato sha256 se lee en minúsculas; otro error se propaga."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = Path(self.tmp.name)
        self.registro = d / "llamadas.txt"
        aws = d / "aws"
        aws.write_text(
            "#!/bin/bash\n"
            f'echo "$@" >> "{self.registro}"\n'
            'case "$*" in\n'
            '  *"head-object"*"--key falta"*) echo "An error occurred (404) when calling the HeadObject operation: Not Found" >&2; exit 254;;\n'
            '  *"head-object"*"--key prohibido"*) echo "An error occurred (403) when calling the HeadObject operation: Forbidden" >&2; exit 254;;\n'
            '  *"head-object"*) echo \'{"ContentLength": 12, "Metadata": {"Sha256": "abc"}}\';;\n'
            "esac\n",
            encoding="utf-8",
        )
        aws.chmod(aws.stat().st_mode | stat.S_IEXEC)
        self.path_anterior = os.environ["PATH"]
        os.environ["PATH"] = f"{d}:{self.path_anterior}"
        self.addCleanup(lambda: os.environ.__setitem__("PATH", self.path_anterior))
        self.r2 = S.R2Aws("cubo", "https://x.r2.cloudflarestorage.com")

    def test_head_falta_existe_y_error(self):
        self.assertIsNone(self.r2.head("falta"))
        self.assertEqual(self.r2.head("fuentes/x.zip"), {"bytes": 12, "sha256": "abc"})
        with self.assertRaises(S.FuentesError) as c:
            self.r2.head("prohibido")
        self.assertIn("FUENTES_R2_HEAD_FALLO", str(c.exception))

    def test_put_lleva_el_metadato_sha256(self):
        f = Path(self.tmp.name) / "p.zip"
        f.write_bytes(b"x")
        self.r2.put(f, "fuentes/ine/2011/p.zip", "a" * 64)
        ultima = self.registro.read_text().splitlines()[-1]
        self.assertIn("s3 cp", ultima)
        self.assertIn("s3://cubo/fuentes/ine/2011/p.zip", ultima)
        self.assertIn("--metadata sha256=" + "a" * 64, ultima)

    def test_sin_claves_de_entorno_sale_con_2(self):
        previo = {k: os.environ.pop(k, None) for k in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_ACCOUNT_ID", "R2_BUCKET")}
        try:
            rc = S.main(["--indice", str(ROOT / "motor/orchestracion/fuentes_r2.json")])
        finally:
            os.environ.update({k: v for k, v in previo.items() if v is not None})
        self.assertEqual(rc, S.SALIDA_CONFIG)


class IndiceReal(unittest.TestCase):
    """El índice versionado trae las piezas esperadas: las dos que faltan, con los bytes del encargo."""

    def test_las_dos_piezas_que_faltan_tienen_clave_y_bytes_del_encargo(self):
        piezas = {p.nombre: p for p in S.seleccionar_piezas(json.loads((ROOT / "motor" / S.INDICE).read_text(encoding="utf-8")))}
        self.assertEqual(len(piezas), 5)  # T-599: más el padrón municipal 29005; T-747c: y 65034.csv.zip (opcionales del grupo)
        c = piezas["29005.csv"]
        self.assertEqual((c.bytes, c.clave, c.sha256), (28262006, "arc-e/fuentes/ine/29005_82ec11d6a428.csv", "82ec11d6a428cd6605e57f4e3580e5b2940edce6a2317d11fd1f78538382dd3a"))
        a = piezas["indicadores_seccion_censal_csv.zip"]
        b = piezas["cartografia_censo2011_nacional.zip"]
        self.assertEqual((a.bytes, a.clave), (4575186, "arc-e/fuentes/ine/indicadores_seccion_censal_csv_305a19f11b87.zip"))
        self.assertEqual((b.bytes, b.clave), (64103930, "fuentes/ine/2011/cartografia_censo2011_nacional.zip"))


class WorkflowP70(unittest.TestCase):
    ACCION = "P76 Subir al archivo las fuentes del índice que faltan"

    @classmethod
    def setUpClass(cls):
        import yaml
        cls.texto = (ROOT / ".github/workflows/p70-archivo.yml").read_text(encoding="utf-8")
        cls.wf = yaml.safe_load(cls.texto)

    def test_la_opcion_aparece_sin_parametros_tecnicos_nuevos(self):
        ent = (self.wf.get("on") or self.wf.get(True))["workflow_dispatch"]["inputs"]
        self.assertIn(self.ACCION, ent["accion"]["options"])
        self.assertEqual(sorted(ent), ["accion", "eleccion", "simular", "territorios"])  # D-129/D-130: ninguna entrada nueva

    def test_job_solo_lectura_un_escritor_y_codigo_de_main(self):
        j = self.wf["jobs"]["subir_fuentes_r2"]
        self.assertEqual(j["if"], f"${{{{ inputs.accion == '{self.ACCION}' }}}}")
        self.assertEqual(j["permissions"], {"contents": "read"})
        self.assertEqual(j["concurrency"]["group"], "archivar-artefactos-r2")
        self.assertEqual(j["steps"][0]["with"], {"ref": "main"})  # índice y herramienta de main, no de la rama lanzada
        paso = next(s for s in j["steps"] if "subir_fuentes_r2.py" in s.get("run", ""))
        self.assertEqual(sorted(paso["env"]), ["AWS_ACCESS_KEY_ID", "AWS_DEFAULT_REGION", "AWS_SECRET_ACCESS_KEY", "R2_ACCOUNT_ID", "R2_BUCKET"])
        self.assertNotIn("inputs.", paso["run"])
        self.assertNotIn("git push", paso["run"])

    def test_mismos_secretos_de_r2_que_el_job_listar(self):
        env_listar = self.wf["jobs"]["listar"]["steps"][1]["env"]
        paso = next(s for s in self.wf["jobs"]["subir_fuentes_r2"]["steps"] if "subir_fuentes_r2.py" in s.get("run", ""))
        for k in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_BUCKET"):
            self.assertEqual(paso["env"][k], env_listar[k])

    def test_el_paso_run_bajo_bash_eo_pipefail_propaga_el_codigo(self):
        paso = next(s for s in self.wf["jobs"]["subir_fuentes_r2"]["steps"] if "subir_fuentes_r2.py" in s.get("run", ""))
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "motor/herramientas").mkdir(parents=True)
            (d / "motor/orchestracion").mkdir(parents=True)
            for rc in (0, 1, 3):
                (d / "motor/herramientas/subir_fuentes_r2.py").write_text(f"import sys\nsys.exit({rc})\n", encoding="utf-8")
                p = subprocess.run(["bash", "-eo", "pipefail", "-c", paso["run"]], cwd=d, env=dict(os.environ, RUNNER_TEMP=str(d)), capture_output=True, text=True)
                self.assertEqual(p.returncode, rc)

    def test_cabecera_1_3_0_con_copia_anterior(self):
        self.assertRegex(self.texto, r"# VERSIÓN: 1\.([3-9]|\d\d)\.\d+\n")  # T-695 (1.3.1) y T-598b (1.4.0) siguen llevando la acción de la 1.3.0
        self.assertRegex(self.texto, r"# ANTERIOR[^\n]*: archivo/legacy/workflows/p70-archivo_v1\.2\.0_20261202\.yml\n")
        if (ROOT / ".git").exists():
            self.assertTrue((ROOT / "archivo/legacy/workflows/p70-archivo_v1.2.0_20261202.yml").is_file())


if __name__ == "__main__":
    unittest.main()
