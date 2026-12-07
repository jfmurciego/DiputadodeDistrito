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
f = Path(os.environ["STUB_R2_DIR"]) / sys.argv[2]
if not f.is_file():
    sys.exit(3)  # sin objeto en R2 (como fuente_r2.py)
shutil.copy(f, sys.argv[3])
"""
STUB_TABLAS = """#!/usr/bin/env python3
import modulo_de_usuario  # 1.3.4: como shapely en el runner, solo está en el sitio del usuario (python3 -I no lo ve)
import os, sys
from pathlib import Path
a = sys.argv
d = Path(a[a.index("--salida") + 1])
for e in %r:
    texto = "tabla " + e + (" ALTERADA" if e in os.environ.get("STUB_ALTERA", "").split(",") else "")
    (d / f"poblacion_seccion_{e}.csv").write_text(texto, encoding="utf-8")
if os.environ.get("STUB_INFORME_ROTO"):
    (d / "informe_provincias.csv").write_text("informe", encoding="utf-8")
else:  # nuevo informe: Barcelona APARTADA en 2019-11, Madrid cambia de población, Huesca igual
    (d / "informe_provincias.csv").write_text(
        "elección,provincia,secciones,población,estado,motivo\\n"
        "2019-11,08,3613,5700000,APARTADA,0801001001: sin sucesora única (empate)\\n"
        "2019-11,28,4417,6700000,ok,\\n2019-11,22,300,220000,ok,\\n", encoding="utf-8")
""" % (EPOCAS,)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _tabla(e: str) -> bytes:
    return ("tabla " + e).encode()


class Arbol(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        t = Path(self._t.name)
        self.raiz, self.r2, self.tmp = t / "raiz", t / "r2", t / "tmp"
        for d in ("docs/ESTUDIOS/T365_HISTORICO_POR_EPOCA", "docs/ESTUDIOS/T357_PADRON_SECCION_2011_2020", "docs/ESTUDIOS/T364_POBLACION_SECCION_INTERPOLADA",
                  "configuracion/historico_epoca", "herramientas", "orchestracion"):
            (self.raiz / d).mkdir(parents=True)
        self.r2.mkdir()
        sitio = subprocess.run(["python3", "-c", "import site;print(site.getusersitepackages())"], capture_output=True, text=True,
                               env={**os.environ, "PYTHONUSERBASE": str(t / "usuario")}).stdout.strip()
        Path(sitio).mkdir(parents=True)
        (Path(sitio) / "modulo_de_usuario.py").write_text("", encoding="utf-8")
        self.tmp.mkdir()
        shutil.copy(SCRIPT, self.raiz / "docs/ESTUDIOS/T365_HISTORICO_POR_EPOCA/bajar_fuentes.sh")
        (self.raiz / "herramientas/fuente_r2.py").write_text(STUB_R2, encoding="utf-8")
        (self.raiz / "herramientas/poblacion_seccion_historica.py").write_text(STUB_TABLAS, encoding="utf-8")
        (self.raiz / "orchestracion/fuentes_r2.json").write_text(json.dumps({"fuentes": {"29005.csv": {"sha256": _sha(CONTENIDO["29005.csv"]), "bytes": len(CONTENIDO["29005.csv"]),
                                                                                                "origen_url": "https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/29005.csv"}}}), encoding="utf-8")
        (self.raiz / "docs/ESTUDIOS/T364_POBLACION_SECCION_INTERPOLADA/informe_provincias.csv").write_text(
            "elección,provincia,secciones,población,estado,motivo\n2019-11,08,3613,5622654,ok,\n2019-11,28,4417,6641046,ok,\n2019-11,22,300,220000,ok,\n", encoding="utf-8")
        sumas = "".join(f"{_sha(CONTENIDO[f'seccionado_{y}.zip'])}  1  https://x/seccionado_{y}.zip\n" for y in (2015, 2016, 2019, 2020))
        (self.raiz / "docs/ESTUDIOS/T357_PADRON_SECCION_2011_2020/SHA256SUMS.txt").write_text(sumas, encoding="utf-8")
        for n, b in CONTENIDO.items():
            (self.r2 / n).write_bytes(b)
        (self.r2 / "nazioenbehatokia/data").mkdir(parents=True)  # 1.3.2: los votos van primero a R2 (clave nazioenbehatokia/<ruta>)
        (self.r2 / "nazioenbehatokia/data/22.json").write_bytes(CONTENIDO["22.json"])
        for e in EPOCAS:
            c = {"seccionado": {"origen_url": "https://x/seccionado_2020.zip", "fichero": "seccionado_2020.zip", "sha256": _sha(CONTENIDO["seccionado_2020.zip"])},
                 "provincias": {"22": {"votos": {"ruta": "data/22.json", "sha256": _sha(CONTENIDO["22.json"])}}},
                 "poblacion": {"fuentes": {"30832.csv": _sha(CONTENIDO["30832.csv"]), "indicadores_seccion_censal_csv.zip": _sha(CONTENIDO["indicadores_seccion_censal_csv.zip"])},
                               "fichero": f"poblacion_seccion_{e}.csv", "sha256": _sha(_tabla(e)), "origen": "T-364b stub"}}
            (self.raiz / f"configuracion/historico_epoca/contrato_{e.replace('-', '_')}.json").write_text(json.dumps(c), encoding="utf-8")
        # curl simulado: sirve 22.json (los votos no van por R2)
        self.bin = t / "bin"
        self.bin.mkdir()
        (self.bin / "curl").write_text('#!/usr/bin/env bash\nwhile [[ $# -gt 0 ]]; do case "$1" in -o) out="$2"; shift 2;; -w) shift 2;; -*) shift;; *) echo "$1" >> "$STUB_CURL_LOG"; shift;; esac; done\n'
                                        'printf votos > "$out"; printf 200\n', encoding="utf-8")
        (self.bin / "curl").chmod(0o755)

    def correr(self, altera=None, extra=None):
        env = {**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}", "STUB_R2_DIR": str(self.r2), "TMPDIR": str(self.tmp), "STUB_CURL_LOG": str(self.raiz / "curl.log"), "PYTHONUSERBASE": str(self.raiz.parent / "usuario")}
        if altera:
            env["STUB_ALTERA"] = altera
        env.update(extra or {})
        destino = self.raiz / "fuentes"
        destino.mkdir(exist_ok=True)
        # 1.3.4: `-E` no es `-I`: un módulo plantado en la carpeta de datos (que además es el cwd) NO debe ejecutarse; solo el del sitio del usuario
        (destino / "modulo_de_usuario.py").write_text("raise SystemExit(99)\n", encoding="utf-8")
        r = subprocess.run(["bash", str(self.raiz / "docs/ESTUDIOS/T365_HISTORICO_POR_EPOCA/bajar_fuentes.sh"), "2019-11", "22", str(destino)],
                           capture_output=True, text=True, env=env, cwd=destino)
        return r, destino

class DiagnosticoD198(Arbol):
    """1.3.5: el control compara las CINCO tablas y vuelca el diagnóstico al resumen del job; el D-198 no cambia."""

    def correr_con_resumen(self, altera=None, extra=None):
        resumen = self.raiz / "resumen.md"
        resumen.write_text("", encoding="utf-8")
        r, d = self.correr(altera=altera, extra={"GITHUB_STEP_SUMMARY": str(resumen), **(extra or {})})
        return r, d, resumen.read_text(encoding="utf-8")

    def test_dos_tablas_distintas_se_nombran_las_dos_y_el_resumen_trae_el_diagnostico(self):
        r, d, md = self.correr_con_resumen(altera="2016-06,2019-11")
        self.assertEqual(r.returncode, 1)
        for e in ("2016-06", "2019-11"):  # no se detiene en la primera
            self.assertIn(f"ERROR control D-198: poblacion_seccion_{e}.csv", r.stderr)
        self.assertEqual(sorted(p.name for p in d.glob("poblacion_seccion_*.csv")), [])  # nada se deja
        self.assertEqual(list(self.tmp.iterdir()), [])
        self.assertIn("poblacion_seccion_2016-06.csv: DISTINTA", md)
        self.assertIn("poblacion_seccion_2019-11.csv: DISTINTA", md)
        self.assertIn("poblacion_seccion_2015-12.csv: IGUAL", md)
        self.assertIn("- 2019-11 prov 08: 3613 secc, 5700000 hab | T-364: 3613 secc, 5622654 hab, estado ok | motivo: 0801001001: sin sucesora única (empate)", md)
        self.assertIn("- 2019-11 prov 28: 6700000 vs 6641046 hab (+58954), 4417 vs 4417 secc", md)  # mayor diferencia entre las ok
        self.assertIn("### Entorno", md)

    def test_tambien_si_pasa_deja_las_versiones_y_las_cinco_tablas_iguales(self):
        r, d, md = self.correr_con_resumen()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(md.count(": IGUAL"), 5)
        self.assertNotIn("DISTINTA", md)
        self.assertIn("### Entorno", md)
        self.assertEqual(sorted(p.name for p in d.glob("poblacion_seccion_*.csv")), [f"poblacion_seccion_{e}.csv" for e in EPOCAS])

    def test_un_informe_ilegible_no_cambia_el_resultado(self):
        r, d, md = self.correr_con_resumen(extra={"STUB_INFORME_ROTO": "1"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("informe de provincias no legible", md)
        r, d, md = self.correr_con_resumen(altera="2019-04", extra={"STUB_INFORME_ROTO": "1"})
        self.assertEqual(r.returncode, 1)  # el D-198 sigue parando
        self.assertIn("poblacion_seccion_2019-04.csv: DISTINTA", md)

    def test_sin_resumen_de_actions_no_escribe_nada_fuera_del_temporal(self):
        r, d = self.correr(altera="2019-11")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(sorted(p.name for p in self.raiz.parent.iterdir()), ["bin", "r2", "raiz", "tmp", "usuario"])
        self.assertEqual(list(d.glob("*.md")), [])


class ControlT364(Arbol):
    def test_tablas_iguales_a_las_de_t364_pasan_y_quedan_en_destino(self):
        r, d = self.correr()
        self.assertEqual(r.returncode, 0, r.stderr)
        for e in EPOCAS:
            self.assertEqual((d / f"poblacion_seccion_{e}.csv").read_bytes(), _tabla(e))
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_el_29005_sin_objeto_en_r2_para_sin_ir_al_ine_vivo(self):
        (self.r2 / "29005.csv").unlink()  # P76 aún no lo ha subido: rc 3
        r, d = self.correr()
        self.assertEqual(r.returncode, 1)
        self.assertIn("ERROR D-198: R2 sin 29005.csv", r.stderr)
        self.assertIn("P76", r.stderr)
        curl = (self.raiz / "curl.log")
        self.assertFalse(curl.exists() and "29005" in curl.read_text(), "no debe tocar el INE vivo para el 29005")
        self.assertFalse((d / "29005.csv").exists())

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


class ConHerramientaReal(Arbol):
    """La herramienta REAL (1.2.0) con las sumas REALES de T-364 (que fijan el 29005 antiguo, 8d568dbb…) y un 29005 de otra huella: el script debe llegar
    a la lectura de los insumos (aquí sintéticos, no válidos) sin parar antes con «sha256 distinto» (revisor de #1415)."""

    def setUp(self):
        super().setUp()
        shutil.copy(ROOT / "herramientas/poblacion_seccion_historica.py", self.raiz / "herramientas/poblacion_seccion_historica.py")
        shutil.copy(ROOT / "docs/ESTUDIOS/T364_POBLACION_SECCION_INTERPOLADA/SHA256SUMS.txt",
                    self.raiz / "docs/ESTUDIOS/T364_POBLACION_SECCION_INTERPOLADA/SHA256SUMS.txt")
        extra = "".join(f"{_sha(CONTENIDO[n])}  1  https://x/{n}\n" for n in ("30832.csv", "indicadores_seccion_censal_csv.zip"))
        f = self.raiz / "docs/ESTUDIOS/T357_PADRON_SECCION_2011_2020/SHA256SUMS.txt"
        f.write_text(f.read_text(encoding="utf-8") + extra, encoding="utf-8")

    def test_no_para_por_la_huella_antigua_del_29005_y_llega_a_leer_los_insumos(self):
        self.assertNotEqual(_sha(CONTENIDO["29005.csv"]), "8d568dbb14ba1e6cd9d5d3f7db6516842806ce3ba4bdf52938482d2adca50635")  # foto: 2026-12-06 huella histórica de T-364
        r, d = self.correr()
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("sha256 distinto", r.stderr)
        self.assertIn("ERROR:", r.stderr)  # falla después, al leer el seccionado sintético (no es un zip)
        self.assertEqual(list(d.glob("poblacion_seccion_*.csv")), [])

    def test_control_negativo_sin_la_linea_del_indice_la_herramienta_para_con_sha256_distinto(self):
        d = self.raiz / "ctl"
        d.mkdir()
        for n in ("30832.csv", "indicadores_seccion_censal_csv.zip", "29005.csv"):
            shutil.copy(self.r2 / n, d / n)
        r = subprocess.run(["python3", "-I", str(self.raiz / "herramientas/poblacion_seccion_historica.py"), "--atlas", str(d / "30832.csv"),
                            "--censo", str(d / "indicadores_seccion_censal_csv.zip"), "--oficial", str(d / "29005.csv"), "--seccionados", str(d),
                            "--sumas", str(self.raiz / "docs/ESTUDIOS/T357_PADRON_SECCION_2011_2020/SHA256SUMS.txt"),
                            str(self.raiz / "docs/ESTUDIOS/T364_POBLACION_SECCION_INTERPOLADA/SHA256SUMS.txt"), "--salida", str(d / "o")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("29005.csv: sha256 distinto", r.stderr)


if __name__ == "__main__":
    unittest.main()
