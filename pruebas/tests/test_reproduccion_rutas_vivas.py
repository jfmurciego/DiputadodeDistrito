"""PROYECTO: Diputado de Distrito
PRUEBA: las guías de reproducción e instalación citan solo rutas, órdenes y URLs que existen hoy.
VERSIÓN: 1.0.1
FECHA: 2026-12-19
CAMBIOS: 1.0.1 (M-A1-15, auditoría 19-12-2026): la guía cita `motor/inputs/partes` (el padrón versionado en partes) y la imagen de CI excluye `motor/inputs/*` salvo dos
  ficheros (`.dockerignore`): igual que `archivo/legacy/`, esa carpeta no se puede comprobar en la imagen y se salta; sin otro cambio.
ANTERIOR: archivo/legacy/tests/test_reproduccion_rutas_vivas_v1.0.0_20261219.py
MOTIVO: auditoría M-A9GOB-02 (con M-A1-03 y H-A2-01). La guía 1.0.0 mandaba colocar las entradas en una carpeta que el contrato no lee, el
  ejemplo de INSTALACION_LOCAL (`aragon`) no tiene contrato desde la renumeración y nada lo vigilaba: un tercero no podía seguirlas. (t220: no es id)
QUÉ COMPRUEBA, sin red (contra el árbol versionado: en CI no hay `.git`, se mira el disco):
  (a) toda ruta de fichero o carpeta del repositorio citada en las guías existe (`<t>`/`<territorio>` se sustituyen por `nac22`; se saltan las
      salidas de una ejecución, `.cache/` y `resultados/ejecuciones/`, `archivo/legacy/` y `motor/inputs/partes`, que la imagen de CI excluye); (mudanza:vieja)
  (b) todo script `motor/herramientas/<x>.py` citado existe;
  (c) `--help` de los scripts de verificación citados (y de cada subcomando citado) sale con código 0, con el Python de la prueba;
  (d) toda URL `raw.githubusercontent.com/<repo>/<rama>/<ruta>` apunta a una ruta que existe en `main` (aquí, en el árbol local);
  (e) `ddd-local.sh admitir|ejecutar <id>` resuelve a un contrato que existe; (mudanza:vieja)
  (f) la tabla de territorios de referencia cita los valores del commit de origen y de los paquetes públicos (literales de `gh api` y del
      release, no del estado vivo: una 00 que regenere un territorio no pone en rojo esta prueba; la guía se actualiza con quien lo regenera).
Las líneas con `<!-- historico -->` describen el árbol anterior a la mudanza del 7-12-2026 y no se comprueban.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

MARCA_HISTORICA = "<!-- historico -->"
REPO_PUBLICO = "jfmurciego/DiputadodeDistrito"
SCRIPTS_DE_VERIFICACION = {"motor/herramientas/reproduccion_tercero.py"}  # solo estos se ejecutan con --help
GUIAS = ["documentacion/REPRODUCCION_POR_TERCEROS.md", "README.md"]
# Literales de fuentes independientes de la evidencia viva (leídos el 18-12-2026):
#  - commit de origen: `gh api repos/jfmurciego/DiputadodeDistrito/commits/<sha>` (fecha UTC) y `…/contents/territorios/<t>/config/<t>_2025.yaml?ref=<sha>`
#    (package_sha256 y habitantes del contrato de ese commit); manifiesto de la generación: `fuentes_source_manifest_sha256` de `esperado`.
#  - paquete público: nombre y tamaño de los assets del release `fuente-paquete-referencia-2025` (`gh api …/releases`), `manifest.json` de cada zip
#    y habitantes del contrato vigente.
ORIGEN = {"nac22": ("a09c0965206d", "2026-11-16 00:04", "25a2511f8065", "226.878", "36b9f1151b7b"),
          "nac51": ("805b3eea3b6e", "2026-11-16 03:52", "d630d12a0e09", "83.052", "221a9569285f")}
PUBLICO = {"nac22": ("paquete_nac22_2025_116c720b20d4.zip", "230.087", "25ecf264c8b6"),
           "nac51": ("paquete_nac51_2025_eef35f4b8441.zip", "83.567", "4fde83dd8fce")}


def guias() -> list[Path]:
    return [ROOT / g for g in GUIAS[:1]] + sorted((ROOT / "documentacion").glob("INSTALACION_LOCAL*.md")) + [ROOT / GUIAS[1]]


def raices() -> set[str]:
    """Primer componente de toda ruta que merece comprobarse: lo que hay hoy en la raíz y lo que había antes de la mudanza."""
    hoy = {p.name for p in ROOT.iterdir() if p.name != ".git"}
    mapa = json.loads((ROOT / "motor/herramientas/mudanza_mapa.json").read_text(encoding="utf-8"))
    antes = {m["origen"].split("/")[0] for m in mapa["mover"]} | {"docs", "tests"}
    return {r for r in hoy | antes if "." not in r.lstrip(".") or r.startswith(".")} | {"README.md"}


def lineas_vigiladas(texto: str) -> str:
    """El texto sin las líneas históricas ni la cabecera `Anterior:` (su copia en archivo/legacy no está en la imagen de CI)."""
    return "\n".join(l for l in texto.splitlines() if MARCA_HISTORICA not in l and not re.match(r"\s*(\*\*)?Anterior:", l))


def rutas_citadas(texto: str) -> list[str]:
    texto = lineas_vigiladas(texto).replace("<t>", "nac22").replace("<territorio>", "nac22")
    carpetas = "|".join(sorted((re.escape(r) for r in raices() if r != "README.md"), key=len, reverse=True))
    patron = re.compile(rf"(?<![\w/.\-:])((?:{carpetas})/[^\s`'\"<>()|,;{{}}$…]*)")
    out = []
    for m in patron.finditer(texto):
        ruta = m.group(1).rstrip(".:")
        if ruta not in out:
            out.append(ruta)
    return out


def generada_o_excluida(ruta: str) -> bool:
    return "/.cache/" in ruta or "/resultados/ejecuciones/" in ruta or ruta.startswith(("archivo/legacy/", "motor/inputs/partes"))


def rutas_muertas(texto: str, raiz: Path = ROOT) -> list[str]:
    muertas = []
    for ruta in rutas_citadas(texto):
        if generada_o_excluida(ruta):
            continue
        existe = any(raiz.glob(ruta)) if "*" in ruta else (raiz / ruta).exists()
        if not existe:
            muertas.append(ruta)
    return muertas


def scripts_citados(texto: str) -> list[tuple[str, str | None]]:
    """(script, subcomando citado o None) de cada `motor/herramientas/<x>.py` del texto."""
    out = []
    for m in re.finditer(r"(?<![\w/.\-])(motor/herramientas/[\w\-]+\.py)(?:\s+([a-z][a-z_]*)\b)?", lineas_vigiladas(texto)):
        par = (m.group(1), m.group(2))
        if par not in out:
            out.append(par)
    return out


def urls_raw_muertas(texto: str, raiz: Path = ROOT) -> list[str]:
    """URLs `raw.githubusercontent.com/<repo>/<rama>/<ruta>` cuya ruta no existe en `main` (se mira el árbol local; la rama debe ser `main`)."""
    muertas = []
    for m in re.finditer(r"https?://raw\.githubusercontent\.com/([^/\s]+/[^/\s]+)/([^/\s]+)/([^\s)`'\"<>]+)", lineas_vigiladas(texto)):
        repo, rama, ruta = m.groups()
        if rama != "main" or repo != REPO_PUBLICO or not (raiz / ruta.rstrip(".,")).exists():
            muertas.append(m.group(0))
    return muertas


def ordenes_lanzador_muertas(texto: str, raiz: Path = ROOT) -> list[str]:
    """`ddd-local.sh admitir|ejecutar <id>` cuyo id no resuelve a `motor/territorios/<id>/config/<id>_2025.yaml` (como hace el lanzador). (mudanza:vieja)"""
    muertas = []
    for m in re.finditer(r"ddd-local\.sh\s+(?:admitir|ejecutar)\s+([^\s`'\"]+)", lineas_vigiladas(texto)):  # mudanza:vieja
        valor = m.group(1).rstrip(".,;:)")
        ruta = valor if (valor.endswith(".yaml") or "/" in valor) else f"motor/territorios/{valor}/config/{valor}_2025.yaml"
        if not (raiz / ruta).is_file():
            muertas.append(f"{valor} → {ruta}")
    return muertas


class ComprobadorDeRutas(unittest.TestCase):
    """El comprobador no es vacuo: detecta lo que la guía 1.0.0 y la instalación 1.0.0 tenían roto (lo que decía el informe de la auditoría)."""

    TEXTO_ROTO = (
        "Colocar las fuentes en `motor/territorios/<t>/inputs/` y ejecutar `./operacion/ddd-local.sh admitir aragon`.\n"  # t220: no es id
        "Pruebas en `tests/test_reproduccion_tercero.py`; guía en `docs/INSTALACION_LOCAL.md`; herramienta `herramientas/reproduccion_tercero.py`.\n"  # mudanza:vieja
        "Descarga: https://raw.githubusercontent.com/jfmurciego/DiputadodeDistrito/main/herramientas/espejo.ps1 y "
        "https://raw.githubusercontent.com/jfmurciego/DiputadodeDistrito/main/motor/herramientas/reproduccion_tercero.py\n"
    )

    def test_detecta_rutas_muertas(self):
        self.assertEqual(rutas_muertas(self.TEXTO_ROTO), [
            "motor/territorios/nac22/inputs/", "tests/test_reproduccion_tercero.py", "docs/INSTALACION_LOCAL.md",  # mudanza:vieja
            "herramientas/reproduccion_tercero.py"])

    def test_detecta_el_id_que_no_resuelve(self):
        self.assertEqual(ordenes_lanzador_muertas(self.TEXTO_ROTO), ["aragon → motor/territorios/aragon/config/aragon_2025.yaml"])  # t220: no es id
        self.assertEqual(ordenes_lanzador_muertas("./operacion/ddd-local.sh admitir aut02 y ejecutar nac51 M01 M06"), [])

    def test_detecta_la_url_raw_muerta(self):
        self.assertEqual(urls_raw_muertas(self.TEXTO_ROTO), ["https://raw.githubusercontent.com/jfmurciego/DiputadodeDistrito/main/herramientas/espejo.ps1"])
        self.assertEqual(urls_raw_muertas("https://raw.githubusercontent.com/jfmurciego/DiputadodeDistrito/otra-rama/README.md"),
                         ["https://raw.githubusercontent.com/jfmurciego/DiputadodeDistrito/otra-rama/README.md"])

    def test_lo_historico_y_lo_generado_no_cuentan(self):
        texto = "antes `docs/ESTADO.md` <!-- historico -->\nsalida `motor/territorios/nac51/.cache/ddd/x.zip` y `motor/territorios/nac51/resultados/ejecuciones/r/p30`\n"  # mudanza:vieja
        self.assertEqual(rutas_muertas(texto), [])

    def test_comodines_y_placeholders(self):
        self.assertEqual(rutas_muertas("`operacion/*.lock` y `operacion/*.nada`"), ["operacion/*.nada"])
        self.assertEqual(rutas_muertas("`motor/territorios/<t>/config/<t>_2025.yaml` y `motor/territorios/<run>/x`"), [])  # <run> corta la ruta en la carpeta existente

    def test_scripts_y_subcomandos(self):
        self.assertEqual(scripts_citados("python3 motor/herramientas/reproduccion_tercero.py reproducir nac51 --paquete x y motor/herramientas/nada.py"),
                         [("motor/herramientas/reproduccion_tercero.py", "reproducir"), ("motor/herramientas/nada.py", None)])


class GuiasVivas(unittest.TestCase):
    def test_hay_guias_que_vigilar(self):
        nombres = [g.name for g in guias()]
        self.assertIn("REPRODUCCION_POR_TERCEROS.md", nombres)
        self.assertIn("INSTALACION_LOCAL.md", nombres)
        self.assertIn("README.md", nombres)
        for g in guias():
            self.assertGreater(len(rutas_citadas(g.read_text(encoding="utf-8"))), 0 if g.name == "README.md" else 2, f"{g.name}: no cita rutas: ¿se rompió el extractor?")

    def test_a_las_rutas_existen(self):
        for g in guias():
            with self.subTest(guia=g.name):
                self.assertEqual(rutas_muertas(g.read_text(encoding="utf-8")), [], f"{g.name} cita rutas que no existen en el árbol versionado")

    def test_b_los_scripts_existen(self):
        citados = []
        for g in guias():
            citados += scripts_citados(g.read_text(encoding="utf-8"))
        self.assertIn(("motor/herramientas/reproduccion_tercero.py", "reproducir"), citados)
        for script, _ in citados:
            self.assertTrue((ROOT / script).is_file(), f"{script}: la guía cita un script que no existe")

    def test_c_help_de_los_scripts_de_verificacion(self):
        pares = set()
        for g in guias():
            pares |= {p for p in scripts_citados(g.read_text(encoding="utf-8")) if p[0] in SCRIPTS_DE_VERIFICACION}
        subcomandos = {sub for _, sub in pares if sub}
        self.assertTrue({"esperado", "reproducir", "comprobar"} <= subcomandos, f"la guía debe citar los tres subcomandos: {subcomandos}")
        for script, sub in sorted(pares, key=str):
            with self.subTest(script=script, sub=sub):
                r = subprocess.run([sys.executable, "-I", str(ROOT / script), *([sub] if sub else []), "--help"], capture_output=True, text=True,
                                   cwd=ROOT, timeout=60)
                self.assertEqual(r.returncode, 0, f"`{script} {sub or ''} --help` salió con {r.returncode}: {r.stderr[-300:]}")
                self.assertIn("usage:", r.stdout)

    def test_d_urls_raw_vivas(self):
        for g in guias():
            with self.subTest(guia=g.name):
                self.assertEqual(urls_raw_muertas(g.read_text(encoding="utf-8")), [], f"{g.name}: URL raw que no apunta a un fichero de main")

    def test_e_ordenes_del_lanzador_resuelven(self):
        for g in guias():
            with self.subTest(guia=g.name):
                self.assertEqual(ordenes_lanzador_muertas(g.read_text(encoding="utf-8")), [], f"{g.name}: el id no tiene contrato")

    def test_f_tabla_de_referencia(self):
        texto = (ROOT / "documentacion/REPRODUCCION_POR_TERCEROS.md").read_text(encoding="utf-8")
        for t, origen in ORIGEN.items():
            for valor in (*origen, *PUBLICO[t]):
                self.assertIn(valor, texto, f"{t}: la tabla de referencia de la guía no cita {valor}")
        # la guía no promete lo que la herramienta no hace: cada código que cita lo emite `reproducir`
        herramienta = (ROOT / "motor/herramientas/reproduccion_tercero.py").read_text(encoding="utf-8")
        for codigo in ("SHA_DISTINTO", "FICHERO_AUSENTE", "IDENTIDAD_DISTINTA", "PAQUETE_DISTINTO_DEL_CONTRATO", "PAQUETE_NO_ES_EL_DE_LA_GENERACION"):
            self.assertIn(codigo, texto)
            self.assertIn(codigo, herramienta)


if __name__ == "__main__":
    unittest.main()
