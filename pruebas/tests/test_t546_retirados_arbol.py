"""T-546 (D1): binarios y copias fuera del árbol, con índice sha256 de lo retirado y topes que solo bajan.

Criterio de T-546 (informe T-509, apartado 4): árbol < 600 MB, copias exactas < 50 MB y cada fichero retirado en un índice
con sha256. Este test cuida el índice (`motor/configuracion/retirados_del_arbol.tsv`) y fija dos topes que solo se bajan:
bytes de los ficheros versionados y bytes de copias exactas (mismo sha256 en más de una ruta, ficheros de 100 KB o más).
Lee el árbol versionado con git: sin git (imagen de la suite) se salta lo que lo necesita.
"""
import collections
import hashlib
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDICE = ROOT / "motor/configuracion" / "retirados_del_arbol.tsv"
MB = 1024 * 1024
# Medido tras retirar la copia de motor/territorios/aut02/inputs/partes (M-A1-09, 18-12-2026): 584 MB de árbol y 23 MB de copias exactas
# (antes 714 y 152). Solo se bajan. Objetivo del informe T-509: 600 y 50, ya alcanzado: los topes son el objetivo.
TOPE_ARBOL_MB = 600
TOPE_COPIAS_EXACTAS_MB = 50
OBJETIVO_ARBOL_MB = 600
OBJETIVO_COPIAS_EXACTAS_MB = 50
UMBRAL_COPIA = 100_000


def _filas():
    filas = []
    for linea in INDICE.read_text(encoding="utf-8").splitlines():
        if linea.strip() and not linea.startswith("#"):
            filas.append(linea.split("\t"))
    return filas


def _versionados():
    try:
        out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return [p for p in out.decode("utf-8").split("\0") if p and (ROOT / p).is_file()]


class IndiceDeRetirados(unittest.TestCase):
    def test_el_indice_esta_bien_formado(self):
        filas = _filas()
        self.assertGreater(len(filas), 0)
        rutas = set()
        for sha, tam, ruta in filas:
            with self.subTest(ruta=ruta):
                self.assertRegex(sha, r"^[0-9a-f]{64}$")
                self.assertTrue(tam.isdigit())
                self.assertNotIn(ruta, rutas, "ruta repetida")
                rutas.add(ruta)

    def test_ningun_retirado_vuelve_al_arbol(self):
        for _, _, ruta in _filas():
            with self.subTest(ruta=ruta):
                self.assertFalse((ROOT / ruta).exists(), "fichero retirado presente: quita su fila o no lo devuelvas")

    def test_el_commit_de_recuperacion_existe(self):
        commits = re.findall(r"^# commit=([0-9a-f]{40})$", INDICE.read_text(encoding="utf-8"), re.M)
        self.assertTrue(commits, "falta la línea «# commit=<sha>»")
        if _versionados() is None or not (ROOT / ".git").exists():
            self.skipTest("sin git")
        for c in commits:
            r = subprocess.run(["git", "cat-file", "-e", c + "^{commit}"], cwd=ROOT, capture_output=True)
            if r.returncode != 0:
                subprocess.run(["git", "fetch", "-q", "--depth=1", "origin", c], cwd=ROOT, capture_output=True)
                r = subprocess.run(["git", "cat-file", "-e", c + "^{commit}"], cwd=ROOT, capture_output=True)
            self.assertEqual(r.returncode, 0, f"el commit {c} desde el que se recupera lo retirado no existe")
        # Cada fila se recupera de alguno de esos commits: que el commit CONTENGA el fichero, no solo que exista.
        filas = _filas()
        entrada = "".join(f"{c}:{ruta}\n" for c in commits for _, _, ruta in filas).encode("utf-8")
        r = subprocess.run(["git", "cat-file", "--batch-check"], cwd=ROOT, input=entrada, capture_output=True, check=True)
        salida = r.stdout.decode("utf-8").splitlines()
        n = len(filas)
        faltan = [ruta for k, (_, _, ruta) in enumerate(filas)
                  if all(salida[j * n + k].endswith(" missing") for j in range(len(commits)))]
        self.assertEqual(faltan[:5], [], f"{len(faltan)} filas no están en ninguno de los commits de recuperación")


class TopesDeTamano(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ficheros = _versionados()
        if cls.ficheros is None or not (ROOT / ".git").exists():
            raise unittest.SkipTest("sin git: la imagen de la suite no trae el árbol versionado")

    def test_el_arbol_no_crece(self):
        total = sum((ROOT / p).stat().st_size for p in self.ficheros)
        self.assertLessEqual(total / MB, TOPE_ARBOL_MB,
                             f"árbol versionado {total / MB:.0f} MB, tope {TOPE_ARBOL_MB} (objetivo {OBJETIVO_ARBOL_MB})")

    def test_las_copias_exactas_no_crecen(self):
        por_tamano = collections.defaultdict(list)
        for p in self.ficheros:
            tam = (ROOT / p).stat().st_size
            if tam >= UMBRAL_COPIA:
                por_tamano[tam].append(p)
        sobrante = 0
        for tam, rutas in por_tamano.items():
            if len(rutas) > 1:
                grupos = collections.Counter(hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in rutas)
                sobrante += sum(tam * (n - 1) for n in grupos.values())
        self.assertLessEqual(sobrante / MB, TOPE_COPIAS_EXACTAS_MB,
                             f"copias exactas {sobrante / MB:.0f} MB, tope {TOPE_COPIAS_EXACTAS_MB} (objetivo {OBJETIVO_COPIAS_EXACTAS_MB})")


if __name__ == "__main__":
    unittest.main()
