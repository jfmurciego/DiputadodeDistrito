#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M-A3-19 — rutas vivas en la documentación, con línea base que solo baja (trinquete).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: la auditoría del motor (a3, M-A3-19) encontró documentos que citan rutas que ya no existen (`NUCLEO_REGLAS.md` y `DESLINDE_1_0.md`
  citaban `motor/ddd_motor2/reglas/`, que se mudó al paquete Deslinde en T-257) y ninguna puerta que lo detecte. Esta prueba recorre
  `documentacion/**/*.md` (sin `documentacion/registro/` ni `documentacion/REGISTRO_DE_CAMBIOS.md`, que son historia) y los `README.md` de la
  raíz y de `motor/`, extrae las rutas entre comillas invertidas que empiezan por una carpeta raíz conocida y comprueba que existen. Las que
  no existen quedan en `motor/configuracion/docs_rutas_base.json` (por documento) y la prueba falla si aparece una NUEVA ruta muerta y
  TAMBIÉN si una de la base ya existe o ya no se cita sin quitarla de la base (la mejora queda fijada: la base solo baja).
RELACIÓN: `test_rutas_vivas_docs_y_descargas` exige cero rutas muertas en un conjunto cerrado de documentos del motor y en los scripts de
  descargas manuales; este módulo vigila todos los demás con tolerancia decreciente y no repite aquella comprobación.
LÍMITES: solo cuenta lo que está entre comillas invertidas y empieza por la carpeta raíz (o por `python`/`bash` seguido de ella); no ve rutas
  en prosa ni relativas a otra carpeta. No se comprueba `motor/inputs/` (la imagen de CI no lo lleva; `.dockerignore`) ni `archivo/legacy/`
  (no es carpeta raíz de esta prueba y la imagen tampoco lo lleva). Una cita sin extensión (`motor/herramientas/mudanza`) vale si existe
  el módulo con una extensión habitual.
"""
from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "motor/configuracion/docs_rutas_base.json"

RAICES = ("motor/", "pruebas/", "documentacion/", "datos/", "web/", "operacion/", ".github/", ".claude/")
NO_COMPROBABLES = ("motor/inputs/",)  # la imagen de CI no lo lleva (.dockerignore): su existencia no es la misma en todos los entornos
HISTORIA = ("documentacion/registro/", "documentacion/REGISTRO_DE_CAMBIOS.md")
LECTORES = ("python", "python3", "bash", "sh", "pwsh", "node")
SUFIJOS = ("", ".py", ".ps1", ".sh", ".md", ".yml", ".yaml", ".json")
RE_CODIGO = re.compile(r"`([^`\n]+)`")
RE_PLANTILLA = re.compile(r"[*<>{}$…|\\]")  # comodines, marcadores de lugar y expresiones: no son una ruta concreta
RE_COLA = re.compile(r"(?::\d+(?:-\d+)?|#.*|::.*)$")  # `fichero.py:12-30`, `fichero.md#apartado`, `fichero.py::prueba`


def rutas_citadas(texto: str) -> list:
    """Rutas únicas y ordenadas entre comillas invertidas que empiezan por una carpeta raíz (o por `python`/`bash` y luego una)."""
    salida = set()
    for m in RE_CODIGO.finditer(texto):
        token = m.group(1).strip()
        if RE_PLANTILLA.search(token):
            continue
        palabras = token.split()
        if palabras and palabras[0] in LECTORES and len(palabras) > 1:
            palabras = palabras[1:]
        if not palabras or not palabras[0].startswith(RAICES):
            continue
        ruta = RE_COLA.sub("", palabras[0]).rstrip(".,;:)")
        if ruta not in RAICES:  # `motor/` a secas no es una cita
            salida.add(ruta)
    return sorted(salida)


def existe(raiz: Path, ruta: str) -> bool:
    return any((raiz / (ruta.rstrip("/") + suf)).exists() for suf in SUFIJOS)


def rutas_muertas(raiz: Path, texto: str) -> list:
    return [r for r in rutas_citadas(texto) if not r.startswith(NO_COMPROBABLES) and not existe(raiz, r)]


def documentos(raiz: Path = ROOT) -> list:
    """`documentacion/**/*.md` sin la historia, más el README de la raíz y el de `motor/`, como rutas relativas ordenadas."""
    docs = ["README.md", "motor/README.md"] + [p.relative_to(raiz).as_posix() for p in (raiz / "documentacion").rglob("*.md")]
    return sorted(d for d in set(docs) if (raiz / d).is_file() and not d.startswith(HISTORIA))


def medir(raiz: Path = ROOT) -> dict:
    """{documento: [rutas muertas]} solo de los documentos con alguna."""
    res = {}
    for d in documentos(raiz):
        muertas = rutas_muertas(raiz, (raiz / d).read_text(encoding="utf-8", errors="replace"))
        if muertas:
            res[d] = muertas
    return res


MARCA_T220 = "t220: no es id"  # son rutas citadas y muertas, no ids de territorio: algunas nombran carpetas de ids viejos (test_t220_renombrado)


def base_a_texto(medido: dict, fuente: str, trinquete: str) -> str:
    """JSON de la base con una ruta por línea (y la marca de t220 en cada una): lo que escribe quien baja la base."""
    filas = [{"documento": d, "ruta": r, "nota": MARCA_T220} for d, rutas in sorted(medido.items()) for r in rutas]
    cuerpo = ",\n".join("  " + json.dumps(f, ensure_ascii=False) for f in filas)
    return ("{\n" + f' "_fuente": {json.dumps(fuente, ensure_ascii=False)},\n "_trinquete": {json.dumps(trinquete, ensure_ascii=False)},\n'
            + f' "rutas": [\n{cuerpo}\n ]\n}}\n')


def base_de_texto(texto: str) -> dict:
    """{documento: [rutas]} de una base escrita con `base_a_texto`."""
    res = {}
    for fila in json.loads(texto)["rutas"]:
        res.setdefault(fila["documento"], []).append(fila["ruta"])
    return {d: sorted(r) for d, r in res.items()}


def comparar(medido: dict, base: dict) -> list:
    """Problemas de `medido` frente a la base ({documento: [rutas]}); lista vacía si coinciden exactamente."""
    problemas = []
    for doc in sorted(set(medido) | set(base)):
        hallado, previsto = set(medido.get(doc, [])), set(base.get(doc, []))
        problemas += [f"{doc}: ruta muerta nueva `{r}`" + ("" if doc in base else " (documento nuevo: debe empezar en 0)") for r in sorted(hallado - previsto)]
        problemas += [f"{doc}: `{r}` ya está viva o ya no se cita: quítala de la base" for r in sorted(previsto - hallado)]
    return problemas


class Extraccion(unittest.TestCase):
    def test_rutas_entre_comillas_que_empiezan_por_una_carpeta_raiz(self):
        texto = ("Vivas o no: `motor/a.py`, `pruebas/tests/b.py:12-30`, `documentacion/c.md#apartado`, `datos/d`, `web/e/`, `operacion/f.sh`, "
                 "`.github/workflows/g.yml`, `.claude/rules/h.md`, `python motor/herramientas/i.py --x`, `bash operacion/j.sh`, `motor/k.py.`")
        self.assertEqual(rutas_citadas(texto), [".claude/rules/h.md", ".github/workflows/g.yml", "datos/d", "documentacion/c.md",
                                               "motor/a.py", "motor/herramientas/i.py", "motor/k.py", "operacion/f.sh", "operacion/j.sh",
                                               "pruebas/tests/b.py", "web/e/"])

    def test_lo_que_no_es_una_ruta_concreta_no_se_extrae(self):
        legacy = "`archivo/" + "legacy" + "/docs/x.md`"  # construida: ni cita viva a legacy (test_t545_legacy) ni ruta vieja (test_mudanza); archivo/ no es carpeta raíz
        texto = ("`motor/*.py` `motor/<territorio>/x` `motor/{a,b}/x` `motor/herramientas/$X` `motor/…/y` `motor/a | motor/b` "
                 + legacy + " `/tmp/motor/x.py` `herramientas/x.py` `git motor/x.py` `motor/` `https://raw.example/motor/x.py` "
                 "motor/sin/comillas.py y ```bloque```")
        self.assertEqual(rutas_citadas(texto), [])

    def test_una_cita_sin_extension_vale_si_existe_el_modulo(self):
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            (raiz / "motor/herramientas").mkdir(parents=True)
            (raiz / "motor/herramientas/mudanza.py").write_text("", encoding="utf-8")
            (raiz / "motor/ddd_core").mkdir()
            texto = "`motor/herramientas/mudanza` `motor/herramientas/mudanza.py` `motor/ddd_core/` `motor/ddd_core` `motor/herramientas/otra`"
            self.assertEqual(rutas_muertas(raiz, texto), ["motor/herramientas/otra"])

    def test_motor_inputs_no_se_comprueba(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(rutas_muertas(Path(td), "`motor/inputs/algo/que/no/esta.csv`"), [])


class TrinqueteSintetico(unittest.TestCase):
    def test_iguales_pasan(self):
        self.assertEqual(comparar({"a.md": ["motor/x"]}, {"a.md": ["motor/x"]}), [])
        self.assertEqual(comparar({}, {}), [])

    def test_una_ruta_muerta_nueva_falla(self):
        self.assertEqual(comparar({"a.md": ["motor/x", "motor/y"]}, {"a.md": ["motor/x"]}), ["a.md: ruta muerta nueva `motor/y`"])

    def test_un_documento_nuevo_con_rutas_muertas_falla(self):
        p = comparar({"nuevo.md": ["motor/x"]}, {})
        self.assertEqual(p, ["nuevo.md: ruta muerta nueva `motor/x` (documento nuevo: debe empezar en 0)"])

    def test_una_ruta_arreglada_sin_quitarla_de_la_base_falla(self):
        p = comparar({"a.md": ["motor/x"]}, {"a.md": ["motor/x", "motor/y"]})
        self.assertEqual(len(p), 1)
        self.assertIn("quítala de la base", p[0])
        self.assertEqual(len(comparar({}, {"borrado.md": ["motor/x"]})), 1)

    def test_cambiar_una_muerta_por_otra_con_la_misma_cuenta_tambien_falla(self):
        self.assertEqual(len(comparar({"a.md": ["motor/nueva"]}, {"a.md": ["motor/vieja"]})), 2)

    def test_de_extremo_a_extremo_en_una_carpeta_temporal(self):
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            for d in ("documentacion/registro", "documentacion/ARQ", "motor", "motor/herramientas"):
                (raiz / d).mkdir(parents=True)
            (raiz / "motor/herramientas/viva.py").write_text("", encoding="utf-8")
            (raiz / "README.md").write_text("`motor/herramientas/viva.py` y `motor/muerta_readme.py`\n", encoding="utf-8")
            (raiz / "motor/README.md").write_text("`motor/herramientas/viva.py`\n", encoding="utf-8")
            (raiz / "documentacion/ARQ/a.md").write_text("`motor/herramientas/muerta.py` `datos/viva_no`\n", encoding="utf-8")
            (raiz / "documentacion/registro/h.md").write_text("`motor/historia/ya_no_esta.py`\n", encoding="utf-8")  # historia: se ignora
            (raiz / "documentacion/REGISTRO_DE_CAMBIOS.md").write_text("`motor/historia/otra.py`\n", encoding="utf-8")
            self.assertEqual(documentos(raiz), ["README.md", "documentacion/ARQ/a.md", "motor/README.md"])
            medido = medir(raiz)
            self.assertEqual(medido, {"README.md": ["motor/muerta_readme.py"], "documentacion/ARQ/a.md": ["datos/viva_no", "motor/herramientas/muerta.py"]})
            self.assertEqual(comparar(medido, medido), [])
            (raiz / "motor/herramientas/muerta.py").write_text("", encoding="utf-8")  # la ruta pasa a existir: hay que quitarla de la base
            self.assertEqual(comparar(medir(raiz), medido), ["documentacion/ARQ/a.md: `motor/herramientas/muerta.py` ya está viva o ya no se cita: quítala de la base"])


class FormatoDeLaBase(unittest.TestCase):
    def test_ida_y_vuelta_con_una_ruta_por_linea_y_la_marca_de_t220(self):
        medido = {"a.md": ["motor/b.py", "motor/a.py"], "b.md": ["datos/x"]}
        texto = base_a_texto(medido, "fuente", "trinquete")
        self.assertEqual(base_de_texto(texto), {"a.md": ["motor/a.py", "motor/b.py"], "b.md": ["datos/x"]})
        filas = [l for l in texto.splitlines() if "ruta" in l and "documento" in l]
        self.assertEqual(len(filas), 3)
        self.assertTrue(all(MARCA_T220 in l for l in filas))
        self.assertEqual(json.loads(base_a_texto({}, "f", "t"))["rutas"], [])


class Repositorio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crudo = (ROOT / BASE).read_text(encoding="utf-8")
        cls.base = json.loads(cls.crudo)
        cls.por_documento = base_de_texto(cls.crudo)
        cls.medido = medir(ROOT)

    def test_hay_documentacion_que_recorrer(self):
        docs = documentos(ROOT)
        self.assertIn("README.md", docs)
        self.assertIn("motor/README.md", docs)
        self.assertGreaterEqual(len(docs), 50)
        self.assertFalse([d for d in docs if d.startswith(HISTORIA)])

    def test_las_rutas_muertas_coinciden_con_la_linea_base(self):
        """Trinquete: una ruta muerta nueva falla; una de la base que ya vive (o ya no se cita) sin quitarla de la base, también."""
        self.assertEqual(comparar(self.medido, self.por_documento), [])

    def test_la_base_esta_ordenada_sin_historia_y_declara_su_fuente(self):
        self.assertIn("_fuente", self.base)
        self.assertIn("2026-12-18", self.base["_fuente"])
        for doc, rutas in self.por_documento.items():
            self.assertEqual(rutas, sorted(set(rutas)), doc)
            self.assertFalse(doc.startswith(HISTORIA), doc)
            self.assertTrue((ROOT / doc).is_file(), doc)
        filas = [l for l in self.crudo.splitlines() if l.lstrip().startswith('{"documento"')]
        self.assertEqual(len(filas), sum(len(r) for r in self.por_documento.values()))
        self.assertTrue(all(MARCA_T220 in l for l in filas), "cada ruta de la base va en su línea con la marca de t220")

    def test_el_nucleo_de_reglas_y_el_readme_no_citan_rutas_muertas(self):
        """Lo que citaba la auditoría (NUCLEO_REGLAS, DESLINDE_1_0, README) queda fuera de la base: no se admite deuda nueva ahí."""
        for doc in ("README.md", "documentacion/ARQUITECTURA/NUCLEO_REGLAS.md", "documentacion/ARQUITECTURA/DESLINDE_1_0.md"):
            self.assertNotIn(doc, self.por_documento, doc)
            self.assertNotIn(doc, self.medido, doc)


if __name__ == "__main__":
    unittest.main()
