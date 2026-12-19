# -*- coding: utf-8 -*-
"""Mudanza del repositorio (T-750, D-293): no queda ninguna ruta vieja y la herramienta es idempotente.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.6
NOMBRE DE VERSIÓN: Prueba de la mudanza
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: 1.0.6 (auditoría M-A9GOB-01): la raíz admite `SECURITY.md` además de `CLAUDE.md` y `README.md` (GitHub solo reconoce la política de
  seguridad en la raíz, `docs/` o `.github/`, y `.github/` es ruta protegida). Es la única aserción que cambia; el resto, idéntico.
  1.0.5 (T-762 4/4): la comprobación de que `procedimiento.sh` no es mecánico era de la base de T-754; con la base de cada
  PR de T-762 (regenerada contra main) ese fichero puede ser pura reescritura: se retira.
  1.0.4 (T-762 2/4): visor/v2 vive en web/visor/v2: el filtro de productos públicos de P90 debe verlo ahí.
  1.0.3 (T-762, D-293 fase 3): la base de una mudanza posterior a T-754 fija las huellas con su ruta en motor/ (con
  su ruta `motor/…`); pruebas de `ajuste_raiz` (solo lo que llega a la raíz desde el propio fichero, nunca
  dentro de una cadena ni `x.__file__`) y de los sha256 refijados de las copias de workflows como reescritura mecánica.
  1.0.2 (T-750b): test ligero de huellas contra la rama destino (solo con `.git`, `origin/main` y un diff que toque el mapa o la base) y texto de la excepción sin prometer una
  guarda de máquina que no existe.
  1.0.1: la excepción R015 no es un candado (un fichero de la lista cambiado después deja de estar exento y lo juzga la regla normal) y el control de huellas contra
  un sha fijo pasa a `mudanza.py huellas --ref` (el test conserva su control negativo).
  1.0.0: fichero nuevo.
MOTIVO: la mudanza de la raíz (herramientas/mudanza.py) debe fallar si algún fichero conserva una ruta vieja.
ANTERIOR: archivo/legacy/tests/test_mudanza_v1.0.5_20261218.py
ANTERIOR (1.0.5): archivo/legacy/tests/test_mudanza_v1.0.4_20261208.py
ANTERIOR (1.0.4): archivo/legacy/tests/test_mudanza_v1.0.3_20261208.py
ANTERIOR (1.0.3): archivo/legacy/tests/test_mudanza_v1.0.2_20261208.py
ANTERIOR (1.0.2): archivo/legacy/tests/test_mudanza_v1.0.1_20261207.py
"""
import importlib.util
import json
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("mudanza", RAIZ / "motor" / "herramientas" / "mudanza.py")
mudanza = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mudanza)


class Mudanza(unittest.TestCase):
    def test_origenes_ya_no_existen(self):
        mapa = mudanza.cargar_mapa()
        for e in mapa["mover"]:
            if "*" in e["origen"]:
                self.assertEqual([p.name for p in RAIZ.glob(e["origen"])], [], e["origen"])
            else:
                quedan = [p for p in (RAIZ / e["origen"]).rglob("*") if p.is_file() and not mudanza._coincide(p.relative_to(RAIZ).as_posix(), mapa.get("no_mover", []))] \
                    if (RAIZ / e["origen"]).is_dir() else ([RAIZ / e["origen"]] if (RAIZ / e["origen"]).exists() else [])
                self.assertEqual(quedan, [], f"sigue en la raíz: {e['origen']}")
            self.assertTrue((RAIZ / e["destino"]).exists() or e["destino"].endswith("/"), e["destino"])

    def test_no_queda_ruta_vieja(self):
        self.assertEqual(mudanza.rutas_viejas(), [])

    def test_reescritura(self):
        mapa = mudanza.cargar_mapa()
        orig = {"visor": "web/visor", "Dockerfile": "operacion/Dockerfile"}
        casos = {
            "python visor/x.py": "python web/visor/x.py",
            "ROOT / \"visor\" / \"a\"": "ROOT / \"web/visor\" / \"a\"",
            "docs/ESTUDIOS/visor/x": "docs/ESTUDIOS/visor/x",  # subcarpeta de otra: no se toca
            "el visor muestra": "el visor muestra",  # prosa
            "web/visor/x": "web/visor/x",  # idempotente
            "docker build -f Dockerfile .": "docker build -f operacion/Dockerfile .",
            'rel="dashboard/"': 'rel="dashboard/"',  # URL del sitio publicado (p40: se concatena a PAGE_URL)
            '<a href="dashboard/">': '<a href="dashboard/">',
            'fetch("/visor/x.json")': 'fetch("/visor/x.json")',  # URL absoluta del sitio
            "https://x.invalid/visor/v4/": "https://x.invalid/visor/v4/",
            "ruta marcada visor/" + "v4/app.js  # mudanza:sitio": "ruta marcada visor/" + "v4/app.js  # mudanza:sitio",
        }
        for entrada, esperado in casos.items():
            self.assertEqual(mudanza.reescribir(entrada, "x.py", mapa, orig)[0], esperado)

    def test_los_scripts_de_estudio_conservan_su_carpeta_de_resultados_y_su_profundidad(self):
        """T-750b2: `resultados/` junto a un script archivado es la carpeta del estudio (no `datos/resultados` de la raíz), y un script
        que sube a la raíz con `parents[k]` sube una carpeta más desde `archivo/docs/`."""
        import re
        malos = []
        for p in sorted((RAIZ / "archivo/docs").rglob("*.py")):
            for n, l in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if "datos/resultados" in l and re.search(r"HERE|AQUI|OUT|__file__|\.parent", l):
                    malos.append(f"{p.relative_to(RAIZ)}:{n}")
        self.assertEqual(malos, [])
        mapa = mudanza.cargar_mapa()
        self.assertIn("resultados", mapa["nombres_no_en"])
        self.assertEqual(mudanza.ajuste_profundidad('R = Path(__file__).resolve().parents[3]\n', "docs/AUDITORIAS/X/s.py", "archivo/docs/AUDITORIAS/X/s.py"),
                         'R = Path(__file__).resolve().parents[4]\n')
        orig = {"resultados": "datos/resultados", "dashboard": "web/dashboard"}
        txt = "HERE / 'resultados' / 'a.json'\n"
        self.assertEqual(mudanza.reescribir(txt, "archivo/docs/ESTUDIOS/T1/s.py", mapa, orig)[0], txt)

    def test_ajuste_raiz_solo_lo_que_llega_a_la_raiz(self):
        """T-762: `tests/` → `pruebas/tests/` sube una carpeta solo donde el fichero llega a la raíz desde sí mismo."""
        t = ('ROOT = Path(__file__).resolve().parents[1]\n'
             'A = Path(__file__).resolve().parent.parent / "x"\n'
             'B = Path(__file__).parent / "fixtures"\n'
             'C = WF.parents[1] / "legacy"\n'
             'D = Path(esp.__file__).resolve().parents[2]\n'
             'E = "R = Path(__file__).resolve().parents[3]"\n'
             'const F = require("../web/x.js"), G = path.join(__dirname, "../web");\n')
        e = ('ROOT = Path(__file__).resolve().parents[2]\n'
             'A = Path(__file__).resolve().parent.parent.parent / "x"\n'
             'B = Path(__file__).parent / "fixtures"\n'
             'C = WF.parents[1] / "legacy"\n'
             'D = Path(esp.__file__).resolve().parents[2]\n'
             'E = "R = Path(__file__).resolve().parents[3]"\n'
             'const F = require("../../web/x.js"), G = path.join(__dirname, "../../web");\n')
        self.assertEqual(mudanza.ajuste_raiz(t, 1), e)
        self.assertEqual(mudanza.ajuste_raiz(t, 0), t)

    def test_el_sitio_publicado_conserva_sus_urls(self):
        p40 = (RAIZ / ".github/workflows/p40-publicacion.yml").read_text(encoding="utf-8")
        self.assertIn('rel="dashboard/"', p40)
        self.assertNotIn('rel="web/', p40)
        self.assertIn("/tmp/site-candidate/dashboard/", p40)
        self.assertNotIn("/tmp/site-candidate/web/", p40)

    def test_la_excepcion_de_gobernanza_solo_cubre_lo_mecanico(self):
        """R015 acotada (T-750): un fichero que sigue registrado con su sha256 es EXACTAMENTE lo que `mudanza.py` reproduce desde su versión base (con `.git`
        y el commit base se recalcula) y ninguno es un cambio no mecánico declarado. La excepción NO es un candado: un fichero cambiado o borrado después
        deja de estar exento y pasa a la regla normal (VERSIÓN + `legacy/`), que hace cumplir la revisión: ningún test la comprueba fichero a fichero. Los de `no_mecanicos` siguen esa regla normal."""
        mapa = mudanza.cargar_mapa()
        self.assertEqual(mudanza.comprobar_lista(), [])
        lista = (RAIZ / "motor/herramientas/mudanza_ficheros_reescritos.txt").read_text(encoding="utf-8").split()
        self.assertEqual(lista, sorted(set(lista)))
        self.assertEqual(sorted(set(lista) & set(mapa["no_mecanicos"])), [])

    def test_control_negativo_de_la_excepcion(self):
        """Un eximido con un cambio no mecánico, o cambiado después, hace fallar; lo mecánico pasa."""
        import hashlib
        import tempfile
        mapa = mudanza.cargar_mapa()
        orig = {"visor": "web/visor"}
        viejo = "python visor/" + "v4/x.py\n"
        mecanico = mudanza.reproduce(viejo, "a.sh", "a.sh", mapa, orig)
        self.assertEqual(mecanico, "python " + "web/visor" + "/v4/x.py\n")
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            (raiz / "a.sh").write_text(mecanico, encoding="utf-8")
            base = raiz / "base.json"
            lista = raiz / "lista.txt"
            lista.write_text("a.sh\n", encoding="utf-8")
            sha = hashlib.sha256(mecanico.encode()).hexdigest()
            base.write_text(json.dumps({"commit_base": "0" * 40, "ficheros": {"a.sh": {"origen": "a.sh", "sha256": sha}}}), encoding="utf-8")
            self.assertEqual(mudanza.comprobar_lista(raiz, lista, base, mapa), [])
            (raiz / "a.sh").write_text(mecanico + "echo cambiado despues\n", encoding="utf-8")  # cambiado después: deja de estar exento, no es fallo de este test
            self.assertEqual(mudanza.comprobar_lista(raiz, lista, base, mapa), [])
            (raiz / "a.sh").unlink()  # borrado después (p. ej. una PR posterior): tampoco
            self.assertEqual(mudanza.comprobar_lista(raiz, lista, base, mapa), [])
            (raiz / "b.sh").write_text("nuevo\n", encoding="utf-8")  # fichero añadido a la lista sin registrar su base
            lista.write_text("a.sh\nb.sh\n", encoding="utf-8")
            self.assertTrue(any("no coinciden" in f for f in mudanza.comprobar_lista(raiz, lista, base, mapa)))

    def test_control_negativo_recalculando_contra_el_commit_base(self):
        """Rama «con .git y commit base»: un eximido cuyo cambio NO es solo de rutas falla aunque su sha256 esté registrado."""
        import hashlib
        import shutil
        import subprocess
        import tempfile
        if not shutil.which("git"):
            self.skipTest("sin git")  # skip declarado: sin el binario no se puede montar el repositorio de prueba
        mapa = mudanza.cargar_mapa()
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            git = lambda *a: subprocess.check_output(["git", "-c", "user.email=t@t.invalid", "-c", "user.name=t", *a], cwd=raiz, text=True).strip()
            git("init", "-q")
            (raiz / "a.sh").write_text("python visor/" + "v4/x.py\n", encoding="utf-8")
            git("add", "a.sh")
            git("commit", "-qm", "base")
            commit = git("rev-parse", "HEAD")
            lista = raiz / "lista.txt"
            base = raiz / "base.json"
            lista.write_text("a.sh\n", encoding="utf-8")

            def registrar():
                sha = hashlib.sha256((raiz / "a.sh").read_bytes()).hexdigest()
                base.write_text(json.dumps({"commit_base": commit, "ficheros": {"a.sh": {"origen": "a.sh", "sha256": sha}}}), encoding="utf-8")

            (raiz / "a.sh").write_text("python " + "web/visor" + "/v4/x.py\n", encoding="utf-8")  # solo rutas
            registrar()
            self.assertEqual(mudanza.comprobar_lista(raiz, lista, base, mapa), [])
            (raiz / "a.sh").write_text("python web/visor" + "/v4/x.py\necho no mecanico\n", encoding="utf-8")  # cambio real, sha registrado
            registrar()
            fallos = mudanza.comprobar_lista(raiz, lista, base, mapa)
            self.assertTrue(any("no es solo reescritura" in f for f in fallos), fallos)

    def test_la_base_fija_las_huellas(self):
        """D-293 fase 1: la base fija las huellas (M04, M05, motor2, N08, `ddd_core`, `modulos`, `ddd_motor2`, `ddd_ensemble`, paquete Deslinde);
        `mudanza.py base` se niega a generarla si la mudanza cambia alguna y `mudanza.py huellas --ref` compara el árbol con la rama destino."""
        base = json.loads((RAIZ / "motor/herramientas/mudanza_base.json").read_text(encoding="utf-8"))
        for esperado in ("modulos/05_optimizar_distritos.py", "ddd_core/config.py", "paquetes/deslinde/src/deslinde/formacion.py",
                         "configuracion/m04_engine.json", "herramientas/huella_checkpoint_motor.py"):
            self.assertIn("motor/" + esperado, base["huellas"])  # T-762: la base posterior a T-754 fija las huellas en motor/
        # El sha fijo NO se exige sobre el árbol vivo (bloquearía todo cambio legítimo posterior del motor, T-754/fase 2): la PR de mudanza ejecuta
        # `python herramientas/mudanza.py huellas --ref origin/main`, que compara el árbol con la rama destino.

    def test_las_huellas_contra_la_rama_destino_si_la_pr_toca_el_mapa_o_la_base(self):
        """Guarda automática para la mudanza (fase 1b, fase 2): si hay `.git`, existe `origin/main` y el diff de la PR toca el mapa o la base, ningún fichero
        de huella cambia respecto a `origin/main` (con T-754 los patrones del mapa se adaptan a nombre lógico)."""
        import shutil
        import subprocess
        if not (RAIZ / ".git").exists() or not shutil.which("git"):
            return
        ok = subprocess.run(["git", "rev-parse", "--verify", "-q", "origin/main"], cwd=RAIZ, capture_output=True)
        if ok.returncode != 0:
            return
        diff = subprocess.run(["git", "diff", "--name-only", "origin/main...HEAD"], cwd=RAIZ, capture_output=True, text=True).stdout.split()
        if not {"motor/herramientas/mudanza_mapa.json", "motor/herramientas/mudanza_base.json"} & set(diff):
            return
        self.assertEqual(mudanza.huellas_distintas("origin/main"), [])

    def test_control_negativo_de_las_huellas(self):
        import hashlib
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            (raiz / "ddd_core").mkdir()
            (raiz / "ddd_core/m04_x.py").write_text("X = 1\n", encoding="utf-8")
            base = raiz / "base.json"
            base.write_text(json.dumps({"huellas": {"ddd_core/m04_x.py": hashlib.sha256(b"X = 1\n").hexdigest()}}), encoding="utf-8")
            self.assertEqual(mudanza.comprobar_huellas(raiz, base), [])
            (raiz / "ddd_core/m04_x.py").write_text("X = 2  # ruta reescrita\n", encoding="utf-8")  # contenido distinto: cambia la huella
            self.assertTrue(any("cambia respecto a la base" in f for f in mudanza.comprobar_huellas(raiz, base)))
            (raiz / "ddd_core/m04_x.py").unlink()  # movido: la ruta es parte de la huella
            self.assertTrue(any("ya no existe" in f for f in mudanza.comprobar_huellas(raiz, base)))

    def test_el_filtro_de_productos_publicos_ve_visor_v2(self):
        import re
        p90 = (RAIZ / ".github/workflows/p90-automatico.yml").read_text(encoding="utf-8")
        regex = re.search(r"productos='([^']+)'", p90).group(1)
        for ruta in ("web/visor/v2/index.html", "web/visor" + "/v4/app.js", "datos/resultados/finales/x.json"):  # T-762: v2 en web/visor
            self.assertRegex(ruta, regex)

    def test_reescritura_de_carpetas_homonimas_de_r2_tambien_dentro_de_una_regex(self):
        mapa = mudanza.cargar_mapa()
        orig = {"fuentes": "datos/fuentes", "publicado": "datos/publicado"}
        casos = {
            "grep -E '^(fuentes/catalogo_oficial\\.yaml|x)'": "grep -E '^(datos/fuentes/catalogo_oficial\\.yaml|x)'",
            "cp fuentes/catalogo_oficial.yaml /tmp/x": "cp datos/fuentes/catalogo_oficial.yaml /tmp/x",
            "s3://b/fuentes/ine/2023/x.zip": "s3://b/fuentes/ine/2023/x.zip",  # clave de R2
            "claves: fuentes/por-territorio/nacionales/x": "claves: fuentes/por-territorio/nacionales/x",
            "prefijos_r2: [\"fuentes/observatorio_autonomicas/\"]": "prefijos_r2: [\"fuentes/observatorio_autonomicas/\"]",
            "interno/estados/x/publicado/minimo-m06.zip": "interno/estados/x/publicado/minimo-m06.zip",
            "cp -R publicado/dashboard/. /tmp/s/": "cp -R datos/publicado/dashboard/. /tmp/s/",
        }
        for entrada, esperado in casos.items():
            self.assertEqual(mudanza.reescribir(entrada, "x.yml", mapa, orig)[0], esperado)

    def test_se_quedan_documentados(self):
        mapa = mudanza.cargar_mapa()
        for carpeta in ("modulos", "ddd_core", "ddd_motor2", "paquetes", "configuracion", "territorios"):
            self.assertIn(carpeta, mapa["se_quedan"])
            self.assertTrue((RAIZ / "motor" / carpeta).is_dir(), carpeta)  # T-754 paso 2: se quedan dentro de motor/
        self.assertEqual(sorted(p.name for p in RAIZ.glob("*.md")), ["CLAUDE.md", "README.md", "SECURITY.md"])  # 1.0.6: política de seguridad de GitHub


if __name__ == "__main__":
    unittest.main()
