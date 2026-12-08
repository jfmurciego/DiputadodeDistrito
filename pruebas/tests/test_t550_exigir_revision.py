"""Pruebas de motor/herramientas/exigir_revision.py (T-550, D-217).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-05 · ESTADO: candidato
CAMBIOS 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: criterio de T-550 aprobado por el propietario el 05-12 («Apruebo los criterios de T-550, T-552 y T-554 con las dos
  excepciones»), excepción a T-293: la revisión independiente es obligatoria en toda PR que toque una ruta protegida
  (gobierno de la fusión y de la CI), con o sin la etiqueta `revisar-ia`. La herramienta lo decide con la lista de ficheros
  de la PR; el enganche en el workflow es una PR posterior.
Los valores esperados son literales (rutas y decisiones), no recalculados con el código.
"""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from herramientas import decidir_auto_merge as dam
from herramientas import exigir_revision as er


def f(*rutas: str, **extra) -> list[dict]:
    return [dict({"filename": r}, **extra) for r in rutas]


class ExigirRevision(unittest.TestCase):
    def test_un_workflow_exige_revision(self):
        r = er.decidir(f(".github/workflows/p90-automatico.yml"))
        self.assertTrue(r["revision_obligatoria"])
        self.assertEqual(r["rutas"], [".github/workflows/p90-automatico.yml"])

    def test_cada_ruta_que_gobierna_la_fusion_exige_revision(self):
        for ruta in (".claude/hooks/rol_herramientas.py", ".claude/settings.json", ".claude/agents/revisor.md",
                     ".github/CODEOWNERS", "motor/herramientas/decidir_auto_merge.py", "motor/herramientas/exigir_revision.py",
                     "motor/configuracion/controles_obligatorios.yaml", "pruebas/tests/test_auto_merge.py",
                     "pruebas/tests/test_t550_exigir_revision.py", "pruebas/tests/test_t550_enganche_revisor.py"):
            with self.subTest(ruta=ruta):
                self.assertTrue(er.decidir(f(ruta))["revision_obligatoria"])

    def test_una_pr_de_documentacion_no_la_exige(self):
        r = er.decidir(f("documentacion/registro/x.md", "pruebas/tests/test_otro.py", ".claude/skills/x/SKILL.md"))
        self.assertFalse(r["revision_obligatoria"])
        self.assertEqual(r["rutas"], [])

    def test_renombrar_desde_una_ruta_protegida_la_exige(self):
        r = er.decidir([{"filename": "docs/x.yml", "previous_filename": ".github/workflows/p40-publicacion.yml"}])
        self.assertTrue(r["revision_obligatoria"])

    def test_sin_lista_o_ilegible_exige_revision(self):
        for malo in (None, [], "x", {"a": 1}, [{"sin_nombre": 1}]):
            with self.subTest(malo=malo):
                r = er.decidir(malo)
                self.assertTrue(r["revision_obligatoria"])
                self.assertIn("lista", r["motivo"])

    def test_la_etiqueta_no_la_evita(self):
        # Con o sin `revisar-ia` el resultado es el mismo: la decisión solo mira los ficheros.
        self.assertTrue(er.decidir(f(".github/workflows/a.yml"), etiquetas=["revisar-ia"])["revision_obligatoria"])
        self.assertTrue(er.decidir(f(".github/workflows/a.yml"), etiquetas=[])["revision_obligatoria"])
        self.assertFalse(er.decidir(f("docs/a.md"), etiquetas=["no-automerge"])["revision_obligatoria"])

    def test_una_sola_fuente_de_rutas_con_la_fusion_automatica(self):
        self.assertIs(er.RUTAS_PROTEGIDAS, dam.RUTAS_PROTEGIDAS)
        for nueva in ("motor/herramientas/exigir_revision.py", "pruebas/tests/test_t550_exigir_revision.py", "pruebas/tests/test_t550_enganche_revisor.py"):
            self.assertIn(nueva, dam.RUTAS_PROTEGIDAS)

    def test_cli_imprime_una_linea_json_y_sale_0(self):
        d = Path(tempfile.mkdtemp())
        p = d / "files.json"
        p.write_text(json.dumps(f(".github/workflows/p10-fuentes.yml")), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = er.main(["--ficheros", str(p)])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out.getvalue())["revision_obligatoria"], True)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = er.main(["--ficheros", str(d / "no_existe.json")])
        self.assertEqual((rc, json.loads(out.getvalue())["revision_obligatoria"]), (0, True))


if __name__ == "__main__":
    unittest.main()
