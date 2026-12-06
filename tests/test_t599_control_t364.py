"""T-599 2e (D-198): `bajar_fuentes.sh` 1.3.1 EJECUTA el control de identidad antes de dejar resultados.

Árbol sintético con el script copiado, cinco contratos de T-364 (sha256 literales de las tablas simuladas), un `fuente_r2.py` simulado y una herramienta de
población simulada que escribe cinco tablas (una puede salir distinta). Con tablas iguales a las del contrato: exit 0 y tablas en la carpeta destino; con una
distinta: exit 1, aviso D-198 y NINGUNA tabla ni informe en la carpeta destino (ni restos temporales).
"""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "docs/ESTUDIOS/T365_HISTORICO_POR_EPOCA/bajar_fuentes.sh"
EPOCAS = ["2011-11", "2015-12", "2016-06", "2019-04", "2019-11"]
CONTENIDO = {"seccionado_2020.zip": b"s20", "seccionado_2015.zip": b"s15", "seccionado_2016.zip": b"s16", "seccionado_2019.zip": b"s19",
             "30832.csv": b"atlas", "indicadores_seccion_censal_csv.zip": b"censo", "29005.csv": b"padron", "22.json": b"votos"}

STUB_R2 = """#!/usr/bin/env python3
import os, shutil, sys
from pathlib import Path
shutil.copy(Path(os.environ["STUB_R2_DIR"]) / sys.argv[2], sys.argv[3])
"""
STUB_TABLAS = """#!/usr/bin/env python3
import os, sys
from pathlib import Path
a = sys.argv
d = Path(a[a.index("--salida") + 1])
for e in %r:
    texto = "tabla " + e + (" ALTERADA" if os.environ.get("STUB_ALTERA") == e else "")
    (d / f"poblacion_seccion_{e}.csv").write_text(texto, encoding="utf-8")
(d / "informe_provincias.csv").write_text("informe", encoding="utf-8")
""" % (EPOCAS,)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _tabla(e: str) -> bytes:
    return ("tabla " + e).encode()


class ControlT364(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        t = Path(self._t.name)
        self.raiz, self.r2, self.tmp = t / "raiz", t / "r2", t / "tmp"
        for d in ("docs/ESTUDIOS/T365_HISTORICO_POR_EPOCA", "docs/ESTUDIOS/T357_PADRON_SECCION_2011_2020", "docs/ESTUDIOS/T364_POBLACION_SECCION_INTERPOLADA",
                  "configuracion/historico_epoca", "herramientas", "orchestracion"):
            (self.raiz / d).mkdir(parents=True)
        self.r2.mkdir()
        self.tmp.mkdir()
        shutil.copy(SCRIPT, self.raiz / "docs/ESTUDIOS/T365_HISTORICO_POR_EPOCA/bajar_fuentes.sh")
        (self.raiz / "herramientas/fuente_r2.py").write_text(STUB_R2, encoding="utf-8")
        (self.raiz / "herramientas/poblacion_seccion_historica.py").write_text(STUB_TABLAS, encoding="utf-8")
        (self.raiz / "orchestracion/fuentes_r2.json").write_text(json.dumps({"fuentes": {"29005.csv": {"sha256": _sha(CONTENIDO["29005.csv"])}}}), encoding="utf-8")
        sumas = "".join(f"{_sha(CONTENIDO[f'seccionado_{y}.zip'])}  1  https://x/seccionado_{y}.zip\n" for y in (2015, 2016, 2019, 2020))
        (self.raiz / "docs/ESTUDIOS/T357_PADRON_SECCION_2011_2020/SHA256SUMS.txt").write_text(sumas, encoding="utf-8")
        for n, b in CONTENIDO.items():
            (self.r2 / n).write_bytes(b)
        for e in EPOCAS:
            c = {"seccionado": {"origen_url": "https://x/seccionado_2020.zip", "fichero": "seccionado_2020.zip", "sha256": _sha(CONTENIDO["seccionado_2020.zip"])},
                 "provincias": {"22": {"votos": {"ruta": "data/22.json", "sha256": _sha(CONTENIDO["22.json"])}}},
                 "poblacion": {"fuentes": {"30832.csv": _sha(CONTENIDO["30832.csv"]), "indicadores_seccion_censal_csv.zip": _sha(CONTENIDO["indicadores_seccion_censal_csv.zip"])},
                               "fichero": f"poblacion_seccion_{e}.csv", "sha256": _sha(_tabla(e)), "origen": "T-364b stub"}}
            (self.raiz / f"configuracion/historico_epoca/contrato_{e.replace('-', '_')}.json").write_text(json.dumps(c), encoding="utf-8")
        # curl simulado: sirve 22.json (los votos no van por R2)
        self.bin = t / "bin"
        self.bin.mkdir()
        (self.bin / "curl").write_text('#!/usr/bin/env bash\nwhile [[ $# -gt 0 ]]; do case "$1" in -o) out="$2"; shift 2;; -w) shift 2;; -*) shift;; *) shift;; esac; done\n'
                                        'printf votos > "$out"; printf 200\n', encoding="utf-8")
        (self.bin / "curl").chmod(0o755)

    def correr(self, altera=None):
        env = {**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}", "STUB_R2_DIR": str(self.r2), "TMPDIR": str(self.tmp)}
        if altera:
            env["STUB_ALTERA"] = altera
        destino = self.raiz / "fuentes"
        r = subprocess.run(["bash", str(self.raiz / "docs/ESTUDIOS/T365_HISTORICO_POR_EPOCA/bajar_fuentes.sh"), "2019-11", "22", str(destino)],
                           capture_output=True, text=True, env=env)
        return r, destino

    def test_tablas_iguales_a_las_de_t364_pasan_y_quedan_en_destino(self):
        r, d = self.correr()
        self.assertEqual(r.returncode, 0, r.stderr)
        for e in EPOCAS:
            self.assertEqual((d / f"poblacion_seccion_{e}.csv").read_bytes(), _tabla(e))
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_una_tabla_distinta_para_antes_de_dejar_resultados(self):
        for e in ("2011-11", "2016-06", "2019-11"):  # la de la elección bajada y otras que ya no se miraban
            with self.subTest(alterada=e):
                shutil.rmtree(self.raiz / "fuentes", ignore_errors=True)
                r, d = self.correr(altera=e)
                self.assertEqual(r.returncode, 1)
                self.assertIn("ERROR control D-198", r.stderr)
                self.assertIn(f"poblacion_seccion_{e}.csv", r.stderr)
                self.assertIn("PARAR e informar", r.stderr)
                self.assertEqual(sorted(p.name for p in d.glob("poblacion_seccion_*.csv")) + sorted(p.name for p in d.glob("informe_*.csv")), [])
                self.assertEqual(list(self.tmp.iterdir()), [])  # sin restos temporales


if __name__ == "__main__":
    unittest.main()
