"""T-599: `bajar_fuentes.sh` 1.3.x toma las fuentes del INE de R2 antes que del INE (el runner no valida su certificado) y nunca desactiva TLS.

Árbol sintético con el script copiado, un contrato mínimo, un `fuente_r2.py` simulado (sirve de una carpeta o devuelve el código que se pida) y un `curl`
simulado que anota lo que se le pide. Valores esperados literales (nombres de fuente, URLs).
"""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "archivo/docs/ESTUDIOS/T365_HISTORICO_POR_EPOCA/bajar_fuentes.sh"


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


CONTENIDO = {"seccionado_2020.zip": b"seccionado", "30832.csv": b"atlas", "indicadores_seccion_censal_csv.zip": b"censo", "22.json": b"votos"}
TABLA = b"tabla"
VOTOS_R2 = "nazioenbehatokia/data/201911/sekzioa/22.json"

STUB_R2 = """#!/usr/bin/env python3
import os, shutil, sys
from pathlib import Path
registro = Path(os.environ["STUB_LOG"])
nombre, destino = sys.argv[2], sys.argv[3]
with registro.open("a") as f:
    f.write("R2 " + nombre + "\\n")
rc = os.environ.get("STUB_RC_" + nombre.replace(".", "_").replace("/", "_"))
if rc:
    sys.exit(int(rc))
shutil.copy(Path(os.environ["STUB_R2_DIR"]) / nombre, destino)
"""

STUB_CURL = """#!/usr/bin/env bash
# curl simulado: anota la URL y sirve el fichero con ese nombre de STUB_WEB_DIR; -k / --insecure se anota aparte
set -euo pipefail
url=""; out=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    -o) out="$2"; shift 2;;
    -w) shift 2;;
    -k|--insecure) echo "INSEGURO" >> "$STUB_LOG"; shift;;
    -*) shift;;
    *) url="$1"; shift;;
  esac
done
echo "CURL $url" >> "$STUB_LOG"
f="$STUB_WEB_DIR/$(basename "$url")"
if [[ -f "$f" ]]; then cp "$f" "$out"; printf 200; else : > "$out"; printf 404; fi
"""

STUB_TABLA = """#!/usr/bin/env python3
import modulo_de_usuario  # 1.3.4: como shapely en el runner, solo está en el sitio del usuario (python3 -I no lo ve)
import sys
from pathlib import Path
a = sys.argv
Path(a[a.index("--tabla") + 1]).write_bytes(b"tabla")
"""


class BajarFuentes(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.raiz = Path(self._t.name) / "raiz"
        (self.raiz / "archivo/docs/ESTUDIOS/T365_HISTORICO_POR_EPOCA").mkdir(parents=True)
        (self.raiz / "motor/configuracion/historico_epoca").mkdir(parents=True)
        (self.raiz / "motor/herramientas").mkdir(parents=True)
        shutil.copy(SCRIPT, self.raiz / "archivo/docs/ESTUDIOS/T365_HISTORICO_POR_EPOCA/bajar_fuentes.sh")
        contrato = {
            "seccionado": {"origen_url": "https://www.ine.es/prodyser/cartografia/seccionado_2020.zip", "fichero": "seccionado_2020.zip",
                           "sha256": _sha(CONTENIDO["seccionado_2020.zip"])},
            "provincias": {"22": {"votos": {"ruta": "data/201911/sekzioa/22.json", "sha256": _sha(CONTENIDO["22.json"])}}},
            "poblacion": {"fuentes": {"30832.csv": _sha(CONTENIDO["30832.csv"]),
                                      "indicadores_seccion_censal_csv.zip": _sha(CONTENIDO["indicadores_seccion_censal_csv.zip"])},
                          "fichero": "poblacion_seccion_2019-11.csv", "sha256": _sha(TABLA), "origen": "T-358 (stub)"}}
        (self.raiz / "motor/configuracion/historico_epoca/contrato_2019_11.json").write_text(json.dumps(contrato), encoding="utf-8")
        (self.raiz / "motor/herramientas/fuente_r2.py").write_text(STUB_R2, encoding="utf-8")
        (self.raiz / "motor/herramientas/poblacion_seccion_historica.py").write_text(STUB_TABLA, encoding="utf-8")
        self.bin = Path(self._t.name) / "bin"
        self.bin.mkdir()
        (self.bin / "curl").write_text(STUB_CURL, encoding="utf-8")
        (self.bin / "curl").chmod(0o755)
        self.r2 = Path(self._t.name) / "r2"
        self.web = Path(self._t.name) / "web"
        for d in (self.r2, self.web):
            d.mkdir()
        for n, b in CONTENIDO.items():
            (self.r2 / n).write_bytes(b)
            (self.web / n).write_bytes(b)
        (self.r2 / VOTOS_R2).parent.mkdir(parents=True)  # 1.3.2: los votos van primero a R2 (clave nazioenbehatokia/<ruta>)
        (self.r2 / VOTOS_R2).write_bytes(CONTENIDO["22.json"])
        self.base_usuario = Path(self._t.name) / "usuario"  # pip del runner instala en el sitio del usuario
        sitio = subprocess.run(["python3", "-c", "import site;print(site.getusersitepackages())"], capture_output=True, text=True,
                               env={**os.environ, "PYTHONUSERBASE": str(self.base_usuario)}).stdout.strip()
        Path(sitio).mkdir(parents=True)
        (Path(sitio) / "modulo_de_usuario.py").write_text("", encoding="utf-8")
        self.log = Path(self._t.name) / "log.txt"
        self.log.write_text("", encoding="utf-8")

    def correr(self, **extra_env):
        env = {**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}", "STUB_LOG": str(self.log), "STUB_R2_DIR": str(self.r2),
               "STUB_WEB_DIR": str(self.web), "PYTHONUSERBASE": str(self.base_usuario), **extra_env}
        r = subprocess.run(["bash", str(self.raiz / "archivo/docs/ESTUDIOS/T365_HISTORICO_POR_EPOCA/bajar_fuentes.sh"), "2019-11", "22", str(self.raiz / "fuentes")],
                           capture_output=True, text=True, env=env)
        return r, self.log.read_text(encoding="utf-8").splitlines()

    def test_con_r2_no_se_toca_el_ine(self):
        r, log = self.correr()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([l for l in log if l.startswith("R2 ")], ["R2 seccionado_2020.zip", "R2 " + VOTOS_R2, "R2 30832.csv", "R2 indicadores_seccion_censal_csv.zip"])
        self.assertEqual([l for l in log if l.startswith("CURL")], [])  # ni el INE ni el sitio vivo del Observatorio
        self.assertTrue((self.raiz / "fuentes/seccionado_2020.zip").is_file())

    def test_r2_sin_objeto_prueba_el_ine_con_la_misma_url(self):
        r, log = self.correr(STUB_RC_seccionado_2020_zip="3")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("CURL https://www.ine.es/prodyser/cartografia/seccionado_2020.zip", log)
        self.assertIn("R2 sin seccionado_2020.zip", r.stderr)

    def test_huella_distinta_en_r2_falla_cerrado_sin_probar_el_ine(self):
        r, log = self.correr(STUB_RC_seccionado_2020_zip="53")
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("CURL https://www.ine.es/prodyser/cartografia/seccionado_2020.zip", log)
        self.assertIn("ERROR R2 seccionado_2020.zip (rc 53)", r.stderr)

    def test_un_objeto_de_r2_con_otro_contenido_que_el_del_contrato_se_rechaza(self):
        (self.r2 / "30832.csv").write_bytes(b"otro contenido")
        r, _ = self.correr()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ERROR sha256", r.stderr)

    def test_votos_sin_objeto_en_r2_prueban_el_sitio_vivo_y_su_huella_distinta_para(self):
        r, log = self.correr(STUB_RC_nazioenbehatokia_data_201911_sekzioa_22_json="3")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("CURL https://nazioenbehatokia.eus/data/201911/sekzioa/22.json", log)
        shutil.rmtree(self.raiz / "fuentes")
        (self.web / "22.json").write_bytes(b"otro contenido del sitio vivo")  # el caso nac22 del ensayo 47720959235
        r, _ = self.correr(STUB_RC_nazioenbehatokia_data_201911_sekzioa_22_json="3")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ERROR sha256", r.stderr)

    def test_votos_con_huella_distinta_en_r2_fallan_cerrado_sin_probar_el_sitio_vivo(self):
        r, log = self.correr(STUB_RC_nazioenbehatokia_data_201911_sekzioa_22_json="53")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual([l for l in log if l.startswith("CURL")], [])

    def test_nunca_se_desactiva_tls(self):
        texto = SCRIPT.read_text(encoding="utf-8")
        self.assertNotRegex(texto, r"curl[^\n]*\s(-k|--insecure)\b")
        _, log = self.correr()
        self.assertNotIn("INSEGURO", log)

    def test_el_29005_va_a_r2_con_la_huella_del_indice_y_el_control_para_con_aviso(self):
        """T-599 2e (D-198): sin huella fija en el script; el 29005 sale del índice y de R2; una tabla distinta de T-364 para y avisa."""
        texto = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("8d568dbb", texto)
        self.assertIn("['fuentes']['29005.csv']['sha256']", texto)
        self.assertRegex(texto, r'29005\.csv "\$D/29005\.csv" "\$SHA29005" 29005\.csv')
        self.assertIn("D-198: PARAR e informar", texto)
        self.assertIn("VERSIÓN: 1.3.7", texto)
        self.assertIn("ANTERIOR: archivo/legacy/bajar_fuentes_t365_v1.3.5_20261207.sh", texto)


if __name__ == "__main__":
    unittest.main()
