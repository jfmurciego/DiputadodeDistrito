"""T-515 (C-7): una sola regla por asunto entre skills y CLAUDE.md; tope de tamaño de CLAUDE.md y reglas."""
from __future__ import annotations

import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
SKILLS = RAIZ / ".claude" / "skills"
REGLAS = RAIZ / ".claude" / "rules"
TOPE_CLAUDE_MD = 8 * 1024
TOPE_REGLA = 12 * 1024
# Reglas que ya superaban el tope al crear el test: no pueden crecer (se parten en tareas aparte).
REGLAS_SOBREDIMENSIONADAS = {"workflows.md": 49396, "contratos.md": 20957}  # P21 (M-A2-10, 18-12-2026): +88 B de contratos.md, el rango provincial medido del contraste padrón/oficial (dato, no criterio); T-754: +84 B cada una por el prefijo motor/; T-762: +192 y +7 B por pruebas/, +8 B por web/visor/v2, +88 y +64 B por archivo/legacy (solo rutas)

# (skill, frase vetada): cada una era la mitad de una contradicción de C-7.
VETADAS = (
    ("planificador", "lo escribe el Coordinador"),
    ("publicar-visor", "Una línea al planificador"),
    ("implementador", "avisa al planificador"),
    ("revisar-pr", "antes de que la fusione el propietario"),
    ("presupuesto", "Sonnet por defecto"),
    ("disenar-agente", "PENDING"),
    ("disenar-agente", "IN_FLIGHT"),
    ("disenar-agente", "UNKNOWN"),
    ("disenar-agente", "ni prompts maestros residentes (coste"),
    ("operador", "lanzadores-mac"),
    ("diagnosticar-run", "Mac del propietario"),
    ("diagnosticar-run", "regenera con el contrato temporal"),
)
OBLIGADAS = (
    ("publicar-visor", "Una línea al Coordinador"),
    ("implementador", "avisa al Coordinador"),
    ("cierre-sesion", "no abras rama ni PR"),
    ("disenar-agente", "ESPERA_APROBACIÓN"),
    ("operador", "Ya no hace falta el Mac"),
    ("operador", "ejecucion-00-visor.md"),
    ("lanzar-campana", "ejecucion-00-visor.md"),  # T-591a-3c: lanzar-00 se retiró con la 00
    ("publicar-visor", "ejecucion-00-visor.md"),
    ("presupuesto", "solo con la frase del propietario"),
    ("diagnosticar-run", "con frase del propietario"),
)


def skill(nombre: str) -> str:
    return (SKILLS / nombre / "SKILL.md").read_text(encoding="utf-8")


class CoherenciaSkills(unittest.TestCase):
    def test_frases_vetadas_ausentes(self):
        for nombre, frase in VETADAS:
            self.assertNotIn(frase, skill(nombre), f"{nombre}: «{frase}»")

    def test_frases_unicas_presentes(self):
        for nombre, frase in OBLIGADAS:
            self.assertIn(frase, skill(nombre), f"{nombre}: «{frase}»")

    def test_solo_el_planificador_edita_el_plan(self):
        # control negativo: ningún otro rol se atribuye la edición de PLAN.md
        for nombre in ("coordinador", "operador"):
            self.assertIn("PLAN.md", skill(nombre), nombre)
            self.assertRegex(skill(nombre), r"(no edites|No hace:[^\n]*edición de|editar código[^\n]*`PLAN.md`)", nombre)


class TamanoMemoria(unittest.TestCase):
    def test_claude_md_bajo_8_kb(self):
        n = len((RAIZ / "CLAUDE.md").read_bytes())
        self.assertLessEqual(n, TOPE_CLAUDE_MD, f"CLAUDE.md pesa {n} B (tope {TOPE_CLAUDE_MD})")

    def test_reglas_bajo_12_kb(self):
        for f in sorted(REGLAS.glob("*.md")):
            n = len(f.read_bytes())
            tope = max(TOPE_REGLA, REGLAS_SOBREDIMENSIONADAS.get(f.name, 0))
            self.assertLessEqual(n, tope, f"{f.name} pesa {n} B (tope {tope})")

    def test_exenciones_no_sobran(self):
        for nombre, tam in REGLAS_SOBREDIMENSIONADAS.items():
            actual = len((REGLAS / nombre).read_bytes())
            self.assertGreater(actual, TOPE_REGLA, f"{nombre} ya cabe: quita la exención")
            self.assertLessEqual(actual, tam, nombre)


if __name__ == "__main__":
    unittest.main()
