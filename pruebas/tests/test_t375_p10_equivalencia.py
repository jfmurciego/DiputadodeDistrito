# -*- coding: utf-8 -*-
"""T-375 (D-136 y D-151, paso 6): P10 Fuentes sustituye a `preparacion-fuentes.yml` y `preparacion-resultados-electorales.yml`.

PROYECTO: Diputado de Distrito · VERSIÓN: 2.0.5 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_t375_p10_equivalencia_v2.0.4_20261218.py
CAMBIOS 2.0.5 (M-A7-04, auditoría 18-12): P10 1.3.1 añade `timeout-minutes` a siete jobs; la copia congelada no lo lleva. `diferencias` lo ignora SOLO si el job viejo no lo tenía (cualquier otra diferencia sigue fallando).
CAMBIOS 2.0.4 (T-750, D-293): rutas de la mudanza de la raíz (cambio mecánico y de pruebas; sin cambio de comportamiento).
CAMBIOS 2.0.3: T-598b: P10 1.1.0 se deshace con `tests._t598b` antes que T-612 (los pasos de R2 vuelven a ser los de Actions).
CAMBIOS 2.0.2: T-712: tercera diferencia permitida de P12: el paso «Identificar adaptador» ya no manda a /dev/null la salida de sus resolvers y escribe su causa (`neutralizar_p12` la deshace).
CAMBIOS 2.0.1: T-591a-3c: la 00 y la Legislatura se borran; sus aserciones se retiran con gemelo o motivo (ver documentacion/registro).
La equivalencia se calcula contra COPIAS CONGELADAS (`pruebas/tests/fixtures/t375_workflows/`, con sha256; en CI no hay `archivo/legacy/`). Si falta una o cambia su huella el test
FALLA (no se salta). P10 lleva los jobs de P11 (`p11_*`) y P12 (`p12_*`); la «vista» de cada tipo (`pruebas/tests/generar_vistas_p10.py`) les devuelve la forma vieja y se compara
job a job, salvo las diferencias declaradas. Controles negativos al final.
"""
import copy
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from tests._t379_2b import deshacer as sin_2b
from tests._t612 import deshacer as sin_t612  # T-612: P10 1.0.10
from tests._t690 import deshacer as sin_t690_solo  # T-690: P10 1.0.11
from tests._t598b import deshacer as sin_t598b  # T-598b: P10 1.1.0, posterior a T-690: se deshace primero


def sin_t690(nombre, doc):
    return sin_t690_solo(nombre, sin_t598b(nombre, doc))
from tests._t379_2a import deshacer as sin_2a  # T-379 PR 2a: sin el entorno `registro`

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pruebas/tests"))
import generar_vistas_p10 as vistas  # noqa: E402

WF = ROOT / ".github" / "workflows"
FIX = ROOT / "pruebas/tests" / "fixtures" / "t375_workflows"
SHAS = {
    "preparacion-fuentes_1.4.14.yml": "24efd2641b878fc6298e9fc650c0c34250bc44d7b1ca6b36cd42c39728ae86f5",
    "preparacion-resultados-electorales_1.0.17.yml": "285b63e2092624ecbbf15e0d6e33d037be9284438e7f91b94c56215fafbcceeb",
}
# Diferencias de comandos permitidas dentro de los jobs (todo lo demás, idéntico paso a paso). Con la sangría que deja el YAML al leer `run: |`.
P11_VIEJO = '            [[ "$REUSE_INPUT" == false ]]'
P11_REGENERAR_NUEVO = '[[ "$REGENERAR_INPUT" == true ]] && reuse_enabled=false  # T-375: «regenerar aunque exista» del botón de P10\n'
P12_PREVIO_VIEJO = """[[ -n "$match" ]] || { echo "::error::Artefacto electoral registrado no disponible"; exit 44; }"""
P12_PREVIO_NUEVO_INICIO = "# T-375 (D-136, reutilizar automático): caducado o eliminado no contradice la identidad registrada: se prepara de nuevo.\n"
P12_IF_VIEJO = "${{ inputs.reutilizar_si_ya_preparada && needs.resolver.outputs.registered_run_id != '' }}"
P12_IF_NUEVO = "${{ (inputs.reutilizar_si_ya_preparada || (inputs.territorio != '' && !inputs.regenerar)) && needs.resolver.outputs.registered_run_id != '' }}"


def on(d):
    return d.get("on") or d.get(True)


def cargar(ruta):
    return sin_2b(Path(ruta).stem, sin_2a(Path(ruta).stem, sin_t612(Path(ruta).stem, sin_t690(Path(ruta).stem, yaml.safe_load(Path(ruta).read_text(encoding="utf-8"))))))  # T-612: sin el aviso de registro fallido  # T-379 2b: sin la entrada `campana` ni `contents: read`


def viejo(nombre):
    p = FIX / nombre
    if not p.is_file():
        raise AssertionError(f"falta la copia congelada {nombre}")
    if hashlib.sha256(p.read_bytes()).hexdigest() != SHAS[nombre]:
        raise AssertionError(f"la copia congelada {nombre} cambió de huella")
    return cargar(p)


def vista(tipo, texto=None):
    return sin_2b("vista", sin_2a("vista", sin_t612("vista", sin_t690("vista", yaml.safe_load(vistas.vista(tipo, texto))))))  # T-379 2b


def paso(job, id_=None, nombre=None):
    return next(s for s in job["steps"] if (id_ and s.get("id") == id_) or (nombre and s.get("name") == nombre))


def neutralizar_p11(w):
    """Quita de la vista de P11 la única diferencia permitida (env REGENERAR_INPUT y su línea)."""
    w = copy.deepcopy(w)
    s = paso(w["jobs"]["resolver"], id_="resolve")
    assert "REGENERAR_INPUT" in s["env"] and P11_REGENERAR_NUEVO in s["run"]
    del s["env"]["REGENERAR_INPUT"]
    s["run"] = re.sub(r'(?m)^ *\[\[ "\$REGENERAR_INPUT" == true \]\].*\n', "", s["run"], count=1)
    return w


def neutralizar_p12(w):
    """Quita de la vista de P12 las dos diferencias permitidas (`if` del paso previous y su rama de caducado)."""
    w = copy.deepcopy(w)
    s = paso(w["jobs"]["electorales"], id_="previous")
    assert s["if"] == P12_IF_NUEVO, s["if"]
    s["if"] = P12_IF_VIEJO
    run = s["run"]
    i = run.index(P12_PREVIO_NUEVO_INICIO)
    j = run.index("exit 0; }", i) + len("exit 0; }")
    s["run"] = run[:i] + P12_PREVIO_VIEJO + run[j:]
    m = paso(w["jobs"]["electorales"], id_="mode")  # T-712
    r = re.sub(r'(?m)^( *)echo "::error::P12 sin adaptador: [^\n]*?"; exit ', r"\1exit ", m["run"])
    r = re.sub(r'(?m)^ *echo "::error::P12 sin adaptador: [^\n]*\n *\{ echo "### Preparación electoral[^\n]*\n( *)exit ', r"\1exit ", r)
    r = re.sub(r"(--output \.ddd-(?:special-acquisition|infoelectoral-contract|minsait-contract)\.json)\n", r"\1 >/dev/null\n", r)
    m["run"] = r
    return w


def sin_timeout_nuevo(viejo, nuevo):
    """M-A7-04 (auditoría 18-12): `timeout-minutes` es lo único que P10 1.3.1 añade a jobs de la copia congelada; se ignora solo
    si el job viejo no lo tenía (si lo tenía, tiene que coincidir)."""
    if isinstance(nuevo, dict) and "timeout-minutes" not in viejo:
        return {k: v for k, v in nuevo.items() if k != "timeout-minutes"}
    return nuevo


def diferencias(a, b):
    """Diferencias NO permitidas entre los jobs de la vista `b` y el workflow viejo `a` (vacía = equivalente)."""
    d = []
    if set(a["jobs"]) != set(b["jobs"]):
        d.append("conjunto de jobs")
    for k, j in a["jobs"].items():
        if sin_timeout_nuevo(j, b["jobs"].get(k)) != j:
            d.append(f"job {k}")
    if a["permissions"] != b["permissions"]:
        d.append("permisos")
    return d


def regenerar_linea_p11(w):
    """P11 viejo: el resolver tenía `reuse_enabled=true` y `persist_requested=true` seguidos (sin línea de regenerar)."""
    return w


class P11(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = viejo("preparacion-fuentes_1.4.14.yml")
        cls.b = vista("p11")

    def test_jobs_comandos_permisos_identicos(self):
        self.assertEqual(diferencias(self.a, neutralizar_p11(self.b)), [])

    def test_los_cinco_jobs_y_su_registro(self):
        self.assertEqual(list(self.b["jobs"]), ["resolver", "territoriales", "registrar", "generation_pending", "resultado"])
        reg = self.b["jobs"]["registrar"]
        self.assertEqual(reg["concurrency"], {"group": "ddd-catalog-promotion", "cancel-in-progress": False, "queue": "max"})
        for j in ("registrar", "generation_pending"):
            self.assertTrue(any(s.get("name") == "Credencial de registro" for s in self.b["jobs"][j]["steps"]), j)

    def test_regenerar_con_edicion_vacia(self):
        run = paso(self.b["jobs"]["resolver"], id_="resolve")["run"]
        self.assertIn('[[ "$REGENERAR_INPUT" == true ]] && reuse_enabled=false', run)
        self.assertEqual(paso(self.b["jobs"]["resolver"], id_="resolve")["env"]["REGENERAR_INPUT"], "${{ inputs.regenerar }}")


class P12(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = viejo("preparacion-resultados-electorales_1.0.17.yml")
        cls.b = vista("p12")

    def test_jobs_comandos_permisos_identicos(self):
        self.assertEqual(diferencias(self.a, neutralizar_p12(self.b)), [])
        self.assertEqual(self.a["env"], self.b["env"])

    def test_los_cuatro_jobs_y_su_registro(self):
        self.assertEqual(list(self.b["jobs"]), ["resolver", "electorales", "registrar", "resultado"])
        reg = self.b["jobs"]["registrar"]
        self.assertEqual(reg["concurrency"], {"group": "ddd-catalog-promotion", "cancel-in-progress": False, "queue": "max"})
        self.assertTrue(any(s.get("name") == "Credencial de registro" for s in reg["steps"]))
        self.assertEqual(reg["if"], self.a["jobs"]["registrar"]["if"])

    def test_caducado_se_regenera_pero_el_digest_distinto_falla(self):
        run = paso(self.b["jobs"]["electorales"], id_="previous")["run"]
        self.assertNotIn("exit 44", run)
        self.assertIn("exit 0; }", run)
        self.assertIn("Digest de artefacto electoral no coincide con el registro.", run)


class P10(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p10 = cargar(WF / "p10-fuentes.yml")
        cls.a11 = viejo("preparacion-fuentes_1.4.14.yml")
        cls.a12 = viejo("preparacion-resultados-electorales_1.0.17.yml")

    def test_boton_y_opciones(self):
        self.assertEqual(self.p10["name"], "P10 Fuentes")
        d = on(self.p10)["workflow_dispatch"]["inputs"]
        self.assertEqual(list(d), ["tipo", "territorio", "eleccion", "regenerar"])
        self.assertEqual(d["tipo"]["options"], ["P11 territoriales", "P12 electorales"])
        self.assertEqual(d["eleccion"]["options"], ["vigente", "ensayo 2026-11-29"])
        self.assertEqual(d["eleccion"]["default"], "vigente")
        self.assertIs(d["regenerar"]["default"], False)
        self.assertEqual(d["regenerar"]["type"], "boolean")

    def test_salidas_union_de_las_dos(self):
        out = on(self.p10)["workflow_call"]["outputs"]
        self.assertEqual(set(out), set(on(self.a11)["workflow_call"]["outputs"]) | set(on(self.a12)["workflow_call"]["outputs"]))
        for k, o in out.items():
            self.assertRegex(o["value"], r"jobs\.p1[12]_", k)

    def test_entradas_de_llamada_cubren_las_de_los_dos_viejos(self):
        i = on(self.p10)["workflow_call"]["inputs"]
        for viejo_wf in (self.a11, self.a12):
            for k, v in on(viejo_wf)["workflow_call"]["inputs"].items():
                self.assertIn(k, i)
                if v.get("type") == "boolean":
                    self.assertEqual(i[k], v, k)
        self.assertEqual(i["tipo"], {"required": True, "type": "string"})

    def test_permisos_env_y_job_de_entrada_sin_permisos(self):
        self.assertEqual(self.p10["permissions"], self.a11["permissions"])
        self.assertEqual(self.p10["permissions"], self.a12["permissions"])
        self.assertEqual(self.p10["env"], self.a12["env"])
        self.assertEqual(self.p10["jobs"]["entrada"]["permissions"], {})

    def test_concurrencia_real_del_workflow(self):
        c = self.p10["concurrency"]
        self.assertFalse(c["cancel-in-progress"])
        self.assertEqual(c["queue"], "max")
        g = c["group"]
        # P12: ddd-electoral-prod-<territorio>; P11: ddd-territorial-prod-<territorio>-<edición> (como los workflows viejos y P30).
        self.assertIn("format('ddd-electoral-prod-{0}', inputs.territory_id || inputs.territorio)", g)
        self.assertIn("format('ddd-territorial-prod-{0}-{1}', inputs.territory_id || inputs.territorio, inputs.data_edition || '2025')", g)
        self.assertEqual(self.a11["concurrency"]["group"], "ddd-territorial-prod-${{ inputs.territory_id }}-${{ inputs.data_edition || 'vigente' }}")
        self.assertEqual(self.a12["concurrency"]["group"], "ddd-electoral-prod-${{ inputs.territory_id }}")
        self.assertEqual(self.a11["concurrency"]["queue"], "max")

    def test_grupo_de_p11_coincide_con_p30_con_edicion_vacia(self):
        # T-377: el grupo del motor de P20 va por job (`ddd-territorial-prod-<id del contrato>-<edición>`); ver pruebas/tests/test_t377_p20_equivalencia.py (GruposCruzados).
        p30 = next(j["concurrency"]["group"] for j in cargar(WF / "p20-distritos.yml")["jobs"].values() if "concurrency" in j)
        # Con la edición vacía el botón usa 2025; P30 usa la edición (2025): mismo sufijo.
        self.assertIn("data_edition", p30)
        self.assertIn("'2025'", self.p10["concurrency"]["group"])

    def test_p12_desde_el_boton_usa_la_edicion_fija(self):
        env = paso(self.p10["jobs"]["p12_resolver"], id_="resolve")["env"]
        self.assertEqual(env["EDITION"], "${{ inputs.data_edition || '2025' }}")
        self.assertEqual(env["TERRITORY"], "${{ (inputs.territory_id || inputs.territorio) }}")

    @staticmethod
    def evaluar_grupo(expresion, **entradas):
        """Evalúa la expresión REAL de `concurrency.group` de p10-fuentes.yml (subconjunto: contains, format, &&, ||, inputs.X)."""
        class Entradas(dict):
            def __getattr__(self, k):
                return self.get(k) or ""

        cuerpo = re.fullmatch(r"\$\{\{\s*(.*?)\s*\}\}", expresion.strip(), re.S).group(1)
        py = re.sub(r"inputs\.(\w+)", r"inputs.\1", cuerpo)
        py = py.replace("&&", " and ").replace("||", " or ")
        py = re.sub(r"contains\(", "contiene(", py)
        resultado = eval(py, {"__builtins__": {}}, {
            "inputs": Entradas(entradas),
            "contiene": lambda a, b: b in a,
            "format": lambda f, *a: re.sub(r"\{(\d)\}", lambda m: str(a[int(m.group(1))]), f),
        })
        return resultado

    def test_codigo_y_nombre_dan_el_mismo_grupo_y_territorios_distintos_no(self):
        """La concurrencia REAL de P10 usa el id canónico: botón (código) y 00/Legislatura (`territory_id` canónico) dan el mismo grupo."""
        sys.path.insert(0, str(ROOT))
        from herramientas.catalogo_preparacion import lookup

        expr = self.p10["concurrency"]["group"]

        def boton(tipo, codigo):
            return self.evaluar_grupo(expr, tipo=tipo, territorio=codigo)

        def llamada(tipo, valor_que_pasa_la_00, edicion="2025"):
            return self.evaluar_grupo(expr, tipo=tipo, territory_id=valor_que_pasa_la_00, data_edition=edicion)

        for codigo, nombre in (("aut12", "Galicia"), ("nac28", "Congreso Madrid"), ("aut01", "Andalucía")):
            canonico = lookup(nombre, "2025")["territory_id"]
            self.assertEqual(canonico, codigo)
            # La 00 y «Legislatura» pasan `territory_id` (el canónico), no el nombre.
            self.assertEqual(boton("P12 electorales", codigo), llamada("electorales", canonico), codigo)
            self.assertEqual(boton("P11 territoriales", codigo), llamada("territoriales", canonico), codigo)  # botón con edición vacía = 2025
        self.assertEqual(boton("P12 electorales", "aut12"), "ddd-electoral-prod-aut12")
        self.assertEqual(boton("P11 territoriales", "aut12"), "ddd-territorial-prod-aut12-2025")
        # Control negativo: territorios distintos o tipos distintos → grupos distintos; pasar el NOMBRE no excluye (por eso la 00 pasa el id).
        self.assertNotEqual(boton("P12 electorales", "aut12"), boton("P12 electorales", "aut01"))
        self.assertNotEqual(boton("P12 electorales", "aut12"), boton("P11 territoriales", "aut12"))
        self.assertNotEqual(boton("P12 electorales", "aut12"), llamada("electorales", "Galicia"))
        # Los callers de P10 pasan el id canónico.
        # T-591a-3c: la 00 y la Legislatura se retiraron; el caller de P10 es la cadena de la P00.
        w = cargar(WF / "p00-cadena.yml")
        for job in ("p11", "p12"):
            self.assertEqual(w["jobs"][job]["with"]["territory_id"], "${{ needs.plan.outputs.territory_id }}", job)
        self.assertIn("territory_id", w["jobs"]["plan"]["outputs"])

    def test_gating_por_tipo_y_entrada(self):
        j = self.p10["jobs"]
        self.assertEqual(j["p11_resolver"]["needs"], "entrada")
        self.assertEqual(j["p12_resolver"]["needs"], "entrada")
        self.assertEqual(j["p11_resolver"]["if"], "${{ contains(inputs.tipo, 'territoriales') }}")
        self.assertEqual(j["p12_resolver"]["if"], "${{ contains(inputs.tipo, 'electorales') }}")
        for k in ("p11_resultado", "p12_resultado"):
            self.assertIn("!= 'skipped'", j[k]["if"])
        self.assertFalse("territoriales" in "electorales" or "electorales" in "territoriales")  # `contains` no se pisa

    def test_los_callers_pasan_tipo_y_entradas_validas(self):
        entradas = on(self.p10)["workflow_call"]["inputs"]
        for fichero, jobs in (("p00-cadena.yml", {"p11": "territoriales", "p12": "electorales"}),):  # T-591a-3c: antes la 00 y la Legislatura
            w = cargar(WF / fichero)
            for job, tipo in jobs.items():
                j = w["jobs"][job]
                self.assertEqual(j["uses"], "./.github/workflows/p10-fuentes.yml", (fichero, job))
                self.assertEqual(j["with"]["tipo"], tipo)
                pasa = set(j["with"]) - {"campana"}  # T-591a-3c: `campana` es la entrada oculta de T-379 2b (aquí, P10 sin ella)
                self.assertTrue(pasa <= set(entradas), (fichero, job, pasa - set(entradas)))
                for k, v in entradas.items():
                    if v.get("required"):
                        self.assertIn(k, j["with"])

    def test_ningun_workflow_cita_los_ficheros_borrados_ni_hay_reutilizables_internos(self):
        for p in WF.glob("*.yml"):
            t = p.read_text(encoding="utf-8")
            t = "\n".join(l for l in t.splitlines() if not l.lstrip().startswith("#"))
            for n in ("preparacion-fuentes.yml", "preparacion-resultados-electorales.yml", "_p11-territoriales.yml", "_p12-electorales.yml"):
                self.assertNotIn(n, t, (p.name, n))
        for n in ("preparacion-fuentes.yml", "preparacion-resultados-electorales.yml", "_p11-territoriales.yml", "_p12-electorales.yml"):
            self.assertFalse((WF / n).exists(), n)  # D-151: sin reutilizables ni matriz
        self.assertFalse(any("strategy" in j or "uses" in j for j in self.p10["jobs"].values()))

    def test_vistas_en_sincronia_con_p10(self):
        r = subprocess.run([sys.executable, str(ROOT / "pruebas/tests" / "generar_vistas_p10.py"), "--comprobar"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_sin_claves_duplicadas(self):
        class Estricto(yaml.SafeLoader):
            pass

        def construir(loader, node, deep=False):
            claves = [loader.construct_object(k, deep=deep) for k, _ in node.value]
            dup = {k for k in claves if claves.count(k) > 1}
            if dup:
                raise AssertionError(f"claves duplicadas {dup}")
            return yaml.SafeLoader.construct_mapping(loader, node, deep)

        Estricto.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, construir)
        yaml.load((WF / "p10-fuentes.yml").read_text(encoding="utf-8"), Loader=Estricto)


class EntradaBajoBash(unittest.TestCase):
    """El paso «Comprobar tipo, territorio y elección» ejecutado de verdad bajo `bash -eo pipefail`."""

    @classmethod
    def setUpClass(cls):
        cls.script = paso(cargar(WF / "p10-fuentes.yml")["jobs"]["entrada"], nombre="Comprobar tipo, territorio y elección")["run"]

    def ejecutar(self, **env):
        base = {"TIPO": "", "TERRITORIO": "", "TERRITORIO_LLAMADA": "", "ELECCION": ""}
        base.update(env)
        with tempfile.TemporaryDirectory() as t:
            e = {**os.environ, **base, "GITHUB_STEP_SUMMARY": str(Path(t) / "s")}
            return subprocess.run(["bash", "-eo", "pipefail", "-c", self.script], env=e, capture_output=True, text=True)

    def test_validas(self):
        for c in (dict(TIPO="P11 territoriales", TERRITORIO="aut13", ELECCION="vigente"),
                  dict(TIPO="P12 electorales", TERRITORIO="nac28", ELECCION="ensayo 2026-11-29"),
                  dict(TIPO="P12 electorales", TERRITORIO="nac22_h2019_11", ELECCION="vigente"),
                  dict(TIPO="territoriales", TERRITORIO_LLAMADA="Galicia"),
                  dict(TIPO="electorales", TERRITORIO_LLAMADA="aut11", ELECCION="")):
            r = self.ejecutar(**c)
            self.assertEqual(r.returncode, 0, (c, r.stderr))

    def test_fallos_cerrados_con_error(self):
        for c in (dict(TIPO="otro", TERRITORIO="aut01"),
                  dict(TIPO="P11 territoriales", TERRITORIO="aut01", ELECCION="ensayo 2026-11-29"),
                  dict(TIPO="P12 electorales", TERRITORIO="aut01", ELECCION="2030-01"),
                  dict(TIPO="P11 territoriales", TERRITORIO=""),
                  dict(TIPO="P11 territoriales", TERRITORIO="aut13,nac28"),
                  dict(TIPO="P11 territoriales", TERRITORIO="Andalucía"),
                  dict(TIPO="P11 territoriales", TERRITORIO="aut01;rm")):
            r = self.ejecutar(**c)
            self.assertNotEqual(r.returncode, 0, c)
            self.assertIn("::error::", r.stdout + r.stderr, c)


class ControlesNegativos(unittest.TestCase):
    def test_se_detectan_cambios_de_permisos_comandos_concurrencia_y_jobs(self):
        a = viejo("preparacion-fuentes_1.4.14.yml")
        b = neutralizar_p11(vista("p11"))
        self.assertEqual(diferencias(a, b), [])
        x = copy.deepcopy(b)
        x["permissions"] = {"contents": "read"}
        self.assertIn("permisos", diferencias(a, x))
        x = copy.deepcopy(b)
        paso(x["jobs"]["registrar"], nombre="Registrar preparación territorial")["run"] += "\necho extra"
        self.assertIn("job registrar", diferencias(a, x))
        x = copy.deepcopy(b)
        x["jobs"]["registrar"]["concurrency"]["group"] = "otro"
        self.assertIn("job registrar", diferencias(a, x))
        x = copy.deepcopy(b)
        del x["jobs"]["resultado"]
        self.assertIn("conjunto de jobs", diferencias(a, x))

    def test_p12_y_huella_de_las_copias(self):
        a = viejo("preparacion-resultados-electorales_1.0.17.yml")
        b = neutralizar_p12(vista("p12"))
        self.assertEqual(diferencias(a, b), [])
        x = copy.deepcopy(b)
        paso(x["jobs"]["registrar"], nombre="Registrar preparación electoral")["run"] = "true"
        self.assertIn("job registrar", diferencias(a, x))
        global SHAS
        original = dict(SHAS)
        try:
            SHAS["preparacion-fuentes_1.4.14.yml"] = "0" * 64
            with self.assertRaises(AssertionError):
                viejo("preparacion-fuentes_1.4.14.yml")
        finally:
            SHAS = original

    def test_una_vista_desincronizada_se_detecta(self):
        texto = (WF / "p10-fuentes.yml").read_text(encoding="utf-8")
        self.assertNotEqual(vistas.vista("p11", texto), vistas.vista("p11", texto.replace("Registrar preparación territorial", "Registrar otra cosa", 1)))


class Herramientas(unittest.TestCase):
    def test_help_rc0(self):
        for n in ("clave_eleccion", "descargar_artefacto", "generar_provincias_congreso", "generar_provincias_congreso_350"):
            r = subprocess.run([sys.executable, "-m", f"herramientas.{n}", "--help"], capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(r.returncode, 0, (n, r.stderr[-300:]))

    def test_clave_eleccion_lanza_p10(self):
        sys.path.insert(0, str(ROOT))
        from herramientas import clave_eleccion as ce
        self.assertEqual(ce.PHASES["electoral"], ("p10-fuentes.yml", "territorio", {"tipo": "P12 electorales"}))
        p = ce.plan("ES-AUT-20260208", "electoral", ce.load_units(ROOT), inputs={"reutilizar_si_ya_preparada": "false"})
        self.assertTrue(p["count"] >= 1)
        d = p["dispatches"][0]
        self.assertEqual(d["workflow"], "p10-fuentes.yml")
        self.assertEqual(d["inputs"]["territorio"], d["territory_id"])
        self.assertEqual(d["inputs"]["regenerar"], "true")
        self.assertEqual(d["inputs"]["tipo"], "P12 electorales")
        for k in ("data_edition", "reutilizar_si_ya_preparada", "territorios"):
            self.assertNotIn(k, d["inputs"])
        self.assertTrue(re.fullmatch(r"(nac|aut)\d{2}", d["inputs"]["territorio"]), d["inputs"]["territorio"])

    def test_los_generadores_ya_no_escriben_en_p10(self):
        for n in ("generar_provincias_congreso", "generar_provincias_congreso_350"):
            t = (ROOT / "motor/herramientas" / f"{n}.py").read_text(encoding="utf-8")
            bloque = t[t.index("WORKFLOWS = ("):t.index(")", t.index("WORKFLOWS = ("))]
            self.assertNotIn("preparacion-fuentes.yml", bloque)
            self.assertNotIn("preparacion-resultados-electorales.yml", bloque)


if __name__ == "__main__":
    unittest.main()
