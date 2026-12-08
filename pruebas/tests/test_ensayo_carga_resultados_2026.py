"""Ensayo en CI de la ruta de carga de los resultados del 29-11-2026 (tema 3 de documentacion/ESTADO.md), con un ZIP sintético.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1 · FECHA: 2026-12-05 · ESTADO: candidato
CAMBIOS: 1.0.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_ensayo_carga_resultados_2026_v1.0.0_20261207.py
ANTERIOR (1.0.0): ninguna (fichero nuevo)
QUÉ PRUEBA: cuando Interior publique, el propietario suelta `02202611_MESA.zip` en el release
  `fuente-infoelectoral-02202611` y la carga sigue estos pasos (archivo/docs/NOCHE_29-11_HOJA_OPERADOR.md B-D). Aquí se ensayan
  con un ZIP sintético de las 52 provincias, byte a byte reproducible (fecha fija en cada ZipInfo, sin compresión) y con
  su sha256 fijado en el test:
    1. `generar_contratos_infoelectoral_2026 generar --escribir`: 52 contratos, versión nueva y copia en archivo/legacy/.
    2. Con contratos y la marca `datos_oficiales: PENDIENTES` aún puesta, el registro es inválido (`MARCA_PENDIENTE_CON_CONTRATO`).
    3. `vigente_congreso_2026 --escribir` quita las 52 marcas; entonces el registro es válido y la 03 (resolve + convert,
       también por línea de órdenes) carga las 52 provincias con los totales esperados.
  Y los fallos que deben parar sin escribir nada: sha alterado, provincia ausente, prefijo distinto, miembro ausente,
  sigla sin regla, URL que no acaba en el nombre del ZIP, doble escritura.
VALORES ESPERADOS: literales de la especificación de abajo (provincia de código k: 2 secciones, 2 mesas, 2 candidaturas
  reales del BOE 2026; votos a candidaturas 150+k, blancos k+1, nulos 3), nunca recalculados con el código probado.
  No toca el repositorio: trabaja en una raíz temporal y no lanza nada. Los datos son sintéticos, no de Interior.
"""
from __future__ import annotations

import csv
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
from herramientas import fuente_infoelectoral_mesas as fim  # noqa: E402
from herramientas import generar_contratos_infoelectoral_2026 as g  # noqa: E402
from herramientas import homologacion_candidaturas_2026 as hc  # noqa: E402
from herramientas import vigente_congreso_2026 as v  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402
from herramientas.resolver_eleccion_vigente import datos_oficiales_pendientes, errores_ruta_03  # noqa: E402

URL = "https://ejemplo.invalid/02202611_MESA.zip"  # no es de Interior: la URL oficial la da el propietario
PREFIJO = "02202611"
SHA_ZIP_SINTETICO = "3ef73bf8a341f9443b1eaa319c802380eb003fc08d48d72980f522330cac1206"
FECHA_FIJA = (2026, 11, 30, 0, 0, 0)
COPIAS = {"registro_electoral.yaml", "preparacion_legislatura_vigente.yaml", "legislatura_vigente.yaml",
          "contratos_infoelectoral.yaml"}


def _poner(s: list[str], pos: int, txt: str) -> None:
    s[pos:pos + len(txt)] = list(txt)


def _clave(prov: str, ccaa: str, muni: str, sec: str, mesa: str) -> list[str]:
    s = [" "] * 90
    _poner(s, 0, PREFIJO); _poner(s, 9, ccaa); _poner(s, 11, prov); _poner(s, 13, muni)
    _poner(s, 16, "01"); _poner(s, 18, sec); _poner(s, 22, mesa)
    return s


def _l09(prov, ccaa, muni, sec, mesa, censo, blanco, nulo, cand) -> str:
    s = _clave(prov, ccaa, muni, sec, mesa)
    _poner(s, 23, f"{censo:07d}"); _poner(s, 65, f"{blanco:07d}"); _poner(s, 72, f"{nulo:07d}"); _poner(s, 79, f"{cand:07d}")
    return "".join(s)


def _l10(prov, ccaa, muni, sec, mesa, code, votos) -> str:
    s = _clave(prov, ccaa, muni, sec, mesa)
    _poner(s, 23, code); _poner(s, 29, f"{votos:07d}")
    return "".join(s)


def circunscripciones() -> list[dict]:
    return yaml.safe_load((raiz_motor(ROOT) / g.UNIVERSO).read_text(encoding="utf-8"))["circunscripciones"]


def zip_sintetico(destino: Path, *, sin: set[str] = frozenset(), prefijo_miembros: str = "022611", voto_extra: int = 0,
                  siglas_malas: set[str] = frozenset()) -> Path:
    """52 provincias (menos `sin`). Provincia k: mesa A (sección 0001) y mesa U (sección 0002) + una mesa CERA (999).
    Votos: A = 60+k y 40 (a las dos primeras candidaturas BOE de la provincia); U = 50 a la primera. Blancos k y 1; nulos 2 y 1."""
    boe = hc.candidaturas_boe(ROOT)
    m09, m10, m03 = [], [], []
    for c in circunscripciones():
        cod = c["codigo"]
        if cod in sin:
            continue
        k, ccaa = int(cod), f"{(int(cod) % 17) + 1:02d}"
        s1, s2 = sorted(boe[cod])[:2]
        if cod in siglas_malas:
            s2 = "SIGLA NUEVA DE INTERIOR"
        m03 += [PREFIJO + f"P{cod}001" + s1.ljust(50), PREFIJO + f"P{cod}002" + s2.ljust(50)]
        m09 += [_l09(cod, ccaa, "001", "0001", "A", 90, k, 2, 100 + k),
                _l09(cod, ccaa, "001", "0002", "U", 60, 1, 1, 50 + voto_extra),
                _l09(cod, ccaa, "999", "0000", "A", 10, 1, 0, 5)]
        m10 += [_l10(cod, ccaa, "001", "0001", "A", f"P{cod}001", 60 + k),
                _l10(cod, ccaa, "001", "0001", "A", f"P{cod}002", 40),
                _l10(cod, ccaa, "001", "0002", "U", f"P{cod}001", 50 + voto_extra),
                _l10(cod, ccaa, "999", "0000", "A", f"P{cod}001", 5)]
    miembros = {f"09{prefijo_miembros}.DAT": m09, f"10{prefijo_miembros}.DAT": m10, f"03{prefijo_miembros}.DAT": m03}
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_STORED) as z:
        for nombre in sorted(miembros):  # orden y fecha fijos: mismo ZIP byte a byte
            zi = zipfile.ZipInfo(nombre, date_time=FECHA_FIJA)
            zi.compress_type = zipfile.ZIP_STORED
            zi.create_system = 3
            zi.external_attr = 0o644 << 16
            z.writestr(zi, ("\n".join(miembros[nombre]) + "\n").encode("iso-8859-1"))
    return destino


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def raiz_temporal(td: Path) -> Path:
    """Enlaces al repositorio salvo `motor/configuracion/` (copias de lo que se reescribe) y `archivo/legacy/` (vacío)."""
    r = td / "r"
    (r / "motor/configuracion").mkdir(parents=True)
    (r / "archivo/legacy").mkdir(parents=True)
    for p in ROOT.iterdir():
        if p.name not in {"motor", "archivo", ".git"}:
            os.symlink(p, r / p.name)
    for p in (ROOT / "archivo").iterdir():  # T-762: archivo/legacy real y vacío; el resto de archivo/, enlazado
        if p.name != "legacy":
            os.symlink(p, r / "archivo" / p.name)
    for p in (ROOT / "motor").iterdir():
        if p.name != "configuracion":
            os.symlink(p, r / "motor" / p.name)
    for p in (ROOT / "motor/configuracion").iterdir():
        (shutil.copyfile if p.name in COPIAS else os.symlink)(p, r / "motor/configuracion" / p.name)
    return r


def filas_registro(raiz: Path) -> list[tuple]:
    reg = yaml.safe_load((raiz_motor(raiz) / v.REGISTRO).read_text(encoding="utf-8"))["territories"]
    return [(tid, e["election_id"], "registered_identity_pending_source", datos_oficiales_pendientes(e))
            for tid, e in reg.items() if tid.startswith("nac")]


class ZipReproducible(unittest.TestCase):
    def test_mismo_zip_byte_a_byte_y_sha_fijado(self):
        with tempfile.TemporaryDirectory() as td:
            a = zip_sintetico(Path(td) / "a.zip")
            b = zip_sintetico(Path(td) / "b.zip")
            self.assertEqual(sha256(a), sha256(b))
            self.assertEqual(sha256(a), SHA_ZIP_SINTETICO)
            with zipfile.ZipFile(a) as z:
                self.assertEqual(z.namelist(), ["03022611.DAT", "09022611.DAT", "10022611.DAT"])
                self.assertEqual({i.date_time for i in z.infolist()}, {FECHA_FIJA})


class RutaDeCargaDeExtremoAExtremo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        td = Path(cls._td.name)
        cls.zip = zip_sintetico(td / "02202611_MESA.zip")
        cls.raiz = raiz_temporal(td)

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def test_paso_0_antes_de_cargar_la_03_se_para_con_4_sin_escribir(self):
        out = self.raiz / "c.json"
        p = subprocess.run([sys.executable, str(ROOT / "motor/herramientas/fuente_infoelectoral_mesas.py"), "resolve",
                            "--root-dir", str(self.raiz), "--election-id", "congreso_soria_2026-11-29", "--territory-id", "nac42",
                            "--election-date", "2026-11-29", "--output", str(out)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 4, p.stderr)
        self.assertFalse(out.exists())

    def test_pasos_1_a_3_contratos_marca_y_carga_de_las_52(self):
        raiz, z = self.raiz, self.zip
        # Paso 1: generar + escribir (CLI, como en la hoja del Operador); la CI no baja nada ni toca el repositorio.
        antes = (raiz_motor(raiz) / g.CONTRATOS).read_text(encoding="utf-8")
        buf = io.StringIO()
        from contextlib import redirect_stdout
        with redirect_stdout(buf):
            self.assertEqual(g.main(["generar", "--zip", str(z), "--source-url", URL, "--root-dir", str(raiz), "--escribir"]), 0)
        self.assertIn("52 contratos válidos", buf.getvalue())
        despues = (raiz_motor(raiz) / g.CONTRATOS).read_text(encoding="utf-8")
        self.assertIn("# VERSIÓN: 1.3.0 · FECHA: 2026-11-29", despues)
        self.assertEqual(next((raiz / "archivo/legacy/configuracion").glob("contratos_infoelectoral_v*.yaml")).read_text(encoding="utf-8"), antes)
        contratos = yaml.safe_load(despues)["contracts"]
        nuevos = {k: c for k, c in contratos.items() if k.endswith("_2026-11-29")}
        self.assertEqual(len(nuevos), 52)
        self.assertEqual({c["source_sha256"] for c in nuevos.values()}, {SHA_ZIP_SINTETICO})
        self.assertEqual({(c["mirror"]["release_tag"], c["mirror"]["asset"]) for c in nuevos.values()},
                         {("fuente-infoelectoral-02202611", "02202611_MESA.zip")})
        # Paso 2: con contratos y la marca puesta, el registro es inválido (por eso van en la misma PR).
        filas = filas_registro(raiz)
        self.assertEqual(len(filas), 52)
        errores = errores_ruta_03(filas, set(contratos))
        self.assertEqual({e[2] for e in errores if e[1].endswith("_2026-11-29")}, {"MARCA_PENDIENTE_CON_CONTRATO"})
        self.assertEqual(len([e for e in errores if e[1].endswith("_2026-11-29")]), 52)
        # Paso 3: quitar las marcas (vigente_congreso_2026 --escribir) y cargar.
        self.assertEqual(v.main(["--escribir", "--root-dir", str(raiz)]), 0)
        self.assertNotIn("PENDIENTES", (raiz_motor(raiz) / v.REGISTRO).read_text(encoding="utf-8"))
        self.assertEqual(errores_ruta_03(filas_registro(raiz), set(contratos)), [])
        # La 03 por línea de órdenes (como P12) en una provincia, y en proceso las 52 con los totales de la especificación.
        csv_soria = raiz / "soria.csv"
        p = subprocess.run([sys.executable, str(ROOT / "motor/herramientas/fuente_infoelectoral_mesas.py"), "convert",
                            "--root-dir", str(raiz), "--election-id", "congreso_soria_2026-11-29", "--territory-id", "nac42",
                            "--election-date", "2026-11-29", "--zip", str(z), "--csv", str(csv_soria)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout[-300:] + p.stderr[-300:])
        for c in circunscripciones():
            k = int(c["codigo"])
            ct = fim.resolve(election_id=c["election_id"], territory_id=c["territory_id"], election_date="2026-11-29", root_dir=raiz)
            res = fim.convert(z, ct, raiz / f"{c['codigo']}.csv")
            self.assertEqual((res["sections"], res["polling_stations"], res["parties"]), (2, 2, 2), c["codigo"])
            self.assertEqual((res["candidate_votes"], res["blank_votes"], res["null_votes"], res["voters"]),
                             (150 + k, k + 1, 3, 154 + 2 * k), c["codigo"])
            self.assertEqual(res["cera_excluded"]["records"], 1)
            with (raiz / f"{c['codigo']}.csv").open(encoding="utf-8", newline="") as fh:
                filas_csv = list(csv.DictReader(fh))
            self.assertEqual(len(filas_csv), 3, c["codigo"])  # mesa A: 2 candidaturas; mesa U: 1
            self.assertEqual({f["codigo_provincia"] for f in filas_csv}, {c["codigo"]})
        # No pisa: una segunda escritura falla y deja el fichero como está.
        antes2 = (raiz_motor(raiz) / g.CONTRATOS).read_bytes()
        with self.assertRaises(ValueError):
            g.escribir(g.contratos(z, source_url=URL, root=raiz), raiz)
        self.assertEqual((raiz_motor(raiz) / g.CONTRATOS).read_bytes(), antes2)


class FallosQueParanSinEscribir(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.td = Path(self._td.name)
        self.addCleanup(self._td.cleanup)

    def _generar(self, z: Path, url: str = URL) -> int:
        raiz = raiz_temporal(self.td / "x")
        antes = (raiz_motor(raiz) / g.CONTRATOS).read_bytes()
        from contextlib import redirect_stdout
        with redirect_stdout(io.StringIO()):
            rc = g.main(["generar", "--zip", str(z), "--source-url", url, "--root-dir", str(raiz), "--escribir"])
        self.assertEqual((raiz_motor(raiz) / g.CONTRATOS).read_bytes(), antes, "no debe escribir tras un fallo")
        self.assertEqual(list((raiz / "archivo/legacy").rglob("*.yaml")), [])
        return rc

    def test_provincia_ausente_es_formato_no_encaja(self):
        self.assertEqual(self._generar(zip_sintetico(self.td / "02202611_MESA.zip", sin={"52"})), 5)

    def test_miembros_con_otro_prefijo_es_formato_no_encaja(self):
        self.assertEqual(self._generar(zip_sintetico(self.td / "02202611_MESA.zip", prefijo_miembros="022612")), 5)

    def test_url_que_no_acaba_en_el_nombre_del_zip(self):
        self.assertEqual(self._generar(zip_sintetico(self.td / "02202611_MESA.zip"), "https://ejemplo.invalid/otro.zip"), 1)

    def test_zip_corrupto_o_no_zip(self):
        malo = self.td / "02202611_MESA.zip"
        malo.write_bytes(b"no soy un zip")
        self.assertEqual(self._generar(malo), 5)

    def test_sigla_sin_regla_para_la_orden_siglas(self):
        z = zip_sintetico(self.td / "02202611_MESA.zip", siglas_malas={"22"})
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = g.main(["siglas", "--zip", str(z), "--source-url", URL])
        self.assertEqual(rc, 4)
        self.assertIn("SIGLAS_SIN_REGLA provincia 22: ['SIGLA NUEVA DE INTERIOR']", buf.getvalue())

    def test_zip_alterado_despues_de_generar_los_contratos_falla_la_03_por_sha(self):
        z = zip_sintetico(self.td / "02202611_MESA.zip")
        cs = g.contratos(z, source_url=URL)
        otro = zip_sintetico(self.td / "otro_02202611_MESA.zip", voto_extra=1)
        c = cs["congreso_soria_2026-11-29"]
        self.assertNotEqual(sha256(otro), c["source_sha256"])
        with tempfile.TemporaryDirectory() as t2:
            Path(t2, "c.yaml").write_text(yaml.safe_dump({"schema": "ddd-infoelectoral-contracts/1.0", "contracts": cs},
                                                         allow_unicode=True), encoding="utf-8")
            ct = fim.resolve(election_id="congreso_soria_2026-11-29", territory_id="nac42", election_date="2026-11-29",
                             root_dir=Path(t2), contract_path=Path("c.yaml"), comprobar_registro=False)
            with self.assertRaisesRegex(ValueError, "SHA-256 del ZIP Infoelectoral no coincide"):
                fim.convert(otro, ct, Path(t2) / "m.csv")


if __name__ == "__main__":
    unittest.main()
