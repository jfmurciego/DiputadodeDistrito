# VERSIÓN: 1.0.4
# CAMBIOS: 1.0.4 (T-747c): con `subir_fuentes_r2.py` 1.3.0 una pieza que choca con D-198 (manifiesto o fichero del release con otra huella) falla ella sola con código 3 y las demás se procesan; antes paraba todo. 1.0.3 (T-599): la copia legacy 1.1.0 solo se exige donde archivo/legacy/herramientas existe (la imagen Docker de CI no la incluye; cayó suite (1) en #1405). 1.0.2 (T-599): la lectura del release sigue en subir_fuentes_r2.py 1.2.0 (la cabecera se comprueba en test_t599_padron_29005; aquí solo la constante RELEASE_TAG). 1.0.1 (T-711): el guion del Mac pasa a 1.0.1 (id del release solo si es numérico; ANTERIOR en legacy). 1.0.0: fichero nuevo (T-691; tras la revisión independiente: variables de PowerShell que solo difieren en mayúsculas, `for` sin división de palabras en zsh, manifiesto con dos espacios, parada D-198 completa): guiones del espejo del Censo 2011 (Mac ejecutado con curl/gh falsos; Windows solo estático, PowerShell no está en la nube) y P76 leyendo el release (ensayo en seco con release y R2 simulados).
# ANTERIOR: archivo/legacy/tests/test_t691_espejo_censo2011_v1.0.3_20261206.py
"""T-691: espejo_mac.sh / espejo_windows.ps1 de archivo/docs/ESTUDIOS/T691_ESPEJO_CENSO2011 y la lectura del release en motor/herramientas/subir_fuentes_r2.py 1.1.0.

Los valores esperados de las huellas vienen del índice real (motor/orchestracion/fuentes_r2.json) o de literales de la prueba, no del código bajo prueba.
"""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import subir_fuentes_r2 as S  # noqa: E402
from tests.test_t670_subir_fuentes_r2 import CONT_A, CONT_B, CONT_C, R2Falso, Descargas, URL_A, URL_B, URL_C, indice, sha  # noqa: E402

DIR = ROOT / "archivo" / "docs" / "ESTUDIOS" / "T691_ESPEJO_CENSO2011"
SH = (DIR / "espejo_mac.sh").read_text(encoding="utf-8")
PS1 = (DIR / "espejo_windows.ps1").read_text(encoding="utf-8")
CODIGO_PS = re.sub(r"(?m)(^|\s)#[^\n]*", "", re.sub(r"(?s)<#.*?#>", "", PS1))
FUENTES = json.loads((ROOT / "motor/orchestracion" / "fuentes_r2.json").read_text(encoding="utf-8"))["fuentes"]
REALES = [FUENTES["indicadores_seccion_censal_csv.zip"], FUENTES["cartografia_censo2011_nacional.zip"]]


class GuionesContraElIndice(unittest.TestCase):
    def test_url_huella_y_bytes_son_los_del_indice_en_los_dos_guiones(self):
        for f in REALES:
            for texto in (SH, PS1):
                self.assertIn(f["origen_url"], texto)
                self.assertIn(f["sha256"], texto)
                self.assertRegex(texto, r"\b" + str(f["bytes"]) + r"\b")
            self.assertIn(f["origen_url"].rsplit("/", 1)[-1], SH)
            self.assertIn(f["origen_url"].rsplit("/", 1)[-1], PS1)

    def test_mismo_release_que_lee_p76(self):
        self.assertIn(f'TAG="{S.RELEASE_TAG}"', SH)
        self.assertIn(f"$TAG = '{S.RELEASE_TAG}'", PS1)
        self.assertIn(f"REPO=\"{S.REPOSITORIO}\"", SH)
        self.assertIn(f"$REPO = '{S.REPOSITORIO}'", PS1)

    def test_reglas_de_windows(self):
        self.assertTrue(PS1.isascii())
        self.assertIn("curl.exe", CODIGO_PS)
        self.assertNotRegex(CODIGO_PS, r"(?mi)^\s*(&\s*)?curl\s")
        self.assertNotRegex(CODIGO_PS, r"(?i)Invoke-WebRequest|Invoke-RestMethod|\biwr\b|\birm\b|\bwsl\b")
        self.assertIn("Get-FileHash", CODIGO_PS)
        self.assertIn("System.Diagnostics.ProcessStartInfo".replace("System.", ""), CODIGO_PS)  # Diagnostics.ProcessStartInfo
        self.assertIn("ASCIIEncoding", CODIGO_PS)
        self.assertIn("-H @-", CODIGO_PS)
        self.assertNotRegex(CODIGO_PS, r"Write-(Host|Output).*Token")
        self.assertIn("$sw.Write(\"Authorization: Bearer $($script:Token)\")", CODIGO_PS)  # sin WriteLine: sin salto de línea
        self.assertNotIn("WriteLine", CODIGO_PS)
        self.assertIn("api.github.com/user", CODIGO_PS)  # prueba de la cabecera antes de bajar
        self.assertIn("[switch]$SoloBajar", CODIGO_PS)
        self.assertIn("[string[]]$Pieza", CODIGO_PS)

    def test_dos_descargas_diagnostico_y_nunca_sobrescribe(self):
        for texto in (SH, PS1):
            for c in ("NO_DETERMINISTA", "HUELLA_DISTINTA_DEL_INDICE", "ASSET_DISTINTO_DEL_INDICE", "ASSET_DISTINTO_DEL_MANIFIESTO", "MANIFIESTO.json", "ESPEJO_ES_HTML"):
                self.assertIn(c, texto)
            self.assertNotRegex(texto, r"(?i)clobber|-X PATCH|-X DELETE|-X PUT|'PATCH'|'DELETE'")
        self.assertRegex(PS1, r'Bajar-Url \$p\.url "\$\{f\}\.2"')
        self.assertIn('bajar_url "$url" "$f.2"', SH)

    def test_powershell_no_distingue_mayusculas_ninguna_variable_se_repite_con_otra_grafia(self):
        # revisión de T-691: $piezas pisaba a $PIEZAS y al parámetro $Pieza
        grafias = {}
        for nombre in re.findall(r"\$([A-Za-z_]\w*)", CODIGO_PS):
            grafias.setdefault(nombre.lower(), set()).add(nombre)
        repetidas = {k: v for k, v in grafias.items() if len(v) > 1}
        self.assertEqual(repetidas, {})

    def test_el_guion_del_mac_no_depende_del_word_splitting_de_sh(self):
        # zsh no divide `$VAR` sin comillas: ningún `for x in $VAR` (sí vale `$(...)`)
        self.assertNotRegex(SH, r"(?m)\bfor \w+ in \$[A-Za-z_{]")

    def test_los_dos_guiones_tienen_cabecera_de_gobernanza(self):
        self.assertIn("VERSIÓN: 1.0.1", SH)
        self.assertIn("ANTERIOR: archivo/legacy/docs/ESTUDIOS/T691_ESPEJO_CENSO2011/espejo_mac_v1.0.0_20261203.sh", SH)
        self.assertIn("VERSION 1.0.0", PS1)
        self.assertIn("ANTERIOR: ninguna (fichero nuevo)", PS1)


FAKE_CURL = r"""#!/bin/sh
prev=""; out=""; url=""; post=0
for a in "$@"; do
  [ "$prev" = "-o" ] && out="$a"
  [ "$a" = "POST" ] && post=1
  prev="$a"; url="$a"
done
if [ "$post" = "1" ]; then
  cat > "$FAKE/stdin_last"
  printf '%s\n' "$url" >> "$FAKE/posts"
  exit 0
fi
base="${url##*/}"
n=$(cat "$FAKE/n_$base" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$FAKE/n_$base"
if [ -f "$FAKE/data_${base}_$n" ]; then cp "$FAKE/data_${base}_$n" "$out"; else cp "$FAKE/data_$base" "$out" || exit 22; fi
"""
FAKE_GH = r"""#!/bin/sh
case "$*" in
  "auth status") exit 0 ;;
  "auth token") echo tok ;;
  *"--jq .permissions.push"*) echo true ;;
  *"releases/tags/"*) echo 123 ;;
  *"releases/assets/"*) cat "$FAKE/publicado" ;;
  *"releases/123"*) cat "$FAKE/existentes" ;;
  *) echo "gh falso: no esperado: $*" >&2; exit 9 ;;
esac
"""
BASE_A, BASE_B = "indicadores_seccion_censal_csv.zip", "cartografia_censo2011_nacional.zip"
DATO_A, DATO_B = b"PK\x03\x04indicadores de prueba", b"PK\x03\x04cartografia de prueba, algo mas larga"


@unittest.skipUnless(shutil.which("shasum") and shutil.which("sh"), "hace falta shasum y sh")
class GuionMac(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.bin, self.fake, self.home = self.tmp / "bin", self.tmp / "fake", self.tmp / "home"
        for d in (self.bin, self.fake, self.home):
            d.mkdir()
        for nombre, cuerpo in (("curl", FAKE_CURL), ("gh", FAKE_GH)):
            (self.bin / nombre).write_text(cuerpo)
            (self.bin / nombre).chmod(0o755)
        texto = SH
        for f, dato, base in ((REALES[0], DATO_A, BASE_A), (REALES[1], DATO_B, BASE_B)):
            texto = texto.replace(f["origen_url"], "https://ine.falso/" + base).replace(f["sha256"], sha(dato)).replace(str(f["bytes"]), str(len(dato)))
        self.script = self.tmp / "f.sh"
        self.script.write_text(texto)
        (self.fake / f"data_{BASE_A}").write_bytes(DATO_A)
        (self.fake / f"data_{BASE_B}").write_bytes(DATO_B)
        (self.fake / "existentes").write_text("")
        (self.fake / "publicado").write_text("")
        self.nuevo = self.home / "ddd-espejo-censo2011" / "nuevo"

    SHELL = "sh"

    def correr(self, *args):
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "HOME": str(self.home), "FAKE": str(self.fake)}
        return subprocess.run([self.SHELL, str(self.script), *args], capture_output=True, text=True, env=env, timeout=60)

    def posts(self):
        p = self.fake / "posts"
        return p.read_text().split() if p.exists() else []

    def bajadas(self, base):
        p = self.fake / f"n_{base}"
        return int(p.read_text()) if p.exists() else 0

    def test_solo_bajar_dos_veces_valida_y_deja_manifiesto_sin_tocar_el_release(self):
        r = self.correr("--solo-bajar")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual((self.bajadas(BASE_A), self.bajadas(BASE_B)), (2, 2))
        self.assertEqual(self.posts(), [])
        m = json.loads((self.nuevo / "MANIFIESTO.json").read_text())
        self.assertEqual([(p["asset"], p["sha256"], p["bytes"]) for p in m["piezas"]],
                         [(BASE_A, sha(DATO_A), len(DATO_A)), (BASE_B, sha(DATO_B), len(DATO_B))])
        self.assertIn("RESUMEN PARA PEGAR EN EL CHAT", r.stdout)
        self.assertIn("== FIN ==", r.stdout)
        self.assertEqual((self.nuevo / BASE_A).read_bytes(), DATO_A)

    def test_si_las_dos_descargas_difieren_conserva_las_dos_y_escribe_diagnostico(self):
        (self.fake / f"data_{BASE_B}_2").write_bytes(DATO_B[:-1] + b"X")
        r = self.correr("--solo-bajar")
        self.assertEqual(r.returncode, 1)
        self.assertIn("NO_DETERMINISTA", r.stderr)
        self.assertEqual((self.nuevo / BASE_B).read_bytes(), DATO_B)
        self.assertEqual((self.nuevo / (BASE_B + ".2")).read_bytes(), DATO_B[:-1] + b"X")
        d = (self.nuevo / "diagnostico_NO_DETERMINISTA_cartografia.txt").read_text()
        self.assertIn("primer byte distinto", d)
        self.assertIn(sha(DATO_B), d)
        self.assertFalse((self.nuevo / "MANIFIESTO.json").exists())

    def test_huella_distinta_del_indice_no_sube_y_conserva_el_fichero(self):
        (self.fake / f"data_{BASE_A}").write_bytes(DATO_A + b"!")
        r = self.correr()
        self.assertEqual(r.returncode, 1)
        self.assertIn("HUELLA_DISTINTA_DEL_INDICE", r.stderr)
        self.assertEqual((self.nuevo / BASE_A).read_bytes(), DATO_A + b"!")
        self.assertIn(sha(DATO_A + b"!"), (self.nuevo / "diagnostico_HUELLA_DISTINTA_DEL_INDICE_indicadores.txt").read_text())
        self.assertEqual(self.posts(), [])

    def test_sube_las_dos_piezas_y_el_manifiesto_con_el_token_sin_salto_de_linea(self):
        r = self.correr()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([u.rsplit("name=", 1)[-1] for u in self.posts()], [BASE_A, BASE_B, "MANIFIESTO.json"])
        self.assertEqual((self.fake / "stdin_last").read_bytes(), b"Authorization: Bearer tok")

    def test_repetir_con_todo_en_el_release_no_baja_ni_sube(self):
        (self.fake / "existentes").write_text(f"{BASE_A} 1 {len(DATO_A)} sha256:{sha(DATO_A)}\n{BASE_B} 2 {len(DATO_B)} sha256:{sha(DATO_B)}\nMANIFIESTO.json 3 10 -\n")
        (self.fake / "publicado").write_text(f'{{"piezas": [{{"sha256": "{sha(DATO_A)}"}}, {{"sha256": "{sha(DATO_B)}"}}]}}'.replace('{"sha256"', '{"asset": "x", "sha256"'))
        r = self.correr()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.posts(), self.bajadas(BASE_A), self.bajadas(BASE_B)), ([], 0, 0))

    def test_asset_del_release_con_otra_huella_para_sin_tocar_nada(self):
        (self.fake / "existentes").write_text(f"{BASE_A} 1 {len(DATO_A)} sha256:{'0' * 64}\n")
        r = self.correr()
        self.assertEqual(r.returncode, 1)
        self.assertIn("ASSET_DISTINTO_DEL_INDICE", r.stderr)
        self.assertEqual(self.posts(), [])

    def test_repetir_una_pieza_solo_baja_esa_y_no_sube_manifiesto_incompleto(self):
        r = self.correr("--pieza", "cartografia")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.bajadas(BASE_A), self.bajadas(BASE_B)), (0, 2))
        self.assertEqual([u.rsplit("name=", 1)[-1] for u in self.posts()], [BASE_B])

    def test_repetir_con_manifiesto_de_windows_con_dos_espacios_tras_los_dos_puntos(self):
        (self.fake / "existentes").write_text(f"{BASE_A} 1 {len(DATO_A)} sha256:{sha(DATO_A)}\n{BASE_B} 2 {len(DATO_B)} sha256:{sha(DATO_B)}\nMANIFIESTO.json 3 10 -\n")
        (self.fake / "publicado").write_text('{\n  "piezas": [\n    {\n      "sha256":  "%s"\n    },\n    {\n      "sha256":  "%s"\n    }\n  ]\n}' % (sha(DATO_A), sha(DATO_B)))
        r = self.correr()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_pieza_desconocida_o_argumento_raro_falla(self):
        for args in (("--pieza", "otra"), ("--borrar",)):
            r = self.correr(*args)
            self.assertEqual(r.returncode, 1)


@unittest.skipUnless(shutil.which("zsh"), "zsh no está instalado (el guion se documenta para zsh; sin él solo corre con sh)")
class GuionMacEnZsh(GuionMac):
    SHELL = "zsh"


# --- P76 lee el release (ensayo en seco: release y R2 simulados) ---
class Release:
    """Sustituto de urlopen para ReleaseEspejo: URL -> bytes o HTTPError."""

    def __init__(self, assets, manifiesto=None, existe=True):
        self.assets, self.manifiesto, self.existe, self.llamadas = assets, manifiesto, existe, []

    def __call__(self, url, cabeceras=None):
        self.llamadas.append(url)
        if url.endswith(f"/releases/tags/{S.RELEASE_TAG}"):
            if not self.existe:
                raise urllib.error.HTTPError(url, 404, "no", None, None)
            lista = [{"name": n, "browser_download_url": "https://dl.falso/" + n} for n in self.assets]
            if self.manifiesto is not None:
                lista.append({"name": "MANIFIESTO.json", "browser_download_url": "https://dl.falso/MANIFIESTO.json"})
            return io.BytesIO(json.dumps({"assets": lista}).encode())
        if url.endswith("/MANIFIESTO.json"):
            return io.BytesIO(json.dumps(self.manifiesto).encode())
        return io.BytesIO(self.assets[url.rsplit("/", 1)[-1]])


def manifiesto(**cambios):
    piezas = [{"asset": BASE_A, "sha256": sha(CONT_A), "bytes": len(CONT_A)}, {"asset": BASE_B, "sha256": sha(CONT_B), "bytes": len(CONT_B)}]
    for pz in piezas:
        pz.update(cambios.get(pz["asset"], {}))
    return {"piezas": piezas}


class P76DesdeElRelease(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.piezas = S.seleccionar_piezas(indice())
        self.ine = Descargas({URL_A: CONT_A, URL_B: CONT_B, URL_C: CONT_C})
        self.r2 = R2Falso({self.piezas[2].clave: (len(CONT_C), sha(CONT_C))})  # la 30832 ya está

    def correr(self, rel, r2=None):
        return S.subir_faltantes(self.piezas, r2 or self.r2, Path(self.tmp.name) / "w", self.ine, release=S.ReleaseEspejo(abrir=rel))

    def test_con_el_release_correcto_sube_desde_el_release_sin_ir_al_ine(self):
        inf = self.correr(Release({BASE_A: CONT_A, BASE_B: CONT_B}, manifiesto()))
        self.assertEqual((inf.codigo, inf.cuenta("subida"), inf.cuenta("saltada")), (0, 2, 1))
        self.assertEqual(self.ine.pedidas, [])
        self.assertEqual(self.r2.objetos["fuentes/ine/2011/b.zip"], (len(CONT_B), sha(CONT_B)))

    def test_manifiesto_con_otra_huella_bloquea_esa_pieza_con_3_y_las_demas_siguen(self):
        inf = self.correr(Release({BASE_A: CONT_A, BASE_B: CONT_B}, manifiesto(**{BASE_B: {"sha256": "0" * 64}})))
        self.assertEqual(inf.codigo, 3)
        self.assertEqual(self.r2.puestos, [self.piezas[0].clave])  # solo a.zip (T-747c); b.zip, la del manifiesto distinto, no se sube
        self.assertEqual(self.ine.pedidas, [])
        est = {r.pieza: r.estado for r in inf.resultados}
        self.assertEqual((est["b.zip"], est["a.zip"]), ("fallida", "subida"))
        self.assertIn("D-198", next(r.detalle for r in inf.resultados if r.pieza == "b.zip"))

    def test_fichero_del_release_distinto_del_manifiesto_para_con_3_y_no_sube_esa_pieza(self):
        inf = self.correr(Release({BASE_A: CONT_A + b"x", BASE_B: CONT_B}, manifiesto()))
        self.assertEqual(inf.codigo, 3)
        self.assertNotIn(self.piezas[0].clave, self.r2.puestos)
        self.assertEqual(self.ine.pedidas, [])

    def test_un_fichero_del_release_distinto_falla_esa_pieza_y_las_siguientes_se_procesan(self):
        inf = self.correr(Release({BASE_A: CONT_A + b"x", BASE_B: CONT_B}, manifiesto()))
        est = {r.pieza: r.estado for r in inf.resultados}
        self.assertEqual((est["a.zip"], est["b.zip"]), ("fallida", "subida"))  # T-747c: cada pieza con su resultado
        self.assertEqual(self.r2.puestos, [self.piezas[1].clave])
        self.assertEqual(inf.codigo, 3)

    def test_sin_release_o_sin_manifiesto_vuelve_al_ine_como_antes(self):
        for rel in (Release({}, existe=False), Release({BASE_A: CONT_A, BASE_B: CONT_B}, None)):
            r2 = R2Falso({self.piezas[2].clave: (len(CONT_C), sha(CONT_C))})
            self.ine.pedidas.clear()
            inf = self.correr(rel, r2)
            self.assertEqual((inf.codigo, inf.cuenta("subida")), (0, 2))
            self.assertEqual(sorted(self.ine.pedidas), sorted([URL_A, URL_B]))

    def test_si_todo_esta_en_r2_no_consulta_el_release(self):
        rel = Release({BASE_A: CONT_A, BASE_B: CONT_B}, manifiesto())
        r2 = R2Falso({p.clave: (p.bytes, p.sha256) for p in self.piezas})
        inf = self.correr(rel, r2)
        self.assertEqual((inf.codigo, inf.cuenta("saltada"), rel.llamadas), (0, 3, []))

    def test_la_pieza_30832_nunca_se_busca_en_el_release(self):
        rel = Release({"30832.csv": CONT_C, BASE_A: CONT_A, BASE_B: CONT_B}, manifiesto())
        r2 = R2Falso()
        inf = self.correr(rel, r2)
        self.assertEqual(inf.codigo, 0)
        self.assertIn(URL_C, self.ine.pedidas)  # sin entrada en el manifiesto: INE

    def test_el_release_del_censo_2011_sigue_siendo_el_mismo_y_la_copia_1_1_0_existe(self):
        if (ROOT / "archivo/legacy/herramientas").is_dir():  # la imagen Docker de CI no lleva archivo/legacy/herramientas
            self.assertTrue((ROOT / "archivo/legacy/herramientas/subir_fuentes_r2_v1.1.0_20261202.py").is_file())
        self.assertEqual(S.RELEASE_TAG, "fuente-ine-censo2011-2011")


if __name__ == "__main__":
    unittest.main()
