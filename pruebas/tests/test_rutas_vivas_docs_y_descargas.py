"""M-A3-19 y M-A1-03 — rutas vivas: la documentación del motor y los scripts de descargas manuales no citan rutas ni URL raw muertas.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: la auditoría del motor (H-A3-13) y la de datos (H-A1-04, H-A1-14) encontraron (1) NUCLEO_REGLAS.md y DESLINDE_1_0.md citando
  `motor/ddd_motor2/reglas/`, que no existe desde T-257 (el núcleo vive en el paquete Deslinde); (2) `espejo_ine_observatorio_r2.ps1` con tres URL
  raw de GitHub muertas (`main/herramientas/...`, `main/orchestracion/...` y la rama de una PR ya fusionada: 404 tras D-295); (3)
  DESCARGAS_MANUALES.md afirmando «Ninguna URL se ha comprobado» y «URL a confirmar» sin decir cuáles.
ALCANCE: un conjunto cerrado de documentos y de ficheros de descarga manual (no toda la documentación: lo que no se ha revisado no se declara
  vivo). La guía de reproducción por terceros tiene su propia prueba de rutas vivas (otra PR): este módulo no la repite.
LÍMITE: la imagen de CI no lleva `archivo/legacy/` ni `motor/inputs/` (.dockerignore): las rutas bajo ellos se citan pero no se comprueban aquí.
  Que una URL raw responda 200 no se puede probar sin red: aquí solo se prueba que la ruta existe en el árbol y que la rama es `main`.
"""
from __future__ import annotations

import os
import re
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]

# --- M-A3-19: documentos del motor con rutas y comandos citados -----------------------------------------------------------------------
DOCUMENTOS_MOTOR = (
    "README.md",
    "documentacion/ARQUITECTURA/NUCLEO_REGLAS.md",
    "documentacion/ARQUITECTURA/DESLINDE_1_0.md",
    "motor/paquetes/deslinde/README.md",
)
PREFIJOS = r"(?:motor|datos|documentacion|operacion|pruebas|web|archivo|\.github|\.claude)"
RE_CODIGO = re.compile(r"`([^`\n]+)`")
RE_RUTA = re.compile(r"(?<![\w/.<{$-])(" + PREFIJOS + r"/[\w.\-/]+)")
SUFIJOS = ("", ".py", ".ps1", ".sh", ".md", ".yml", ".yaml", ".json")  # `herramientas/x` se cita a veces como módulo, sin extensión
FUERA_DE_LA_IMAGEN = ("archivo/legacy/", "motor/inputs/")


def rutas_citadas(texto: str) -> list[str]:
    """Rutas del repositorio entre comillas invertidas (también las de un comando `python motor/herramientas/x.py --a`)."""
    salida = []
    for m in RE_CODIGO.finditer(texto):
        token = m.group(1)
        if any(c in token for c in "*<>{}$…"):  # globs y marcadores de lugar no son rutas
            continue
        for ruta in RE_RUTA.findall(token):
            salida.append(ruta.rstrip(".,;:)"))
    return salida


def rutas_muertas(raiz: Path, texto: str) -> list[str]:
    muertas = []
    for ruta in sorted(set(rutas_citadas(texto))):
        if ruta.startswith(FUERA_DE_LA_IMAGEN):
            continue
        if not any((raiz / (ruta + suf)).exists() for suf in SUFIJOS):
            muertas.append(ruta)
    return muertas


# --- M-A1-03: URL raw de GitHub del propio repositorio ---------------------------------------------------------------------------------
RE_RAW = re.compile(r"https://raw\.githubusercontent\.com/jfmurciego/DiputadodeDistrito/([^/\s'\"`)]+)/([^\s'\"`)<>]+)")
RAICES_RAW = ("README.md", "motor/herramientas", "motor/orchestracion", "motor/configuracion", "datos/fuentes", "documentacion", "operacion",
              ".github", ".claude")
HISTORIA = ("documentacion/registro/",)  # lo que ya pasó no se reescribe
SUFIJOS_TEXTO = (".md", ".ps1", ".sh", ".py", ".yml", ".yaml", ".json", ".txt")


def urls_raw_muertas(raiz: Path, raices=RAICES_RAW) -> list[str]:
    """«fichero: rama/ruta» de cada URL raw del repositorio cuya rama no es main o cuya ruta no existe en el árbol."""
    muertas = []
    for r in raices:
        base = raiz / r
        candidatos = [base] if base.is_file() else sorted(base.rglob("*")) if base.is_dir() else []
        for f in candidatos:
            rel = f.relative_to(raiz).as_posix()
            if not f.is_file() or f.suffix not in SUFIJOS_TEXTO or rel.startswith(HISTORIA):
                continue
            for m in RE_RAW.finditer(f.read_text(encoding="utf-8", errors="replace")):
                rama, ruta = m.group(1), m.group(2).rstrip(".,;:")
                if rama != "main" or not (raiz / ruta).is_file():
                    muertas.append(f"{rel}: {rama}/{ruta}")
    return muertas


class DocumentosDelMotor(unittest.TestCase):
    def test_las_rutas_y_comandos_citados_existen(self):
        for rel in DOCUMENTOS_MOTOR:
            self.assertEqual(rutas_muertas(ROOT, (ROOT / rel).read_text(encoding="utf-8")), [], rel)

    def test_control_positivo_y_negativo_del_detector(self):
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            (raiz / "motor/herramientas").mkdir(parents=True)
            (raiz / "motor/herramientas/vivo.py").write_text("", encoding="utf-8")
            fuera_de_la_imagen = FUERA_DE_LA_IMAGEN[0] + "docs/x.md"  # construida: no es una cita viva a legacy (test_t545_legacy)
            texto = ("Vivo: `python motor/herramientas/vivo.py --x` y `motor/herramientas/vivo`. Muerto: `motor/ddd_motor2/reglas/`. "
                     f"Ignorados: `motor/territorios/<t>/config`, `motor/herramientas/*.py`, `{fuera_de_la_imagen}`, motor/sin/comillas.py.")
            self.assertEqual(rutas_muertas(raiz, texto), ["motor/ddd_motor2/reglas/"])

    def test_el_nucleo_de_reglas_vive_en_el_paquete_deslinde(self):
        """La ruta que dicen los documentos es el paquete real: modelo y evaluador, y la carpeta antigua ya no está."""
        nucleo = ROOT / "motor/paquetes/deslinde/src/deslinde/reglas"
        self.assertTrue((nucleo / "modelo.py").is_file() and (nucleo / "evaluar.py").is_file())
        self.assertFalse((ROOT / "motor/ddd_motor2/reglas").exists())
        for rel in ("documentacion/ARQUITECTURA/NUCLEO_REGLAS.md", "documentacion/ARQUITECTURA/DESLINDE_1_0.md"):
            self.assertIn("motor/paquetes/deslinde/src/deslinde/reglas", (ROOT / rel).read_text(encoding="utf-8"), rel)

    def test_nucleo_reglas_ya_no_se_presenta_como_propuesta_sin_codigo(self):
        texto = (ROOT / "documentacion/ARQUITECTURA/NUCLEO_REGLAS.md").read_text(encoding="utf-8")
        self.assertNotIn("Sin código de producción en esta PR", texto)
        self.assertNotIn("Estado: propuesta para decidir", texto)

    def test_la_semilla_del_readme_es_la_de_los_contratos(self):
        """README: el canónico usa una semilla fija, 12345 (valor de nac01_2025.yaml según la auditoría a3); las cadenas derivan la suya."""
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("semilla fija", readme)
        self.assertIn("12345", readme)
        self.assertNotIn("El dibujo no usa una semilla elegida a mano", readme)
        contratos = sorted((ROOT / "motor/territorios").glob("*/config/*_2025.yaml"))
        self.assertGreaterEqual(len(contratos), 100)  # 120 en la foto del 18-12-2026
        distintos = {}
        for c in contratos:
            cfg = yaml.safe_load(c.read_text(encoding="utf-8"))
            semilla = ((cfg.get("modulos") or {}).get("modulo_05_optimizar_distritos") or {}).get("seed")
            if semilla != 12345:
                distintos[c.name] = semilla
        self.assertEqual(distintos, {}, "algún contrato ya no usa la semilla 12345: revisa la frase del README")


class DescargasManuales(unittest.TestCase):
    def test_las_url_raw_del_repositorio_apuntan_a_main_y_a_rutas_que_existen(self):
        """Antes: tres URL muertas en espejo_ine_observatorio_r2.ps1 (main/herramientas, main/orchestracion y la rama t356-...)."""
        self.assertEqual(urls_raw_muertas(ROOT), [])

    def test_control_positivo_y_negativo_de_las_url_raw(self):
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            (raiz / "motor/herramientas").mkdir(parents=True)
            (raiz / "motor/orchestracion").mkdir(parents=True)
            (raiz / "motor/orchestracion/fuentes_r2.json").write_text("{}", encoding="utf-8")
            base = "https://raw.githubusercontent.com/jfmurciego/DiputadodeDistrito"
            (raiz / "motor/herramientas/viva.ps1").write_text(f"irm {base}/main/motor/orchestracion/fuentes_r2.json\n", encoding="utf-8")
            self.assertEqual(urls_raw_muertas(raiz), [])
            (raiz / "motor/herramientas/muertas.ps1").write_text(
                f"a {base}/main/orchestracion/fuentes_r2.json\nb {base}/rama-vieja/motor/orchestracion/fuentes_r2.json\n"
                "c https://raw.githubusercontent.com/otro/repo/main/x.json\n", encoding="utf-8")
            self.assertEqual(urls_raw_muertas(raiz), ["motor/herramientas/muertas.ps1: main/orchestracion/fuentes_r2.json",
                                                      "motor/herramientas/muertas.ps1: rama-vieja/motor/orchestracion/fuentes_r2.json"])

    def test_los_scripts_de_descarga_citan_rutas_del_repositorio_que_existen(self):
        scripts = [Path(p) for p in ("motor/herramientas/espejo_ine_observatorio_r2.ps1", "motor/herramientas/espejo_galicia_r2.ps1",
                                     "datos/fuentes/infoelectoral_generales_historico/SUBIR_RELEASES.sh",
                                     "datos/fuentes/oficiales_autonomicas/SUBIR_RELEASES.sh")]
        for rel in scripts:
            texto = (ROOT / rel).read_text(encoding="utf-8")
            citadas = set(re.findall(r"(?<![\w/.<{$-])(motor/[\w.\-/]+\.(?:py|json|csv|yaml|sh|ps1))", texto))
            self.assertEqual([r for r in sorted(citadas) if not (ROOT / r).is_file()], [], str(rel))

    def test_descargas_manuales_dice_el_estado_de_cada_url(self):
        texto = (ROOT / "documentacion/DESCARGAS_MANUALES.md").read_text(encoding="utf-8")
        self.assertNotIn("Ninguna URL se ha comprobado", texto)
        self.assertNotIn("URL a confirmar", texto)
        filas = [f for f in texto.splitlines() if f.startswith("| ") and not f.startswith(("| Fichero", "|---"))]
        self.assertGreaterEqual(len(filas), 11)
        for fila in filas:
            url = "https://" in fila
            self.assertTrue(("(comprobada:" in fila or "(sin comprobar:" in fila) if url else "Sin URL registrada" in fila, fila[:90])


if __name__ == "__main__":
    unittest.main()
