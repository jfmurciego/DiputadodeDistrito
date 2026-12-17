"""T-695: ningún workflow lista los artefactos de un run sin nombre ni paginación completa (con >100 se pierde el buscado)."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

WF = Path(__file__).resolve().parents[2] / ".github" / "workflows"
LLAMADA = re.compile(r'gh api[^\n]*?actions/(?:runs/[^/\s"]+/)?artifacts\?[^\n]*')


class ListadosDeArtefactos(unittest.TestCase):
    def test_todo_listado_va_por_nombre_o_paginado(self):
        sueltos = []
        for f in sorted(WF.glob("*.yml")):
            for n, linea in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                if linea.lstrip().startswith("#"):
                    continue
                for m in LLAMADA.finditer(linea):
                    llamada = m.group(0)
                    if "name=" in llamada or "--paginate" in llamada:
                        continue
                    sueltos.append(f"{f.name}:{n}")
        self.assertEqual([], sueltos, "listado de artefactos sin ?name= ni --paginate")

    def test_sitios_corregidos_piden_su_nombre(self):
        esperados = {
            "../actions/puerta-validacion/action.yml": ("artifacts?name=$ARTIFACT_NAME&", "artifacts?name=$audit_name&"),  # T-655
            "p40-publicacion.yml": ("artifacts?name=$2&", "artifacts?name=$nombre&"),
            "p70-archivo.yml": ("artifacts?name=$n&",),  # T-598b (P70 1.4.0): el M08, la auditoría y el informe, cada uno por su nombre
        }
        for nombre, trozos in esperados.items():
            texto = (WF / nombre).read_text(encoding="utf-8")
            for t in trozos:
                self.assertIn(t, texto, f"{nombre}: falta {t}")


if __name__ == "__main__":
    unittest.main()
