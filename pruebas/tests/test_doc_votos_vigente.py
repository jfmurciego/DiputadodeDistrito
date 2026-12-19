#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: documentos vivos de los votos al día con el código (M-A5-10, auditoría 18-12-2026)
VERSIÓN: 1.0.1 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS 1.0.1 (M-A5-16): la versión declarada de M07 pasa de 7.4.0 a 7.4.1 (se retira `_largest_remainder`, código muerto); el resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_doc_votos_vigente_v1.0.0_20261218.py
ANTERIOR (1.0.0): ninguna (fichero nuevo)
FUNCIÓN: prueba de cadenas sobre los documentos vivos: (1) ningún documento vivo dice «67 entidades» (cifra de un solo territorio);
  (2) M08 es genérico y declara la versión de código de `08_integrar_resultados.py`; (3) M07 declara el margen del 1,5 %, la excepción gobernada del 2 %
  y los cuatro estados de la puerta con los valores del código (literales independientes); (4) garantías, `datos/README.md` y el README de abiertos no
  atribuyen a Interior los votos de 2011 a 2019, y `datos/README.md` nombra todas las carpetas de `datos/`; (5) el README de abiertos es la salida
  del generador. Revisión R4: (6) M08 no se documenta como «ZIP determinista» mientras `08_integrar_resultados.py` escriba con `archive.write(` sin fijar `date_time` (dos ZIP con el mismo contenido
  difieren en sha256); (7) `datos/README.md` no dice que el contraste con el BOE sea por provincia y partido completo: nombra `partidos_comparados` y `sin_homologar`, campos que existen en el manifiesto,
  y en el manifiesto hay partidos sin homologar; (8) `metodo.md`, `english.md` y el README no atribuyen a Interior, mesa a mesa, los votos de todas las elecciones (como `garantias.md`).
  No lee red, ni R2, ni `motor/inputs/`, ni el reloj.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor"))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
from ddd_core import electoral_reconciliation as er  # noqa: E402
import generar_datos_abiertos as gda  # noqa: E402

# Carpetas que no son documentación viva: copias de versiones anteriores, historia por entrada y dependencias.
EXCLUIDAS = {"archivo", ".git", "node_modules", "registro", "__pycache__"}
RAICES = ("documentacion", "datos", "motor", "web")
FRASE_DE_UN_TERRITORIO = "67 entidades"


def documentos_vivos(raiz: Path):
    """`*.md` vivos: raíz del repositorio y las carpetas de RAICES, sin copias antiguas ni el registro (que es historia)."""
    for f in sorted(raiz.glob("*.md")):
        yield f
    for r in RAICES:
        base = raiz / r
        if not base.is_dir():
            continue
        for d, subdirs, ficheros in os.walk(base):
            subdirs[:] = sorted(s for s in subdirs if s not in EXCLUIDAS)
            for n in sorted(ficheros):
                if n.endswith(".md") and n != "REGISTRO_DE_CAMBIOS.md" and not n.startswith("PLAN"):
                    yield Path(d) / n


def buscar(raiz: Path, frase: str):
    return [str(f.relative_to(raiz)) for f in documentos_vivos(raiz) if frase in f.read_text(encoding="utf-8")]


def version_de_cabecera(ruta: Path) -> str:
    m = re.search(r"^VERSIÓN:\s*(\S+)", "\n".join(ruta.read_text(encoding="utf-8").splitlines()[:15]), re.M)
    assert m, f"{ruta}: sin VERSIÓN en la cabecera"
    return m.group(1)


def texto(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def afirma_zip_determinista(doc: str) -> list[str]:
    """Frases que afirman que el ZIP es determinista o reproducible (las que lo niegan —«no es reproducible»— no cuentan)."""
    return [f for f in re.split(r"(?<=[.;:])\s+|\n", doc)
            if re.search(r"(?i)\bzip\b", f) and re.search(r"(?i)\b(determinista|reproducible)\b", f)
            and not re.search(r"(?i)\bno\s+(es|son|está|están|sale|salen)\b|\bnunca\b", f)]


class BuscadorDeCadenas(unittest.TestCase):
    def test_encuentra_en_lo_vivo_y_no_en_copias_ni_registro(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            for rel, cuerpo in {
                "documentacion/MODULOS/viva.md": "el mapa tiene 67 entidades",
                "documentacion/MODULOS/limpia.md": "el mapa tiene K entidades",
                "documentacion/registro/2026-01-01_x.md": "antes eran 67 entidades",
                "/".join(("archivo", "copias", "vieja.md")): "antes eran 67 entidades",
                "datos/README.md": "sin cifra",
            }.items():
                (raiz / rel).parent.mkdir(parents=True, exist_ok=True)
                (raiz / rel).write_text(cuerpo, encoding="utf-8")
            self.assertEqual(buscar(raiz, FRASE_DE_UN_TERRITORIO), ["documentacion/MODULOS/viva.md"])


class DetectorDeZipDeterminista(unittest.TestCase):
    def test_detecta_la_afirmacion_y_no_la_negacion(self):
        self.assertEqual(len(afirma_zip_determinista("El GeoJSON final (ZIP determinista), con una feature por distrito, su geometría y sus atributos.")), 1)  # la frase que había en M08
        self.assertEqual(len(afirma_zip_determinista("El archivo ZIP es reproducible byte a byte.")), 1)
        self.assertEqual(len(afirma_zip_determinista("Es determinista el contenido.\nEl zip sale igual siempre y es determinista.")), 1)
        self.assertEqual(afirma_zip_determinista("El contenido sale igual, pero el archivo ZIP completo no es reproducible byte a byte mientras M08 no fije las fechas."), [])
        self.assertEqual(afirma_zip_determinista("El GeoJSON final (un `.geojson.zip` con un único `.geojson`), con una feature por distrito."), [])


class NingunDocumentoVivoDiceSesentaYSiete(unittest.TestCase):
    def test_cero_apariciones_de_67_entidades(self):
        self.assertEqual(buscar(ROOT, FRASE_DE_UN_TERRITORIO), [])


class M08Generico(unittest.TestCase):
    def setUp(self):
        self.doc = texto("documentacion/MODULOS/M08_PRODUCTO_FINAL.md")

    def test_sin_literales_de_un_territorio(self):
        for prohibido in ("aragon_2025", "Aragón", "67 "):
            self.assertNotIn(prohibido, self.doc, prohibido)

    def test_declara_la_version_de_codigo_de_m08(self):
        # literal del código vigente en el momento de escribir la prueba (M08 7.3.1, acepta la reconciliación con pérdida sin declarar)
        self.assertEqual(version_de_cabecera(ROOT / "motor/modulos/08_integrar_resultados.py"), "7.3.1")
        self.assertIn("código M08 7.3.1", self.doc)

    def test_no_afirma_zip_determinista_mientras_m08_no_fije_las_fechas(self):
        # revisión R4: `archive.write(tmp)` conserva la hora de modificación del temporal: dos ZIP con el mismo contenido, escritos con segundos de diferencia, tienen sha256 distinto
        codigo = texto("motor/modulos/08_integrar_resultados.py")
        if "archive.write(" in codigo and "date_time" not in codigo:
            self.assertEqual(afirma_zip_determinista(self.doc), [], "M08 escribe el ZIP con archive.write sin fijar date_time: el documento no puede decir que el ZIP es determinista")
            self.assertIn("no es reproducible byte a byte", " ".join(self.doc.split()))  # y dice lo cierto

    def test_nombra_los_tres_estados_que_acepta(self):
        for estado in ("PASS", "PASS_WITH_DECLARED_EXCEPTIONS", "PASS_WITH_UNDECLARED_LOSS"):
            self.assertIn(estado, self.doc, estado)


class M07ConElCodigo(unittest.TestCase):
    def setUp(self):
        self.doc = texto("documentacion/MODULOS/M07_AGREGACION_ELECTORAL.md")

    def test_margenes_literales(self):
        # valores literales (decisión vigente), no recalculados desde el propio documento
        self.assertEqual(er.MAX_PROVISIONAL_DDD_LOSS_RATIO, Fraction(3, 200))
        self.assertEqual(er.MAX_GOVERNED_EXCEPTION_DDD_LOSS_RATIO, Fraction(1, 50))
        self.assertIn("1,5 %", self.doc)
        self.assertIn("2 %", self.doc)

    def test_cuatro_estados_de_la_puerta(self):
        self.assertEqual(er.PASSING_STATUSES, frozenset({"PASS", "PASS_WITH_DECLARED_EXCEPTIONS", "PASS_WITH_UNDECLARED_LOSS"}))
        for estado in ("PASS", "PASS_WITH_DECLARED_EXCEPTIONS", "PASS_WITH_UNDECLARED_LOSS", "FAIL"):
            self.assertRegex(self.doc, rf"`{estado}`")

    def test_versiones_declaradas_son_las_del_codigo(self):
        self.assertEqual(version_de_cabecera(ROOT / "motor/modulos/07_agregar_resultados_electorales.py"), "7.4.1")
        self.assertEqual(version_de_cabecera(ROOT / "motor/ddd_core/electoral_reconciliation.py"), "2.2.0")
        self.assertIn("código M07 7.4.1", self.doc)
        self.assertIn("reconciliación 2.2.0", self.doc)


class ProcedenciaDeLosVotos(unittest.TestCase):
    """Interior solo aporta los votos de 2023; los de 2011 a 2019 vienen del espejo y se contrastan con el BOE."""

    def _frases_con_interior(self, rel: str):
        return [f for f in re.split(r"(?<=[.;])\s+|\n", texto(rel)) if "Ministerio del Interior" in f]

    def test_garantias_no_atribuye_a_interior_los_votos_de_2011_a_2019(self):
        frases = self._frases_con_interior("documentacion/documentacion_publica/docs/garantias.md")
        self.assertTrue(frases)
        for f in frases:
            self.assertIn("2023", f, f)
        doc = texto("documentacion/documentacion_publica/docs/garantias.md")
        self.assertIn("2011 a 2019", doc)
        self.assertIn("BOE", doc)

    def test_datos_readme_no_atribuye_a_interior_los_votos_de_2011_a_2019(self):
        frases = self._frases_con_interior("datos/README.md")
        self.assertTrue(frases)
        for f in frases:
            self.assertIn("2023", f, f)
        self.assertIn("2011 a 2019", texto("datos/README.md"))

    def test_datos_readme_no_sobreafirma_el_contraste_con_el_boe(self):
        # revisión R4: «contrasta, por provincia y partido, cada elección con el BOE» callaba que hay partidos del BOE sin homologar (fuera del contraste): el texto nombra los campos del manifiesto
        m = json.loads(texto("datos/resultados/historico/MANIFEST.json"))
        bloques = [c["oficial"] for t in m["territorios"].values() for c in t["cuadre"].values() if "oficial" in c]
        self.assertTrue(bloques)
        self.assertTrue(all("partidos_comparados" in b and "sin_homologar" in b for b in bloques))  # los campos que cita el README existen
        self.assertTrue(any(b["sin_homologar"] for b in bloques))  # y la salvedad no es hueca: hay partidos del BOE fuera del contraste
        doc = " ".join(texto("datos/README.md").split())
        self.assertNotIn("contrasta, por provincia y partido, cada elección", doc)
        for dicho in ("`partidos_comparados`", "`sin_homologar`", "una parte de los votos oficiales de cada provincia queda fuera del contraste", "`oficial.sin_homologar`"):
            self.assertIn(dicho, doc, dicho)

    def test_las_fuentes_publicas_no_atribuyen_a_interior_mesa_a_mesa_los_votos_de_todas_las_elecciones(self):
        # revisión R4: metodo.md, english.md y el README decían «Interior, mesa a mesa» sin más; garantias.md ya distinguía 2023 (Interior) de 2011-2019 (fuente de terceros contrastada con el BOE)
        for rel, mesa in (("documentacion/documentacion_publica/docs/metodo.md", "mesa a mesa"), ("README.md", "mesa a mesa"),
                          ("documentacion/documentacion_publica/docs/english.md", "by polling station")):
            doc = " ".join(texto(rel).split())
            frases = [f for f in re.split(r"(?<=[.;])\s+|\n", doc) if mesa in f and re.search(r"Interior", f)]
            self.assertTrue(frases, rel)
            for f in frases:
                self.assertRegex(f, r"2023", f"{rel}: {f}")
            self.assertRegex(doc, r"2011 (a|to) 2019", rel)
            self.assertRegex(doc, r"BOE", rel)
            self.assertIn("Observatorio Electoral de las Naciones", doc, rel)

    def test_datos_readme_nombra_todas_las_carpetas_de_datos(self):
        doc = texto("datos/README.md")
        carpetas = sorted(p.name for p in (ROOT / "datos").iterdir() if p.is_dir())
        self.assertGreaterEqual(len(carpetas), 7)
        for c in carpetas:
            self.assertIn(f"`datos/{c}/`", doc, c)


class ReadmeDeAbiertos(unittest.TestCase):
    def test_es_la_salida_del_generador(self):
        idx = json.loads((ROOT / "datos/abiertos/INDEX.json").read_text(encoding="utf-8"))
        self.assertEqual(texto("datos/abiertos/README.md"), gda.readme(idx))

    def test_avisa_de_que_votos_totales_puede_quedar_por_debajo_y_enlaza_la_cobertura(self):
        doc = " ".join(texto("datos/abiertos/README.md").split())
        self.assertIn("votos_totales", doc)
        self.assertIn("puede quedar por debajo del total oficial", doc)
        self.assertIn("cobertura_epoca.json", doc)


class GuionDelMotor(unittest.TestCase):
    def test_remite_a_m08_corregido_y_sin_la_cifra_de_un_territorio(self):
        doc = texto("documentacion/GUION_MOTOR.md")
        self.assertNotIn(FRASE_DE_UN_TERRITORIO, doc)
        self.assertIn("M-A5-10", doc)


if __name__ == "__main__":
    unittest.main()
