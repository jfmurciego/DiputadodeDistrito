"""T-697 (D-284): P80 ejecuta el motor dentro de la imagen ddd-production de P20 y falla cerrado si el entorno no coincide.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-03 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
Sin valores vivos fijados (T-728): el Python esperado, las huellas y los pines salen del operacion/Dockerfile, de LINEA_BASE.json y de operacion/requirements.lock, leídos aquí
con su propia expresión; los desajustes se fabrican a partir de ellos (sintéticos).
"""
import hashlib
import json
import platform
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from herramientas import entorno_imagen as e
from herramientas import p80_linea_base as lb_

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows"
P80 = yaml.safe_load((WF / "p80-verificacion-motor.yml").read_text(encoding="utf-8"))
SHA = "0123456789abcdef0123456789abcdef01234567"
IMAGEN = f"ddd-production:{SHA}"
# Valores esperados derivados de las fuentes, no copiados (T-728).
PY_IMAGEN = re.search(r"(?m)^FROM\s+python:(\d+\.\d+\.\d+)", (ROOT / "operacion/Dockerfile").read_text(encoding="utf-8")).group(1)
LB = json.loads((ROOT / "archivo/docs/ESTUDIOS/T666_DESLINDE_FORMACION_GLOBAL/comparacion/LINEA_BASE.json").read_text(encoding="utf-8"))
PINES = {k.lower(): v for k, v in re.findall(r"(?im)^([A-Za-z0-9_.-]+)==(\S+)", (ROOT / "operacion/requirements.lock").read_text(encoding="utf-8"))}
_mayor, _menor, _parche = PY_IMAGEN.split(".")
OTRO_PY = f"{_mayor}.{int(_menor) + 2}.{_parche}"  # otro menor (el desajuste de T-697: el runner usaba otro Python que la imagen)
OTRO_PARCHE = f"{_mayor}.{_menor}.{int(_parche) + 5}"
VER = lambda nombre: PINES[nombre.lower()]  # noqa: E731  entorno que cumple el lock
JOBS_MOTOR = ("bateria", "competicion", "aceptacion", "linea_base")
MOTOR = re.compile(r"motor/modulos/0[1-5]|ddd_motor2|deslinde|operacion/procedimiento\.sh|gerrychain|"
                   r"bateria_motor\.py\s+(entradas|motor|competir|huella|indicadores|aceptacion|matriz)")
# Pasos de OTROS workflows que llaman al motor fuera de la imagen: hallazgo documentado en la tabla B, no corregido aquí (T-697).
FUERA_CONOCIDOS = {
    ("p20-distritos.yml", "Normalizar la entrada del motor"), ("p20-distritos.yml", "Validar lanzador común"),
    ("p20-distritos.yml", "P26 dependencias del motor 2 (las de la batería)"), ("p20-distritos.yml", "P26 competición del motor 2"),
    ("p20-distritos.yml", "P26 verificar que el M06 es el plan ganador"), ("p20-distritos.yml", "Conservar fallo explícito de GerryChain 50"),
    ("p20-distritos.yml", "Construir y materializar manifiesto M06 durable"),
}


def comp(**kw):
    kw.setdefault("version_de", VER)
    return e.comprobar(**kw)


def _tmp(texto: str) -> Path:
    d = Path(tempfile.mkdtemp())
    f = d / "f"
    f.write_text(texto, encoding="utf-8")
    return f


class ComprobarEntorno(unittest.TestCase):
    def test_el_dockerfile_fija_el_python_de_la_linea_base(self):
        self.assertEqual(e.python_de_la_imagen(), PY_IMAGEN)
        self.assertEqual(e.python_de_la_linea_base(), LB["entorno"]["python"])
        self.assertEqual(PY_IMAGEN, LB["entorno"]["python"])

    def test_runner_con_python_313_falla_cerrado_con_su_motivo(self):
        """El desajuste de T-697: P80 corría en el runner con CPython 3.13.18 y las huellas de nac06 y nac36 cambian."""
        with self.assertRaises(e.EntornoDistinto) as c:
            comp(python_actual=OTRO_PY, imagen=IMAGEN, sha=SHA)
        self.assertEqual(c.exception.codigo, "P80_INTERPRETE_DISTINTO")
        self.assertIn(OTRO_PY, str(c.exception))
        self.assertIn(PY_IMAGEN, str(c.exception))

    def test_otro_parche_de_python_tambien_falla(self):
        with self.assertRaises(e.EntornoDistinto):
            comp(python_actual=OTRO_PARCHE, imagen=IMAGEN, sha=SHA)

    def test_entorno_de_la_imagen_pasa(self):
        comp(python_actual=PY_IMAGEN, imagen=IMAGEN, sha=SHA)

    def test_imagen_distinta_de_la_de_p20_falla(self):
        for imagen in (f"ddd-production:{'f' * 40}", f"otra:{SHA}", ""):
            with self.assertRaises(e.EntornoDistinto) as c:
                comp(python_actual=PY_IMAGEN, imagen=imagen, sha=SHA)
            self.assertEqual(c.exception.codigo, "P80_IMAGEN_DISTINTA")

    def test_linea_base_de_otro_python_falla(self):
        lb = _tmp(json.dumps({"entorno": {"python": OTRO_PY}}))
        with self.assertRaises(e.EntornoDistinto) as c:
            comp(python_actual=PY_IMAGEN, imagen=IMAGEN, sha=SHA, linea_base=lb)
        self.assertEqual(c.exception.codigo, "P80_LINEA_BASE_DISTINTA")

    def test_dockerfile_sin_python_exacto_falla(self):
        d = _tmp("FROM python:3.11-slim\n")
        with self.assertRaises(e.EntornoDistinto) as c:
            comp(python_actual=PY_IMAGEN, imagen=IMAGEN, sha=SHA, dockerfile=d)
        self.assertEqual(c.exception.codigo, "P80_DOCKERFILE_ILEGIBLE")

    def test_cli_en_este_interprete(self):
        """Ejecución real: fuera de la imagen (otro CPython) sale 3 con el motivo; dentro, con la imagen de P20, sale 0 si el entorno es el del lock."""
        env = {"GITHUB_SHA": SHA, "DDD_IMAGEN": IMAGEN, "PATH": "/usr/bin:/bin"}
        r = subprocess.run([sys.executable, "motor/herramientas/entorno_imagen.py", "comprobar"], cwd=ROOT, env=env,
                           capture_output=True, text=True)
        if platform.python_version() == PY_IMAGEN:
            self.assertIn(r.returncode, (0, 3), r.stdout + r.stderr)  # 3 solo si faltan dependencias del lock
        else:
            self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
            self.assertIn("P80_INTERPRETE_DISTINTO", r.stdout)

    def test_dependencias_distintas_del_lock_fallan_cerrado(self):
        """Control negativo: una dependencia con otra versión, o ausente, o un lock sin pines, para con P80_DEPENDENCIAS_DISTINTAS."""
        nombre = sorted(PINES)[0]
        for version_de in (lambda n: "0.0.0" if n.lower() == nombre else VER(n), lambda n: None if n.lower() == nombre else VER(n)):
            with self.assertRaises(e.EntornoDistinto) as c:
                comp(python_actual=PY_IMAGEN, imagen=IMAGEN, sha=SHA, version_de=version_de)
            self.assertEqual(c.exception.codigo, "P80_DEPENDENCIAS_DISTINTAS")
            self.assertIn(nombre, str(c.exception))
        with self.assertRaises(e.EntornoDistinto) as c:
            comp(python_actual=PY_IMAGEN, imagen=IMAGEN, sha=SHA, lock=_tmp("# sin pines\n"))
        self.assertEqual(c.exception.codigo, "P80_DEPENDENCIAS_DISTINTAS")

    def test_paquete_ausente_se_detecta_con_el_proveedor_real(self):
        self.assertTrue(e.dependencias_distintas(_tmp("paquete-que-no-existe-t697==1.0\n")))

    def test_etiqueta_de_p20(self):
        self.assertEqual(e.etiqueta_de_p20(SHA), IMAGEN)


class LineaBase(unittest.TestCase):
    def test_las_huellas_de_la_linea_base_son_las_de_3_11_y_no_las_de_3_13(self):
        """Invariantes de LINEA_BASE (T-685), sin copiar cifras: nac06 y nac36 con huella de 16 hex y distintas de las que daba 3.13 (T-666)."""
        h = lb_.huellas_esperadas()
        for t in lb_.TERRITORIOS:
            self.assertEqual(set(h[t]), {"formacion", "optimizacion"})
            for v in h[t].values():
                self.assertRegex(v, r"^[0-9a-f]{16}$")
            anteriores = LB["huellas_t666_anteriores"][t]["main"]  # medidas con CPython 3.13 (T-685)
            self.assertNotEqual(h[t], anteriores, t)


# Huellas de la línea base (derivadas del JSON) y un resumen «de 3.13» fabricado: las mismas con otra huella (invertida).
H311 = {t: LB["huellas"][t] for t in ("nac06", "nac36")}


def _resumen(h, **cambios):
    return "".join(f"{t} r4=0 r5=0 h4={v['formacion']} h5={v['optimizacion']} hard=hard=0 t4=1.0 t5=2.0\n" for t, v in h.items())


RESUMEN_311 = _resumen(H311)
RESUMEN_313 = _resumen({t: {k: v[::-1] for k, v in x.items()} for t, x in H311.items()})
VACIA = hashlib.sha256(b"").hexdigest()[:16]


class HuellasDeLaLineaBase(unittest.TestCase):
    def test_la_linea_base_real_se_lee_tal_cual(self):
        h = lb_.huellas_esperadas()
        for t, v in H311.items():
            self.assertEqual(h[t], v)

    def test_huellas_de_la_linea_base_pasan(self):
        self.assertEqual(lb_.comparar(lb_.leer_resumen(RESUMEN_311), H311), [])

    def test_huellas_distintas_paran_cerrado_con_su_motivo(self):
        errores = lb_.comparar(lb_.leer_resumen(RESUMEN_313), H311)
        self.assertEqual(len(errores), 4)
        self.assertTrue(all(x.startswith("P80_HUELLA_DISTINTA_DE_LINEA_BASE") for x in errores))

    def test_una_sola_huella_distinta_basta(self):
        r = lb_.leer_resumen(RESUMEN_311.replace(H311["nac36"]["optimizacion"], "0000000000000000"))
        errores = lb_.comparar(r, H311)
        self.assertEqual(len(errores), 1)
        self.assertIn("nac36 optimizacion", errores[0])

    def test_sin_medir_o_con_modulo_fallido_o_lista_vacia_falla(self):
        self.assertTrue(lb_.comparar({}, H311))
        r = lb_.leer_resumen(RESUMEN_311.replace("nac36 r4=0 r5=0", "nac36 r4=0 r5=1"))
        self.assertTrue(any("P80_LINEA_BASE_NO_CALCULADA: nac36" in x for x in lb_.comparar(r, H311)))
        self.assertTrue(lb_.comparar(lb_.leer_resumen(RESUMEN_311), H311, territorios=()))

    def test_cli_comparar_codigos_de_salida(self):
        for texto, rc in ((RESUMEN_311, 0), (RESUMEN_313, 5)):
            f = _tmp(texto)
            r = subprocess.run([sys.executable, "motor/herramientas/p80_linea_base.py", "comparar", str(f)], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(r.returncode, rc, r.stdout)
        self.assertEqual(subprocess.run([sys.executable, "motor/herramientas/p80_linea_base.py", "comparar", "/no/existe"], cwd=ROOT,
                                        capture_output=True, text=True).returncode, 5)

    def test_el_job_linea_base_de_p80(self):
        job = P80["jobs"]["linea_base"]
        self.assertEqual(job["if"], "${{ inputs.alcance == 'motor vigente' }}")
        self.assertEqual(job["env"]["PYTHONHASHSEED"], "0")
        runs = " ".join(s.get("run", "") for s in job["steps"])
        for sub in ("preparar", "formar", "comparar"):
            self.assertIn(f"p80_linea_base.py {sub}", runs)
        self.assertEqual(lb_.TERRITORIOS, ("nac06", "nac36"))


ESCRITOR = """
import zipfile, pathlib
t = {t!r}
c = pathlib.Path("motor/territorios") / t / ".cache/ddd/preparacion" / f"{{t}}_2026"
c.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(c / f"{{t}}_2026_{nombre}.geojson.zip", "w") as z:
    z.writestr("x.geojson", {contenido!r})
"""


def _raiz_falsa(t="nac06", cuerpo4="formacion", cuerpo5="optimizacion"):
    """Árbol mínimo con los dos módulos como scripts que escriben un zip real pequeño en la caché del territorio."""
    raiz = Path(tempfile.mkdtemp())
    (raiz / "motor/modulos").mkdir(parents=True)
    (raiz / "motor/modulos/04_generar_semillas.py").write_text(ESCRITOR.format(t=t, nombre="m04_semillas", contenido=cuerpo4), encoding="utf-8")
    (raiz / "motor/modulos/05_optimizar_distritos.py").write_text(ESCRITOR.format(t=t, nombre="m05_distritos_optimizados", contenido=cuerpo5), encoding="utf-8")
    (raiz / "motor/territorios" / t / "config").mkdir(parents=True)
    return raiz


class FormarYPreparar(unittest.TestCase):
    def setUp(self):
        from unittest import mock
        p = mock.patch.object(lb_, "carpeta_de", lambda raiz, t: t)
        p.start()
        self.addCleanup(p.stop)

    def _resumen(self, out):
        return lb_.leer_resumen((out / "formacion/resumen.txt").read_text(encoding="utf-8"))

    def test_formar_calcula_la_huella_con_zipfile_sin_unzip_ni_bc(self):
        import hashlib
        out = Path(tempfile.mkdtemp())
        self.assertEqual(lb_.formar(out, raiz=_raiz_falsa(), territorios=("nac06",)), 0)
        r = self._resumen(out)["nac06"]
        self.assertEqual((r["r4"], r["r5"]), ("0", "0"))
        self.assertEqual(r["formacion"], hashlib.sha256(b"formacion").hexdigest()[:16])
        self.assertEqual(r["optimizacion"], hashlib.sha256(b"optimizacion").hexdigest()[:16])

    def test_geojson_vacio_da_p80_huella_vacia(self):
        out = Path(tempfile.mkdtemp())
        lb_.formar(out, raiz=_raiz_falsa(cuerpo4="", cuerpo5=""), territorios=("nac06",))
        r = self._resumen(out)
        self.assertEqual(r["nac06"]["formacion"], VACIA)
        errores = lb_.comparar(r, {"nac06": H311["nac06"]}, territorios=("nac06",))
        self.assertEqual(len(errores), 2)
        self.assertTrue(all(x.startswith("P80_HUELLA_VACIA") for x in errores))

    def test_modulo_que_falla_no_deja_huella(self):
        raiz = _raiz_falsa()
        (raiz / "motor/modulos/04_generar_semillas.py").write_text("import sys; sys.exit(3)\n", encoding="utf-8")
        out = Path(tempfile.mkdtemp())
        lb_.formar(out, raiz=raiz, territorios=("nac06",))
        r = self._resumen(out)
        self.assertEqual((r["nac06"]["r4"], r["nac06"]["r5"], r["nac06"]["formacion"]), ("3", "NA", ""))
        self.assertTrue(any("P80_LINEA_BASE_NO_CALCULADA" in x for x in lb_.comparar(r, H311, territorios=("nac06",))))

    def test_herramienta_ausente_para_con_su_codigo(self):
        raiz = _raiz_falsa()
        (raiz / "motor/modulos/05_optimizar_distritos.py").unlink()
        self.assertEqual(lb_.formar(Path(tempfile.mkdtemp()), raiz=raiz, territorios=("nac06",)), lb_.SALIDA_HERRAMIENTA)

    def test_huella_zip_de_un_zip_real_y_ausente(self):
        import hashlib
        import zipfile
        d = Path(tempfile.mkdtemp())
        with zipfile.ZipFile(d / "a.zip", "w") as z:
            z.writestr("a", b"uno")
            z.writestr("b", b"dos")
        self.assertEqual(lb_.huella_zip(d / "a.zip"), hashlib.sha256(b"unodos").hexdigest()[:16])
        self.assertEqual(lb_.huella_zip(d / "no.zip"), "")

    def test_preparar_usa_el_contrato_2026_y_falla_si_una_entrada_no_esta_ok(self):
        import types
        nac_dir = Path(tempfile.mkdtemp())
        (nac_dir / "NACIONALES.json").write_text(json.dumps({"ficheros": {"seccionado_2025.zip": {"sha256": "s"}}}), encoding="utf-8")
        vistos = []

        def fabrica(estados):
            def entradas_uno(t, out, nac):
                vistos.append((t, nac, str(b.contrato(t))))
                return {"estado": estados[t], "tiempos": {}}
            b = types.SimpleNamespace(ROOT=Path("/r"), NACIONAL=nac_dir, carpeta_de=lambda raiz, t: t, contrato=None,
                                      nacionales=lambda a: None, entradas_uno=entradas_uno)
            return b
        self.assertEqual(lb_.preparar(Path("o"), b=fabrica({"nac06": "OK", "nac36": "OK"})), 0)
        self.assertEqual([v[0] for v in vistos], ["nac06", "nac36"])
        self.assertTrue(all(v[2].endswith(f"{v[0]}_2026.yaml") for v in vistos))
        self.assertEqual(vistos[0][1], {"seccionado_2025.zip": {"sha256": "s"}})
        self.assertEqual(lb_.preparar(Path("o"), b=fabrica({"nac06": "OK", "nac36": "FALLO_X"})), 1)


class WorkflowP80(unittest.TestCase):
    def pasos(self, job):
        return P80["jobs"][job]["steps"]

    def test_misma_imagen_que_p20(self):
        p20 = (WF / "p20-distritos.yml").read_text(encoding="utf-8")
        etiqueta = re.search(r"(?m)^\s*tags:\s*(ddd-production:.+?)\s*$", p20).group(1)
        for job in JOBS_MOTOR:
            b = [s for s in self.pasos(job) if str(s.get("uses", "")).startswith("docker/build-push-action")]
            self.assertEqual(len(b), 1, job)
            w = b[0]["with"]
            self.assertEqual(w["tags"], etiqueta, job)
            self.assertEqual((w["context"], w["pull"], w["load"]), (".", True, True), job)
            self.assertIn("arrancar", " ".join(s.get("run", "") for s in self.pasos(job)), job)

    def test_sin_setup_python_ni_pip_ni_motor_en_el_runner(self):
        for job in JOBS_MOTOR:
            for s in self.pasos(job):
                self.assertFalse(str(s.get("uses", "")).startswith("actions/setup-python"), (job, s))
                r = s.get("run", "")
                self.assertNotRegex(r, r"pip install", (job, s.get("name")))
                for linea in r.splitlines():
                    if MOTOR.search(linea):
                        self.assertIn("p80_en_imagen.sh ejecutar", linea, (job, s.get("name"), linea))

    def test_arrancar_antes_de_todo_paso_de_motor_y_parar_siempre(self):
        for job in JOBS_MOTOR:
            runs = [s.get("run", "") for s in self.pasos(job)]
            i_arr = next(i for i, r in enumerate(runs) if r.strip().endswith("p80_en_imagen.sh arrancar"))
            i_mot = [i for i, r in enumerate(runs) if "p80_en_imagen.sh ejecutar" in r]
            self.assertTrue(i_mot and all(i > i_arr for i in i_mot), job)
            ultimo = self.pasos(job)[-1]
            self.assertTrue(ultimo["run"].strip().endswith("p80_en_imagen.sh parar"), job)
            self.assertEqual(ultimo["if"], "always()", job)

    def test_el_job_plan_no_ejecuta_el_motor(self):
        for s in P80["jobs"]["plan"]["steps"]:
            for linea in s.get("run", "").splitlines():
                m = MOTOR.search(linea)
                self.assertIsNone(m, linea)

    def test_los_scripts_son_bash_valido_y_ejecutables(self):
        for f in ("p80_en_imagen.sh", "p80_cadenas.sh"):
            ruta = ROOT / "motor/herramientas" / f
            self.assertEqual(subprocess.run(["bash", "-n", str(ruta)]).returncode, 0, f)
        self.assertTrue((ROOT / "motor/herramientas" / "p80_en_imagen.sh").stat().st_mode & 0o111)

    def test_el_envoltorio_falla_cerrado_sin_sha_ni_orden(self):
        r = subprocess.run(["bash", "motor/herramientas/p80_en_imagen.sh", "parar"], cwd=ROOT, env={"PATH": "/usr/bin:/bin"},
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        r = subprocess.run(["bash", "motor/herramientas/p80_en_imagen.sh", "nada"], cwd=ROOT, env={"PATH": "/usr/bin:/bin", "GITHUB_SHA": SHA},
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)

    def _arrancar(self, coincide):
        """`arrancar` con `docker` y `aws` falsos: el sha256 de operacion/Dockerfile y operacion/requirements.lock de dentro coincide o no con el del árbol."""
        d = Path(tempfile.mkdtemp())
        (d / "docker").write_text(
            '#!/usr/bin/env bash\nif [[ "$*" == *sha256sum* ]]; then\n  f="${@: -1}"; f="${f#/app/}"\n'
            '  if [[ "$FAKE_COINCIDE" == 1 ]]; then sha256sum "$f"; else echo "0000  $f"; fi\nfi\nexit 0\n', encoding="utf-8")
        (d / "aws").write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
        for f in ("docker", "aws"):
            (d / f).chmod(0o755)
        env = {"PATH": f"{d}:/usr/bin:/bin", "GITHUB_SHA": SHA, "FAKE_COINCIDE": "1" if coincide else "0"}
        return subprocess.run(["bash", "motor/herramientas/p80_en_imagen.sh", "arrancar"], cwd=ROOT, env=env, capture_output=True, text=True)

    def test_arrancar_exige_que_la_imagen_sea_la_del_arbol(self):
        r = self._arrancar(coincide=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = self._arrancar(coincide=False)
        self.assertEqual(r.returncode, 4)
        self.assertIn("P80_IMAGEN_DISTINTA", r.stdout)

    def test_el_envoltorio_reenvia_solo_variables_definidas(self):
        """Con un `docker` falso que imprime sus argumentos: ejecutar usa el usuario del runner y reenvía solo lo definido."""
        d = Path(tempfile.mkdtemp())
        (d / "docker").write_text('#!/usr/bin/env bash\nprintf "%s\\n" "$@"\n', encoding="utf-8")
        (d / "docker").chmod(0o755)
        env = {"PATH": f"{d}:/usr/bin:/bin", "GITHUB_SHA": SHA, "T": "nac06"}
        r = subprocess.run(["bash", "motor/herramientas/p80_en_imagen.sh", "ejecutar", "python", "x.py"], cwd=ROOT, env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        args = r.stdout.split()
        self.assertIn("T", args)
        self.assertNotIn("AWS_ACCESS_KEY_ID", args)
        self.assertIn("--user", args)
        self.assertEqual(args[-3:], ["ddd-p80", "python", "x.py"])


class TablaYBarrido(unittest.TestCase):
    def barrido(self):
        fuera = []
        for f in sorted(WF.glob("*.yml")):
            d = yaml.safe_load(f.read_text(encoding="utf-8"))
            for job, v in (d.get("jobs") or {}).items():
                for s in v.get("steps") or []:
                    r = s.get("run", "")
                    if r and MOTOR.search(r) and "docker run" not in r and "p80_en_imagen.sh ejecutar" not in r:
                        fuera.append((f.name, s.get("name", "-"), job))
        return fuera

    def test_ningun_paso_de_p80_ejecuta_el_motor_fuera_de_la_imagen(self):
        self.assertEqual([x for x in self.barrido() if x[0] == "p80-verificacion-motor.yml"], [])

    def test_los_pasos_fuera_de_la_imagen_de_otros_workflows_estan_en_la_tabla(self):
        tabla = (ROOT / "archivo/docs/ESTUDIOS/T697_P80_IMAGEN/TABLA_MOTOR_FUERA_DE_IMAGEN.md").read_text(encoding="utf-8")
        for wf, paso, _job in self.barrido():
            self.assertIn((wf, paso), FUERA_CONOCIDOS, f"paso nuevo que ejecuta el motor fuera de la imagen: {wf} · {paso}")
            self.assertIn(paso.split(";")[0], tabla, paso)

    def test_la_tabla_lista_todos_los_pasos_de_motor_de_p80(self):
        tabla = (ROOT / "archivo/docs/ESTUDIOS/T697_P80_IMAGEN/TABLA_MOTOR_FUERA_DE_IMAGEN.md").read_text(encoding="utf-8")
        for job in JOBS_MOTOR:
            for s in P80["jobs"][job]["steps"]:
                if "p80_en_imagen.sh ejecutar" in s.get("run", ""):
                    self.assertIn(s["name"].split(" (")[0], tabla, s["name"])


if __name__ == "__main__":
    unittest.main()
