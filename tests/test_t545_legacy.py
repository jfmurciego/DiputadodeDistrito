"""T-545: gobernanza ligera de legacy/. La regla no cuesta árbol por semana y ninguna cita viva apunta a un hueco."""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RX = re.compile(r"legacy/[\w./\-]+\.(?:py|md|yml|yaml|json|csv|cff|txt|sh|html|js|css)\b")
SALTAR = ("legacy/", "docs/registro/", "docs/AUDITORIAS/", "docs/REGISTRO_DE_CAMBIOS.md", "tests/fixtures/")


# Rotas ya en main antes de T-545 (informe T-509, D-2); corregirlas exige subir la VERSIÓN del fichero citante.
ROTAS_PREVIAS = {"legacy/herramientas/evaluar_preparacion_territorial_v1.1.0.py"}


def _ls(*args):
    return [x for x in subprocess.check_output(["git", "ls-files", "-z", *args], cwd=ROOT, text=True).split("\0") if x]


class LegacyLigero(unittest.TestCase):
    def test_indice_de_retirados_no_contiene_ficheros_presentes(self):
        presentes = set(_ls("legacy"))
        filas = [l.split("\t") for l in (ROOT / "legacy/INDICE_RETIRADOS.tsv").read_text(encoding="utf-8").splitlines()
                 if l and not l.startswith("#")]
        self.assertGreater(len(filas), 1000)
        for sha, tam, ruta in filas:
            self.assertRegex(sha, r"^[0-9a-f]{64}$")
            self.assertNotIn(ruta, presentes, ruta)

    def test_citas_vivas_a_legacy_apuntan_a_ficheros_existentes(self):
        presentes = set(_ls("legacy"))
        _ = {l.split("\t")[2] for l in (ROOT / "legacy/INDICE_RETIRADOS.tsv").read_text(encoding="utf-8").splitlines()
                     if l and not l.startswith("#")}
        malas = []
        for f in _ls():
            if f.startswith(SALTAR):
                continue
            try:
                texto = (ROOT / f).read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            cab = "\n".join(l for l in texto[:5000].splitlines() if re.match(r"\s*(?:#\s*)?(?:\*\*)?anterior", l, re.I))
            for ruta in set(RX.findall(cab)):
                if ruta not in presentes and ruta not in ROTAS_PREVIAS:
                    malas.append(f"{f} -> {ruta}")
        self.assertEqual(malas, [], "cabecera ANTERIOR que apunta a un fichero ausente de legacy")

    def test_legacy_no_vuelve_a_crecer_con_copias_del_registro(self):
        copias = [p for p in _ls("legacy/docs") if "REGISTRO_DE_CAMBIOS_v" in p]
        self.assertLessEqual(len(copias), 2, copias[:3])


if __name__ == "__main__":
    unittest.main()
