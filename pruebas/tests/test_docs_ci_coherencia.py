"""PROYECTO: Diputado de Distrito
PRUEBA: la documentación operativa no describe lo que ningún workflow hace, y el runbook de CI cita cosas que existen.
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: auditoría M-A7-15 (H-A7-08, H-A7-19). Dos documentos de ORQUESTACION decían que el repositorio menciona a `@jfmurciego` en el «issue #5» al terminar
  cada workflow (ningún workflow lo hace) y `documentacion/autorizaciones/README.md` hablaba de un clic de aprobación en `produccion`, sin revisor desde D-127.
QUÉ COMPRUEBA, sin red (contra el árbol versionado):
  (a) ningún documento vivo (`documentacion/`, `.claude/`, `CLAUDE.md`, `README.md`) menciona «issue #5» si ningún workflow lo implementa; no se miran el historial
      (`documentacion/registro/`, `documentacion/REGISTRO_DE_CAMBIOS.md`) ni las fichas de autorización ya firmadas (`documentacion/autorizaciones/AAAA-MM-DD_*.md`);
  (b) ninguno pide «el clic de `produccion`» ni «la aprobación del entorno `produccion`» mientras la regla vigente diga que `produccion` no tiene revisor (D-127);
  (c) `documentacion/RUNBOOK_CI.md`: una página, las seis secciones, un «Avisa:» con un rol de CLAUDE.md en cada una, y todo lo que cita existe (rutas, skills, jobs).
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]
WORKFLOWS = RAIZ / ".github" / "workflows"
RUNBOOK = RAIZ / "documentacion" / "RUNBOOK_CI.md"
ROLES = ("propietario", "planificador", "Coordinador", "Operador")
SECCIONES = ("`main` en rojo", "Campaña atascada", "Robot caído", "Tope de gasto", "Rotación de secretos", "Dependabot fallido")
TOPE_LINEAS_RUNBOOK = 80  # «una página»

ISSUE_5 = re.compile(r"issue #5\b", re.I)
CLIC_PRODUCCION = re.compile(r"clic de\s+(?:la\s+)?(?:aprobaci[oó]n de\s+)?[`«\"']?produccion|aprobaci[oó]n del entorno\s+[`«\"']?produccion", re.I)
# Lo que haría falta en un workflow para que «issue #5» fuese verdad: escribir en esa issue.
IMPLEMENTA_ISSUE_5 = re.compile(r"issues/5\b|issue[_ -]number:\s*5\b|gh issue (?:comment|edit|view)\s+5\b", re.I)
FICHA_FIRMADA = re.compile(r"^\d{4}-\d{2}-\d{2}_.+\.md$")


def documentos_vivos() -> list[Path]:
    salida = [RAIZ / "CLAUDE.md", RAIZ / "README.md"]
    for base in (RAIZ / "documentacion", RAIZ / ".claude"):
        for f in sorted(base.rglob("*.md")):
            rel = f.relative_to(RAIZ).as_posix()
            if rel.startswith("documentacion/registro/") or rel == "documentacion/REGISTRO_DE_CAMBIOS.md":
                continue  # historial
            if rel.startswith("documentacion/autorizaciones/") and FICHA_FIRMADA.match(f.name):
                continue  # ficha ya firmada: registro de lo que se autorizó ese día
            salida.append(f)
    return salida


def hallazgos(patron: re.Pattern, documentos) -> list[str]:
    malos = []
    for f in documentos:
        for n, linea in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if patron.search(linea):
                malos.append(f"{f.relative_to(RAIZ).as_posix()}:{n}: {linea.strip()[:90]}")
    return malos


def algun_workflow_implementa_issue_5() -> bool:
    return any(IMPLEMENTA_ISSUE_5.search(f.read_text(encoding="utf-8")) for f in WORKFLOWS.glob("*.yml"))


class SinPromesasQueNingunWorkflowCumple(unittest.TestCase):
    def test_ningun_documento_menciona_el_issue_5(self):
        if algun_workflow_implementa_issue_5():
            return  # un workflow ya escribe en el issue #5: la mención sería cierta y esta prohibición ya no rige
        self.assertEqual(hallazgos(ISSUE_5, documentos_vivos()), [])

    def test_ningun_documento_pide_el_clic_de_produccion_si_el_entorno_no_tiene_revisor(self):
        regla = (RAIZ / ".claude/rules/workflows.md").read_text(encoding="utf-8")
        guia = (RAIZ / "documentacion/GUIA_AJUSTES_GITHUB.md").read_text(encoding="utf-8")
        # premisa (D-127): si alguien vuelve a poner revisor a `produccion`, esta prueba obliga a revisar los documentos
        self.assertIn("sin efecto de aprobación", regla)
        self.assertIn("no pongas revisor", guia)
        self.assertEqual(hallazgos(CLIC_PRODUCCION, documentos_vivos()), [])

    def test_los_controles_detectan_las_frases_viejas(self):
        self.assertTrue(ISSUE_5.search("publica una mención en el issue #5 al terminar"))
        self.assertTrue(ISSUE_5.search("un comentario en la issue #5"))
        self.assertFalse(ISSUE_5.search("el issue #52 y la PR #5"))
        self.assertTrue(CLIC_PRODUCCION.search("fusionar PR `no-automerge` y el clic de `produccion`."))
        self.assertTrue(CLIC_PRODUCCION.search("No sustituye la aprobación del entorno `produccion`"))
        self.assertFalse(CLIC_PRODUCCION.search("el entorno `produccion` ya no exige revisor"))
        self.assertTrue(IMPLEMENTA_ISSUE_5.search("gh issue comment 5 --body x"))
        self.assertFalse(IMPLEMENTA_ISSUE_5.search("gh issue comment 52 --body x"))

    def test_el_alcance_no_lee_el_historial_ni_las_fichas_firmadas(self):
        rel = {f.relative_to(RAIZ).as_posix() for f in documentos_vivos()}
        self.assertIn("documentacion/autorizaciones/README.md", rel)
        self.assertIn("documentacion/RUNBOOK_CI.md", rel)
        self.assertFalse([r for r in rel if r.startswith("documentacion/registro/")])
        self.assertFalse([r for r in rel if re.match(r"documentacion/autorizaciones/\d{4}-", r)])


class RunbookDeCI(unittest.TestCase):
    def setUp(self):
        self.texto = RUNBOOK.read_text(encoding="utf-8")

    def test_una_pagina_con_las_seis_secciones(self):
        self.assertLessEqual(len(self.texto.splitlines()), TOPE_LINEAS_RUNBOOK)
        titulos = re.findall(r"(?m)^## \d+\. (.+)$", self.texto)
        self.assertEqual(len(titulos), len(SECCIONES), titulos)
        for esperado in SECCIONES:
            self.assertTrue(any(esperado in t for t in titulos), f"falta la sección «{esperado}»")

    def test_cada_seccion_dice_a_quien_avisar(self):
        for cuerpo in re.split(r"(?m)^## ", self.texto)[1:]:
            avisa = re.findall(r"(?m)^- Avisa: (.+)$", cuerpo)
            self.assertEqual(len(avisa), 1, cuerpo.splitlines()[0])
            self.assertTrue(any(r in avisa[0] for r in ROLES), f"{cuerpo.splitlines()[0]}: sin un rol de CLAUDE.md en «{avisa[0]}»")

    def test_todo_lo_que_cita_existe(self):
        rutas = set(re.findall(r"(?<![\w/.-])((?:motor|pruebas|documentacion|operacion|web|archivo)/[\w./-]*\w/?)", self.texto))
        rutas |= set(re.findall(r"(?<![\w/.-])(\.(?:github|claude)/[\w./-]*\w/?)", self.texto))
        self.assertGreater(len(rutas), 10)
        for r in sorted(rutas):
            self.assertTrue((RAIZ / r).exists(), f"el runbook cita {r} y no existe")
        for skill in re.findall(r"skill `([a-z-]+)`", self.texto):
            self.assertTrue((RAIZ / ".claude/skills" / skill / "SKILL.md").is_file(), f"skill {skill}")
        reglas = (RAIZ / ".claude/rules/workflows.md").read_text(encoding="utf-8")
        for leccion in ("Campañas y `main` (11-14)", "Fusión en campaña (11-15/16)", "Secretos de la app de registro", "T-392"):
            self.assertIn(leccion, self.texto, leccion)  # el runbook las cita...
            self.assertIn(leccion, reglas, leccion)  # ...y siguen en la regla

    def test_los_jobs_y_pasos_que_cita_existen(self):
        p90 = yaml.safe_load((WORKFLOWS / "p90-automatico.yml").read_text(encoding="utf-8"))
        for job in ("catalogo", "resultados", "numeracion", "estado_vivo", "metricas", "aviso_nocturna"):
            self.assertIn(job, p90["jobs"], f"el runbook cita el job {job} de p90-automatico.yml")
        p00 = yaml.safe_load((WORKFLOWS / "p00-campana.yml").read_text(encoding="utf-8"))
        pasos = [s.get("name", "") for j in p00["jobs"].values() for s in (j.get("steps") or [])]
        self.assertTrue(any(n.startswith("Una campaña a la vez") for n in pasos))
        self.assertTrue(any(n.startswith("CI de main") for n in pasos))

    def test_no_promete_lo_que_la_regla_niega(self):
        self.assertEqual(hallazgos(ISSUE_5, [RUNBOOK]) + hallazgos(CLIC_PRODUCCION, [RUNBOOK]), [])


if __name__ == "__main__":
    unittest.main()
