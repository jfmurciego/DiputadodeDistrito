"""PROYECTO: Diputado de Distrito
PRUEBA: `reproduccion_tercero.py reproducir`: verifica un paquete de fuentes local y diagnostica con causa concreta.
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: auditoría M-A9GOB-05 (parte mínima). Con el paquete público de referencia un tercero obtenía `REPRODUCCION_DISTINTA` sin saber
  por qué; `reproducir` lo dice antes de lanzar el motor. Paquete sintético de un solo fichero, sin red y sin motor.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import reproduccion_tercero as rt  # noqa: E402

import yaml  # noqa: E402  (PyYAML: operacion/requirements.lock; `reproducir` lo necesita para leer el contrato)

T = "nac99"
CONTENIDO = b"abc"
SHA_ABC = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"  # vector de prueba del NIST para «abc»


def _zip(miembros: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for nombre, datos in sorted(miembros.items()):
            z.writestr(zipfile.ZipInfo(nombre, (1980, 1, 1, 0, 0, 0)), datos)
    return buf.getvalue()


def _sha(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


class ReproducirPaqueteSintetico(unittest.TestCase):
    """Un territorio sintético con una sola entrada (`inputs/entrada.csv` = «abc»), su contrato, su evidencia y su paquete."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.d = Path(self._tmp.name)
        self.raiz = self.d / "territorios"            # el contrato resuelve `project_root: ../../..` contra `config/`: aquí, self.d
        self.paquete = self.d / "paquete"
        self.paquete.mkdir()
        self.prepared = _zip({"materialized/inputs/entrada.csv": CONTENIDO, "otro.json": b"{}"})
        self.manifiesto = json.dumps({"territory_id": T, "edition": 2025, "population_year": 2025, "section_year": 2025,
                                      "sha256": _sha(self.prepared), "bytes": len(self.prepared)}).encode()
        (self.paquete / "prepared_sources.zip").write_bytes(self.prepared)
        (self.paquete / "manifest.json").write_bytes(self.manifiesto)
        self.contrato(package_sha256=_sha(self.prepared))
        self.evidencia(manifest_sha256=_sha(self.manifiesto))
        (self.d / "inputs").mkdir()
        (self.d / "inputs/entrada.csv").write_bytes(CONTENIDO)

    def contrato(self, package_sha256: str, entrada_sha256: str = SHA_ABC, edicion: str = "2025") -> None:
        c = {"io": {"project_root": {"path": "../../.."}},
             "validation": {"source_baseline": {"edition": edicion, "population_year": 2025, "section_year": 2025,
                                                "package_sha256": package_sha256}},
             "generation_state": {"package_sha256": package_sha256,
                                  "source_inputs": [{"path": "inputs/entrada.csv", "sha256": entrada_sha256}]}}
        ruta = self.raiz / T / "config" / f"{T}_2025.yaml"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(yaml.safe_dump(c), encoding="utf-8")

    def evidencia(self, manifest_sha256: str) -> None:
        gen = self.raiz / T / "evidencia" / "generaciones_m06" / "7.json"
        gen.parent.mkdir(parents=True, exist_ok=True)
        gen.write_text(json.dumps({"identity": {"checkout_sha": "a" * 40}, "contract": {"sha256": "b" * 64},
                                   "inputs": {"source_manifest_sha256": manifest_sha256},
                                   "execution": {"p30": {"huella_resultado": "c" * 64, "motor2_fingerprint": "d" * 64, "ganador": "canonico"}}}))
        self.index = self.d / "INDEX.json"
        self.index.write_text(json.dumps({"territorios": {T: {"provincia": "Sintética", "n_distritos": 1, "run_id": "7",
                                                              "geojson": {"sha256_origen": "e" * 64, "sha256": "f" * 64}}}}))

    def correr(self, paquete: Path | None = None, **kw) -> dict:
        return rt.reproducir(T, paquete or self.paquete, index=self.index, raiz=self.raiz, **kw)

    def codigos(self, r: dict, nivel: str) -> list[str]:
        return [c for n, c, _ in r["hallazgos"] if n == nivel]

    def cli(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        original = (rt.INDEX, rt.TERRITORIOS)
        rt.INDEX, rt.TERRITORIOS = self.index, self.raiz  # los valores por defecto de las funciones se fijaron al importar
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = rt.main(["reproducir", T, *args])
        finally:
            rt.INDEX, rt.TERRITORIOS = original
        return rc, out.getvalue(), err.getvalue()

    # --- los tres casos pedidos: coincide, sha alterado, fichero ausente -------------------------------------------------

    def test_coincide(self):
        r = self.correr()
        self.assertTrue(r["ok"], r["hallazgos"])
        self.assertEqual(self.codigos(r, "FALLA"), [])
        self.assertEqual(self.codigos(r, "OK"), ["IDENTIDAD", "PAQUETE_SHA256", "ENTRADA_EN_PAQUETE", "ENTRADA_EN_SU_SITIO", "GENERACION"])

    def test_sha_alterado_en_el_paquete(self):
        malo = bytearray(self.prepared)
        malo[-1] ^= 0x01  # un bit del fichero del paquete
        (self.paquete / "prepared_sources.zip").write_bytes(bytes(malo))
        r = self.correr()
        self.assertFalse(r["ok"])
        causas = {c: d for n, c, d in r["hallazgos"] if n == "FALLA"}
        self.assertIn("SHA_DISTINTO", causas)
        self.assertIn(_sha(bytes(malo)), causas["SHA_DISTINTO"])      # dice el sha que tiene
        self.assertIn(_sha(self.prepared), causas["SHA_DISTINTO"])    # y el que declaraba el manifiesto
        self.assertIn("PAQUETE_DISTINTO_DEL_CONTRATO", causas)

    def test_sha_alterado_de_una_entrada_ya_colocada(self):
        (self.d / "inputs/entrada.csv").write_bytes(b"abd")
        r = self.correr()
        self.assertFalse(r["ok"])
        falla = [d for n, c, d in r["hallazgos"] if n == "FALLA" and c == "SHA_DISTINTO"]
        self.assertEqual(len(falla), 1, r["hallazgos"])
        self.assertIn(SHA_ABC, falla[0])
        self.assertIn(_sha(b"abd"), falla[0])

    def test_fichero_ausente_en_el_paquete(self):
        (self.paquete / "prepared_sources.zip").unlink()
        r = self.correr()
        self.assertFalse(r["ok"])
        self.assertTrue(any("prepared_sources.zip no está en el paquete" in d for n, c, d in r["hallazgos"] if c == "FICHERO_AUSENTE"))

    def test_entrada_ausente_dentro_del_paquete(self):
        prepared = _zip({"otro.json": b"{}"})
        (self.paquete / "prepared_sources.zip").write_bytes(prepared)
        self.contrato(package_sha256=_sha(prepared))
        self.manifiesto = json.dumps({"territory_id": T, "edition": 2025, "population_year": 2025, "section_year": 2025,
                                      "sha256": _sha(prepared)}).encode()
        (self.paquete / "manifest.json").write_bytes(self.manifiesto)
        r = self.correr()
        self.assertFalse(r["ok"])
        self.assertTrue(any("materialized/inputs/entrada.csv no está en prepared_sources.zip" in d
                            for n, c, d in r["hallazgos"] if c == "FICHERO_AUSENTE"), r["hallazgos"])

    def test_entrada_sin_colocar_dice_donde_y_como(self):
        (self.d / "inputs/entrada.csv").unlink()
        r = self.correr()
        self.assertFalse(r["ok"])
        self.assertEqual(r["por_extraer"], ["inputs/entrada.csv"])
        ordenes = rt.comandos_extraer(r, self.paquete)
        self.assertEqual(len(ordenes), 1)
        self.assertIn("unzip -j -o", ordenes[0])
        self.assertIn("materialized/inputs/entrada.csv", ordenes[0])
        rc, out, _ = self.cli("--paquete", str(self.paquete))
        self.assertEqual(rc, 1)
        self.assertIn("PAQUETE_DISCREPANTE", out)
        self.assertIn("Para colocar las entradas", out)

    # --- identidad del paquete -------------------------------------------------------------------------------------------

    def test_edicion_o_territorio_distintos(self):
        (self.paquete / "manifest.json").write_text(json.dumps({"territory_id": "nac98", "edition": 2024, "population_year": 2025,
                                                                 "section_year": 2025, "sha256": _sha(self.prepared)}))
        r = self.correr()
        self.assertFalse(r["ok"])
        detalle = [d for n, c, d in r["hallazgos"] if c == "IDENTIDAD_DISTINTA"]
        self.assertEqual(len(detalle), 1, r["hallazgos"])
        self.assertIn("territory_id", detalle[0])
        self.assertIn("edition", detalle[0])
        self.assertNotIn("population_year", detalle[0])

    def test_paquete_de_otro_contrato(self):
        self.contrato(package_sha256="9" * 64)
        r = self.correr()
        self.assertFalse(r["ok"])
        self.assertIn("PAQUETE_DISTINTO_DEL_CONTRATO", self.codigos(r, "FALLA"))

    def test_no_es_el_paquete_de_la_generacion(self):
        self.evidencia(manifest_sha256="8" * 64)
        r = self.correr()
        self.assertFalse(r["ok"])
        self.assertEqual(self.codigos(r, "FALLA"), ["PAQUETE_NO_ES_EL_DE_LA_GENERACION"])
        # con --solo-integridad es un aviso: el paquete está íntegro y en su sitio
        r = self.correr(solo_integridad=True)
        self.assertTrue(r["ok"])
        self.assertEqual(self.codigos(r, "AVISO"), ["PAQUETE_NO_ES_EL_DE_LA_GENERACION"])

    # --- el zip del release y SHA256SUMS ----------------------------------------------------------------------------------

    def asset(self) -> Path:
        ruta = self.d / f"paquete_{T}_2025_{_sha(self.prepared)[:12]}.zip"
        ruta.write_bytes(_zip({"manifest.json": self.manifiesto, "prepared_sources.zip": self.prepared}))
        return ruta

    def test_zip_con_sha256sums(self):
        asset = self.asset()
        (self.d / "SHA256SUMS").write_text(f"{_sha(asset.read_bytes())}  {asset.name}\n")
        r = self.correr(asset)
        self.assertTrue(r["ok"], r["hallazgos"])
        self.assertEqual(self.codigos(r, "OK")[0], "SHA256SUMS")
        # el mismo zip alterado respecto a lo que declara SHA256SUMS
        (self.d / "SHA256SUMS").write_text(f"{'1' * 64}  {asset.name}\n")
        r = self.correr(asset)
        self.assertFalse(r["ok"])
        self.assertEqual(self.codigos(r, "FALLA"), ["SHA_DISTINTO"])

    def test_zip_sin_sha256sums_avisa_pero_sigue(self):
        r = self.correr(self.asset())
        self.assertTrue(r["ok"], r["hallazgos"])
        self.assertEqual(self.codigos(r, "AVISO"), ["SIN_SHA256SUMS"])

    def test_zip_corrupto(self):
        asset = self.d / "paquete_roto.zip"
        asset.write_bytes(b"esto no es un zip")
        r = self.correr(asset)
        self.assertFalse(r["ok"])
        self.assertIn("ZIP_ILEGIBLE", self.codigos(r, "FALLA"))

    # --- salida y códigos ------------------------------------------------------------------------------------------------

    def test_cli_ok_imprime_el_siguiente_paso(self):
        rc, out, _ = self.cli("--paquete", str(self.paquete))
        self.assertEqual(rc, 0, out)
        self.assertIn(f"PAQUETE_OK {T}", out)
        for fragmento in ("docker build -f operacion/Dockerfile", f"DDD_PARAMS=motor/territorios/{T}/config/{T}_2025.yaml",
                          "DDD_FROM_STAGE=M01 -e DDD_TO_STAGE=M06", "-m ddd_motor2.produccion competir", "PYTHONHASHSEED=0",
                          f"reproduccion_tercero.py comprobar {T}"):
            self.assertIn(fragmento, out)

    def test_cli_sin_paquete_sale_con_2(self):
        rc, _, err = self.cli("--paquete", str(self.d / "no_existe.zip"))
        self.assertEqual(rc, 2)
        self.assertIn("REPRODUCCION_FALTA_DATO", err)

    def test_territorio_ajeno_sale_con_2(self):
        with self.assertRaises(rt.FaltaDato):
            rt.reproducir("aut02", self.paquete, index=self.index, raiz=self.raiz)


class ContratosReales(unittest.TestCase):
    """Los contratos de los territorios de referencia declaran lo que `reproducir` necesita (sin él no habría nada que comprobar)."""

    def test_nac22_y_nac51(self):
        for t in ("nac22", "nac51"):
            c = rt._esperado_del_contrato(t, rt.TERRITORIOS)
            self.assertRegex(c["package_sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(c["package_sha256"], c["package_sha256_generacion"])
            self.assertEqual({p for p, _ in c["entradas"]}, {"inputs/65034.csv.zip", "inputs/seccionado_2025.zip"})
            self.assertEqual(c["raiz_proyecto"], ROOT / "motor")  # `inputs/…` se busca en motor/inputs/, no en motor/territorios/<t>/inputs/


if __name__ == "__main__":
    unittest.main()
