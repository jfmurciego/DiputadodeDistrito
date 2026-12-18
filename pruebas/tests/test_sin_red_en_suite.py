"""PROYECTO: Diputado de Distrito
PRUEBA: la suite no sale a la red sin marca explícita (auditoría M-A1-13).
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: la auditoría vio dos intentos de conexión a `datos.diputadodedistrito.es` y `contador.diputadodedistrito.es` durante un lote de pruebas.
  Eran los dos scripts de Chromium sin filtro de peticiones (`test_t621_portada_solape.js` y `test_visor_v4_fuente_no_oficial.js`).
QUÉ COMPRUEBA:
  (a) el ayudante `pruebas/tests/_sin_red.py`: `connect`/`connect_ex` a un host no loopback lanzan `RedBloqueada` (también `create_connection` y
      `urllib`), el loopback sigue funcionando, y la marca (`@permite_red`, `con_red`, `DDD_PRUEBAS_CON_RED=1`) levanta el bloqueo;
  (b) TRINQUETE de Python: ningún `pruebas/tests/*.py` llama a una API de red (urlopen, create_connection, http.client, smtplib, ftplib,
      requests…, `curl`/`wget`) sin marca en el propio fichero; `EXCEPCIONES_PY` empieza vacía y solo puede encoger. Se lee el árbol sintáctico
      (`ast`): un comentario o una cadena no cuentan como llamada ni como marca, se resuelven los alias de importación (`urlopen as go`) y se ve
      `curl`/`wget` también como orden de shell (`shell=True`, `os.system`, `["sh", "-c", …]`). Límites conocidos: `getattr(...)(...)`, una
      llamada de red hecha desde una biblioteca que no está en las listas y una marca válida en OTRO test del mismo fichero;
  (c2) TRINQUETE de Chromium desde Python: igual para los tests con `chromium.launch(` en Python; `PY_CHROMIUM_SIN_FILTRO` lleva la foto actual (visores V2) y solo puede encoger;
  (c) TRINQUETE de Node: ningún script `pruebas/tests/*.js` abre Chromium sin filtrar las peticiones externas (`route(`); `JS_SIN_FILTRO_DE_RED`
      empieza vacía y solo puede encoger. En Python y en Node un comentario no cuenta como filtro; una cadena con `route(` en un script de Node
      sí lo engaña (límite conocido: habría que analizar JavaScript de verdad).
ACTIVACIÓN: este módulo llama a `_sin_red.instalar()` al importarse. `motor/herramientas/repartir_tests.py` importa todos los módulos de
  prueba en cada grupo antes de ejecutar el suyo, así que el bloqueo rige en toda la suite de la CI sin cambiar cómo se lanza (ni
  sitecustomize ni ganchos de unittest). Para una ejecución suelta de otro módulo: `from tests import _sin_red; _sin_red.instalar()`.
"""
from __future__ import annotations

import ast
import os
import re
import socket
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from tests import _sin_red
from tests._sin_red import RedBloqueada, con_red, es_local, permite_red

_sin_red.instalar()  # rige para todos los tests del proceso (ver ACTIVACIÓN)

TESTS = Path(__file__).resolve().parent
PROPIO = Path(__file__).name

# Llamadas que abren una conexión de red, por nombre (atributo o función). `sqlite3.connect` no es red y no está aquí.
LLAMADAS_DE_RED = frozenset({"urlopen", "urlretrieve", "create_connection", "HTTPConnection", "HTTPSConnection", "SMTP", "SMTP_SSL",
                             "FTP", "FTP_TLS", "gethostbyname", "gethostbyname_ex"})
MODULOS_DE_RED = frozenset({"requests", "httpx", "aiohttp", "urllib3", "paramiko", "websocket", "websockets"})
PROGRAMAS_DE_RED = frozenset({"curl", "wget"})
INTERPRETES_DE_SHELL = frozenset({"sh", "bash", "zsh", "dash", "ksh"})
LANZADORES = frozenset({"run", "call", "check_call", "check_output", "Popen", "system", "popen", "getoutput", "getstatusoutput"})
ORDEN_DE_RED = re.compile(r"(?:^|[\s;&|(`$])(?:\S*/)?(curl|wget)(?=$|[\s;&|)`])")  # `curl` como orden de shell, no como parte de otra palabra
MARCAS = ("permite_red", "con_red")  # decorador `@permite_red("motivo")` o `with con_red("motivo"):`

# Lista de excepciones que solo encoge: fichero -> motivo. Foto del 2026-12-18: ningún test llama directamente a la red
# (los servidores de los tests son locales y las descargas de las herramientas se simulan).
EXCEPCIONES_PY: dict[str, str] = {}
# Scripts de Node que abren Chromium sin filtro de peticiones externas. Foto del 2026-12-18: ninguno (los dos que había, ahora filtran).
JS_SIN_FILTRO_DE_RED: dict[str, str] = {}
# Tests de Python que abren Chromium con Playwright sin filtrar las peticiones externas (otro proceso: el bloqueo de sockets no los alcanza). Foto del
# 2026-12-18: los visores V2 cargan `contador.diputadodedistrito.es` (web/visor/v2/index.html). Pendiente: `context.route(...)` como en los scripts de Node.
PY_CHROMIUM_SIN_FILTRO: dict[str, str] = {
    "test_visor_v2_secciones.py": "visor V2: la página puede pedir contador.diputadodedistrito.es; pendiente de filtrar con route",
}


def _nombre_de(f) -> str | None:
    return f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None


def _texto_literal(n) -> str:
    """Texto de una cadena, de las partes literales de una f-string o de una concatenación; '' si no es texto (lo dinámico no se ve)."""
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return n.value
    if isinstance(n, ast.JoinedStr):
        return " ".join(_texto_literal(v) for v in n.values)
    if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Mod)):
        return _texto_literal(n.left) + " " + _texto_literal(n.right)
    return ""


def _alias_de_llamadas(nodos: list) -> dict[str, str]:
    """Nombre local -> nombre de la llamada de red: `from urllib.request import urlopen as go` y `go = urllib.request.urlopen` (y `otro = go`)."""
    alias: dict[str, str] = {}
    asignaciones = []
    for n in nodos:
        if isinstance(n, ast.ImportFrom):
            alias.update({a.asname: a.name for a in n.names if a.asname and a.name in LLAMADAS_DE_RED})
        elif isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and _nombre_de(n.value):
            asignaciones.append((n.targets[0].id, _nombre_de(n.value)))
    for _ in range(3):  # cadenas de asignaciones (`a = urlopen; b = a`)
        for destino, origen in asignaciones:
            if origen in LLAMADAS_DE_RED or origen in alias:
                alias[destino] = alias.get(origen, origen)
    return alias


def usos_de_red(fuente: str) -> list[str]:
    """Nombres de las llamadas o importaciones de red de un módulo de Python (lista vacía si no hay). Solo código: ni comentarios ni cadenas."""
    nodos = list(ast.walk(ast.parse(fuente)))
    alias = _alias_de_llamadas(nodos)
    usos = []
    for n in nodos:
        if isinstance(n, ast.Call):
            f = n.func
            nombre = _nombre_de(f)
            if isinstance(f, ast.Name):
                nombre = alias.get(nombre, nombre)
            if nombre in LLAMADAS_DE_RED:
                usos.append(nombre)
            if nombre in ("__import__", "import_module") and n.args and _texto_literal(n.args[0]).split(".")[0] in MODULOS_DE_RED:
                usos.append(f"import {_texto_literal(n.args[0])}")
            primero = n.args[0] if n.args else next((k.value for k in n.keywords if k.arg in ("args", "cmd", "command")), None)
            if isinstance(primero, (ast.List, ast.Tuple)) and primero.elts:  # subprocess.run(["curl", ...]) o (["sh", "-c", "curl ..."])
                partes = [_texto_literal(e) for e in primero.elts]
                programa = os.path.basename(partes[0])
                if programa in PROGRAMAS_DE_RED:
                    usos.append(programa)
                elif programa in INTERPRETES_DE_SHELL:
                    usos += [m.group(1) for p in partes[1:] for m in [ORDEN_DE_RED.search(p)] if m]
            elif primero is not None and nombre in LANZADORES:  # subprocess.run("curl ...", shell=True), os.system("wget ...")
                m = ORDEN_DE_RED.search(_texto_literal(primero))
                if m:
                    usos.append(m.group(1))
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for m in ([a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]):
                if m.split(".")[0] in MODULOS_DE_RED:
                    usos.append(f"import {m}")
    return usos


def _llama_a(nodo, nombre: str) -> bool:
    return isinstance(nodo, ast.Call) and _nombre_de(nodo.func) == nombre


def tiene_marca(fuente: str) -> bool:
    """True si el módulo USA una marca: `@permite_red(...)` como decorador o `with con_red(...)`. Un comentario o una cadena no cuentan."""
    for n in ast.walk(ast.parse(fuente)):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and any(_llama_a(d, "permite_red") for d in n.decorator_list):
            return True
        if isinstance(n, (ast.With, ast.AsyncWith)) and any(_llama_a(i.context_expr, "con_red") for i in n.items):
            return True
    return False


def llamadas_sin_marca(carpeta: Path, excepciones=()) -> list[str]:
    """`fichero: usos` de los módulos de `carpeta` (menos este y las excepciones) que llaman a la red sin marca."""
    salida = []
    for p in sorted(carpeta.glob("*.py")):
        if p.name == PROPIO or p.name in excepciones:
            continue
        texto = p.read_text(encoding="utf-8")
        usos = usos_de_red(texto)
        if usos and not tiene_marca(texto):
            salida.append(f"{p.name}: {sorted(set(usos))}")
    return salida


COMENTARIOS_JS = re.compile(r"""("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)|//[^\n]*|/\*.*?\*/""", re.DOTALL)


def sin_comentarios_js(texto: str) -> str:
    """El script sin comentarios `//` ni `/* */` (las cadenas se respetan: `"http://127.0.0.1"` no es un comentario)."""
    return COMENTARIOS_JS.sub(lambda m: m.group(1) or "", texto)


def js_sin_filtro(texto: str) -> bool:
    """True si el script abre Chromium y no filtra las peticiones (`route(`, HAR o modo sin conexión). Un comentario no cuenta."""
    texto = sin_comentarios_js(texto)
    abre = re.search(r"\.launch\(", texto)
    filtra = re.search(r"\.route\(|routeFromHAR|setOffline|offline:\s*true", texto)
    return bool(abre and not filtra)


def chromium_de_python_sin_filtro(texto: str) -> bool:
    """True si un test de Python abre Chromium (Playwright) y no filtra las peticiones (`route(`, HAR o modo sin conexión). Solo código."""
    abre = filtra = False
    for n in ast.walk(ast.parse(texto)):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            abre = abre or (n.func.attr == "launch" and ast.unparse(n.func.value).endswith("chromium"))
            filtra = filtra or n.func.attr in ("route", "route_from_har", "set_offline") \
                or any(k.arg == "offline" and isinstance(k.value, ast.Constant) and k.value.value is True for k in n.keywords)
    return abre and not filtra


class BloqueoDeRed(unittest.TestCase):
    def setUp(self):
        quitar = mock.patch.dict(os.environ)
        quitar.start()
        self.addCleanup(quitar.stop)
        os.environ.pop(_sin_red.ENV_PERMITIR, None)

    def test_el_bloqueo_esta_activo_en_todo_el_proceso(self):
        self.assertTrue(_sin_red.activo())

    def test_es_local_tabla_literal(self):
        for local in (("127.0.0.1", 80), ("127.1.2.3", 1), ("localhost", 80), ("::1", 80, 0, 0), ("0.0.0.0", 9), ("::ffff:127.0.0.1", 80),
                      ("::1%lo", 1), "/tmp/socket-unix", b"\0abstracto"):
            self.assertTrue(es_local(local), local)
        for externo in (("192.0.2.1", 80), ("203.0.113.7", 443), ("datos.diputadodedistrito.es", 443), ("contador.diputadodedistrito.es", 443),
                        ("127.0.0.1.ejemplo.org", 80), ("2001:db8::1", 80, 0, 0), ("10.0.0.5", 80), (None, 80), ()):
            self.assertFalse(es_local(externo), externo)

    def test_connect_y_connect_ex_a_un_host_externo_lanzan(self):
        with socket.socket() as s:
            with self.assertRaises(RedBloqueada) as c:
                s.connect(("192.0.2.1", 80))  # TEST-NET-1: se bloquea antes de enviar nada
            self.assertIn("192.0.2.1", str(c.exception))
            self.assertIsInstance(c.exception, OSError)  # el código que ya trata un corte de red lo trata igual
            with self.assertRaises(RedBloqueada):
                s.connect_ex(("203.0.113.7", 443))

    def test_create_connection_y_urllib_pasan_por_el_bloqueo(self):
        with self.assertRaises(RedBloqueada):
            socket.create_connection(("192.0.2.1", 80), timeout=1)
        directo = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # sin proxies del entorno: la prueba no depende de HTTP_PROXY
        with self.assertRaises(urllib.error.URLError) as c:
            directo.open("http://192.0.2.1/", timeout=1)
        self.assertIsInstance(c.exception.reason, RedBloqueada)

    def test_el_loopback_sigue_funcionando(self):
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        self.addCleanup(srv.close)
        hilo = threading.Thread(target=lambda: srv.accept()[0].close(), daemon=True)
        hilo.start()
        with socket.create_connection(("127.0.0.1", srv.getsockname()[1]), timeout=5):
            pass
        hilo.join(5)
        self.assertFalse(hilo.is_alive())

    def test_la_marca_levanta_el_bloqueo_solo_mientras_dura(self):
        with con_red("ensayo con servidor simulado"):
            _sin_red._vigilar(("192.0.2.1", 80))  # no lanza
        with self.assertRaises(RedBloqueada):
            _sin_red._vigilar(("192.0.2.1", 80))

        @permite_red("ensayo con servidor simulado")
        def marcada():
            _sin_red._vigilar(("192.0.2.1", 80))
            return "ok"

        self.assertEqual(marcada(), "ok")
        self.assertEqual(marcada.__permite_red__, "ensayo con servidor simulado")

        @permite_red("ensayo con servidor simulado")
        class Marcada(unittest.TestCase):
            def test_sale(self):
                _sin_red._vigilar(("192.0.2.1", 80))

        class SinMarca(unittest.TestCase):
            def test_sale(self):
                _sin_red._vigilar(("192.0.2.1", 80))

        for clase, bien in ((Marcada, True), (SinMarca, False)):
            r = unittest.TestResult()
            clase("test_sale").run(r)
            self.assertEqual(r.wasSuccessful(), bien, clase.__name__)

    def test_la_variable_de_entorno_levanta_el_bloqueo(self):
        os.environ[_sin_red.ENV_PERMITIR] = "1"
        _sin_red._vigilar(("192.0.2.1", 80))  # no lanza

    def test_la_marca_exige_un_motivo_legible(self):
        for malo in ("", "x", None, 3):
            with self.assertRaises(ValueError):
                permite_red(malo)
            with self.assertRaises(ValueError):
                with con_red(malo):
                    pass


class TrinqueteDePython(unittest.TestCase):
    def test_el_detector_ve_la_red_y_no_ve_sqlite(self):
        self.assertEqual(usos_de_red("import urllib.request\nurllib.request.urlopen('https://x')"), ["urlopen"])
        self.assertEqual(usos_de_red("from urllib.request import urlopen\nurlopen('https://x')"), ["urlopen"])
        self.assertEqual(usos_de_red("import socket\nsocket.create_connection(('h', 1))"), ["create_connection"])
        self.assertEqual(usos_de_red("import http.client as h\nh.HTTPSConnection('x')"), ["HTTPSConnection"])
        self.assertEqual(usos_de_red("import requests"), ["import requests"])
        self.assertEqual(usos_de_red("import subprocess\nsubprocess.run(['curl', '-s', 'https://x'])"), ["curl"])
        self.assertEqual(usos_de_red("import sqlite3\nsqlite3.connect(':memory:')\nsubprocess.run(['git', 'log'])"), [])

    def test_ningun_test_llama_a_la_red_sin_marca(self):
        sin_marca = llamadas_sin_marca(TESTS, EXCEPCIONES_PY)
        self.assertEqual(sin_marca, [], "un test no sale a la red: simula la descarga, usa un servidor en 127.0.0.1 o marca el test con "
                                        "@permite_red('motivo') de pruebas/tests/_sin_red.py")

    def test_las_excepciones_solo_encogen(self):
        for nombre in EXCEPCIONES_PY:
            p = TESTS / nombre
            self.assertTrue(p.is_file(), f"{nombre} ya no existe: quítalo de EXCEPCIONES_PY")
            texto = p.read_text(encoding="utf-8")
            self.assertTrue(usos_de_red(texto) and not tiene_marca(texto), f"{nombre} ya no llama a la red sin marca: quítalo de EXCEPCIONES_PY")

    def test_la_marca_es_codigo_no_un_comentario_ni_una_cadena(self):
        # Revisión R3: con `"con_red(" in texto` bastaba escribir la marca en un comentario para que el trinquete pasara.
        self.assertTrue(tiene_marca('@permite_red("ensayo con servidor simulado")\ndef test_a(): pass'))
        self.assertTrue(tiene_marca('from tests import _sin_red\nwith _sin_red.con_red("ensayo con servidor simulado"):\n    pass'))
        self.assertTrue(tiene_marca('@permite_red("x motivo")\nclass T: pass'))
        self.assertFalse(tiene_marca("# con_red('motivo')\nx = 1"))
        self.assertFalse(tiene_marca('"""@permite_red(\'motivo\')"""\nx = "con_red(\'motivo\')"'))
        self.assertFalse(tiene_marca("x = con_red('motivo')"))  # llamarla sin `with` no levanta nada
        self.assertFalse(tiene_marca("@permite_red\ndef test_a(): pass"))  # sin paréntesis tampoco es la marca

    def test_los_trucos_ya_no_pasan_el_trinquete(self):
        # Cada truco que el revisor R3 pasó por el trinquete, en un fichero real de una carpeta temporal.
        trucos = {
            "t_comentario.py": "import urllib.request\n# con_red('motivo')  @permite_red('motivo')\nurllib.request.urlopen('https://ejemplo.invalid')\n",
            "t_alias.py": "from urllib.request import urlopen as go\ngo('https://ejemplo.invalid')\n",
            "t_alias_asignado.py": "import urllib.request\ngo = urllib.request.urlopen\ngo('https://ejemplo.invalid')\n",
            "t_alias_socket.py": "from socket import create_connection as cc\ncc(('ejemplo.invalid', 80))\n",
            "t_curl_shell.py": "import subprocess\nsubprocess.run('curl -s https://ejemplo.invalid', shell=True)\n",
            "t_wget_system.py": "import os\nos.system('wget -q https://ejemplo.invalid')\n",
            "t_curl_fstring.py": "import subprocess\nurl = 'x'\nsubprocess.check_output(f'echo hola | curl -T - {url}', shell=True)\n",
            "t_curl_sh_c.py": "import subprocess\nsubprocess.run(['bash', '-c', 'curl https://ejemplo.invalid'])\n",
            "t_import_dinamico.py": "import importlib\nimportlib.import_module('requests')\n",
        }
        limpios = {
            "t_marcado.py": "import urllib.request\nfrom tests._sin_red import permite_red\n@permite_red('ensayo con servidor simulado')\ndef t():\n    urllib.request.urlopen('x')\n",
            "t_sin_red.py": "import subprocess, shutil\nsubprocess.run(['git', 'log'])\nsubprocess.run('git log | head', shell=True)\nshutil.which('curl')\nx = 'curl en un texto'\n",
        }
        with tempfile.TemporaryDirectory() as td:
            for nombre, codigo in {**trucos, **limpios}.items():
                (Path(td) / nombre).write_text(codigo, encoding="utf-8")
            marcados = {linea.split(":")[0] for linea in llamadas_sin_marca(Path(td))}
        self.assertEqual(marcados, set(trucos), "cada truco debe marcarse y ningún fichero limpio")

    def test_el_detector_ve_los_alias_y_las_ordenes_de_shell(self):
        self.assertEqual(usos_de_red("from urllib.request import urlopen as go\ngo('https://x')"), ["urlopen"])
        self.assertEqual(usos_de_red("import urllib.request as ur\nur.urlopen('https://x')"), ["urlopen"])
        self.assertEqual(usos_de_red("import urllib.request\ngo = urllib.request.urlopen\nvuelta = go\nvuelta('https://x')"), ["urlopen"])
        self.assertEqual(usos_de_red("import subprocess\nsubprocess.run('curl -s https://x', shell=True)"), ["curl"])
        self.assertEqual(usos_de_red("import os\nos.system('cd /tmp && wget https://x')"), ["wget"])
        self.assertEqual(usos_de_red("import subprocess\nsubprocess.Popen('/usr/bin/curl https://x', shell=True)"), ["curl"])
        self.assertEqual(usos_de_red("import subprocess\nsubprocess.run(['sh', '-c', 'curl https://x'])"), ["curl"])
        self.assertEqual(usos_de_red("import subprocess\nsubprocess.run(['/usr/bin/curl', 'https://x'])"), ["curl"])
        self.assertEqual(usos_de_red("import subprocess\nsubprocess.run('echo curling', shell=True)\nsubprocess.run('git log', shell=True)"), [])
        self.assertEqual(usos_de_red("# urlopen('https://x')\nx = \"curl https://x\"\n"), [])  # comentarios y cadenas sueltas no son llamadas


class TrinqueteDeChromiumEnPython(unittest.TestCase):
    def test_el_detector_distingue_tests_con_y_sin_filtro(self):
        self.assertTrue(chromium_de_python_sin_filtro("b = p.chromium.launch(args=[])\npag.goto(url)"))
        self.assertFalse(chromium_de_python_sin_filtro("b = p.chromium.launch(args=[])\nctx.route('**/*', lambda r: r.abort())"))
        self.assertFalse(chromium_de_python_sin_filtro("import sqlite3"))
        self.assertFalse(chromium_de_python_sin_filtro("b = p.chromium.launch(args=[])\nctx = b.new_context(offline=True)"))
        # Revisión R3: un comentario o una cadena con `.route(` no es un filtro.
        self.assertTrue(chromium_de_python_sin_filtro("b = p.chromium.launch(args=[])\n# ctx.route('**/*', lambda r: r.abort())\nx = '.route('"))

    def test_ningun_test_nuevo_abre_chromium_sin_filtrar_la_red_externa(self):
        sin_filtro = sorted(p.name for p in TESTS.glob("*.py") if p.name != PROPIO and chromium_de_python_sin_filtro(p.read_text(encoding="utf-8"))
                            and p.name not in PY_CHROMIUM_SIN_FILTRO)
        self.assertEqual(sin_filtro, [], "filtra las peticiones externas del navegador: context.route(lambda u: not u.startswith('http://127.'), lambda r: r.abort())")

    def test_las_excepciones_de_chromium_solo_encogen(self):
        for nombre in PY_CHROMIUM_SIN_FILTRO:
            p = TESTS / nombre
            self.assertTrue(p.is_file() and chromium_de_python_sin_filtro(p.read_text(encoding="utf-8")), f"{nombre} ya filtra o no existe: quítalo de PY_CHROMIUM_SIN_FILTRO")


class TrinqueteDeNode(unittest.TestCase):
    def test_el_detector_distingue_scripts_con_y_sin_filtro(self):
        self.assertTrue(js_sin_filtro("const b = await chromium.launch({});\nawait pag.goto(url);"))
        self.assertFalse(js_sin_filtro("const b = await chromium.launch({});\nawait ctx.route(u => !u.hostname.startsWith('127.'), r => r.abort());"))
        self.assertFalse(js_sin_filtro("const http = require('http');  // sin navegador"))
        # Revisión R3: un comentario con `.route(` no es un filtro; una URL con `//` dentro de una cadena no se toma por comentario.
        self.assertTrue(js_sin_filtro("const b = await chromium.launch({});\n// await ctx.route(u => false, r => r.abort());"))
        self.assertTrue(js_sin_filtro("const b = await chromium.launch({});\n/* await ctx.route(u => false, r => r.abort()); */"))
        self.assertFalse(js_sin_filtro('const u = "http://127.0.0.1:8000/"; const b = await chromium.launch({}); await ctx.route(f, g);'))

    def test_ningun_script_abre_chromium_sin_filtrar_la_red_externa(self):
        sin_filtro = sorted(p.name for p in TESTS.glob("*.js") if js_sin_filtro(p.read_text(encoding="utf-8")) and p.name not in JS_SIN_FILTRO_DE_RED)
        self.assertEqual(sin_filtro, [], "añade al script `await pag.route(u => !u.hostname.startsWith(\"127.\"), r => r.abort());` tras abrir la página")

    def test_las_excepciones_de_node_solo_encogen(self):
        for nombre in JS_SIN_FILTRO_DE_RED:
            p = TESTS / nombre
            self.assertTrue(p.is_file() and js_sin_filtro(p.read_text(encoding="utf-8")), f"{nombre} ya filtra o no existe: quítalo de JS_SIN_FILTRO_DE_RED")


if __name__ == "__main__":
    unittest.main()
