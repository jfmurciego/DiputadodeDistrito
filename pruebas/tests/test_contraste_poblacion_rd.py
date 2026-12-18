"""PRUEBAS: contraste de la población medida (INE 65034) con el real decreto, con las tolerancias aprobadas (M-A1-07, auditoría 18-12-2026).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: candidato
QUÉ PRUEBA: `motor/herramientas/contrastar_poblacion_rd.py` por su interfaz pública (`main`, `leer_padron`, `leer_oficial`, `contrastar`).
  Los valores esperados salen de dos ficheros versionados cuyo sha256 se fija aquí: las cifras del RD 1117/2025
  (`poblacion_oficial_provincias_2025-01-01.csv`, XML del BOE c557f393…) y el contraste D-236 B de T-586
  (`contraste_poblacion_seccion_2025_rd1117.csv`: suma de secciones del 65034 por provincia, descargado el 2026-11-30). Tolerancias
  aprobadas en documentacion/registro/2026-11-30_t586-poblacion-2025-nacionales.md: ±1,5 % por provincia y ±0,1 % en España.
  1. El padrón de referencia (52 provincias, con señuelos que los filtros deben ignorar) cae dentro de la tolerancia: sin avisos.
  2. Mutación: padrón +2 % en una provincia (Soria) → aviso exacto de esa provincia y de ninguna otra; rc 0 (no bloquea) y rc 1 con `--bloquear`.
  3. Mutación: todo el padrón +0,3 % → ninguna provincia supera 1,5 % pero España sí supera 0,1 %.
  4. Conjunto parcial (Aragón): aviso informativo de que España no se contrasta; cada provincia sí.
  5. Paquete P11 (directorio y ZIP con `inventario_fuentes.json` y `materialized/`), tabla en Markdown, padrón ilegible y año sin cifras.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

from herramientas import contrastar_poblacion_rd as cpr

ROOT = Path(__file__).resolve().parents[2]
RD = ROOT / "motor/configuracion/poblacion_oficial_provincias_2025-01-01.csv"
CONTRASTE = ROOT / "motor/configuracion/contraste_poblacion_seccion_2025_rd1117.csv"
SHA_RD = "ae2d0855b83d371c00900ff16fec55f866f4b2fc25fac4109ab136b9cd07b02f"
SHA_CONTRASTE = "f01e05978198d0e8fe2ff153649842653a8ea1a6817ab862ec10bd4f1041d7e5"


def _filas(ruta: Path) -> list[dict]:
    return list(csv.DictReader(l for l in ruta.read_text(encoding="utf-8").splitlines() if not l.startswith("#")))


def _sumas_65034() -> dict[str, int]:
    """Provincia → suma de secciones del 65034 (2025), del contraste versionado (no se recalcula con el código bajo prueba)."""
    return {f["codigo"]: int(f["poblacion_65034_suma_secciones_2025"]) for f in _filas(CONTRASTE)}


def _miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _padron(sumas: dict[str, int], *, delimitador: str = ";") -> bytes:
    """CSV con la forma del 65034 (BOM, columnas del INE): dos secciones por provincia que suman `sumas[c]` y señuelos que los filtros ignoran."""
    salida = io.StringIO()
    w = csv.writer(salida, delimiter=delimitador, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writerow(["Total Nacional", "Provincias", "Municipios", "Secciones", "Sexo", "Edad", "Periodo", "Total"])
    w.writerow(["Total Nacional", "", "", "", "Total", "Todas las edades", "2025", _miles(sum(sumas.values()))])  # agregado nacional
    for codigo, total in sorted(sumas.items()):
        a, b = total - total // 3, total // 3
        provincia, municipio = f"{codigo} Provincia", f"{codigo}001 Municipio"
        w.writerow(["", provincia, "", "", "Total", "Todas las edades", "2025", _miles(total)])  # agregado provincial
        w.writerow(["", provincia, municipio, f"{codigo}00101001 sección", "Total", "Todas las edades", "2025", _miles(a)])
        w.writerow(["", provincia, municipio, f"{codigo}00101002", "Total", "Todas las edades", "2025", str(b)])
        w.writerow(["", provincia, municipio, f"{codigo}00101001", "Total", "Todas las edades", "2024", "999999"])  # otro periodo
        w.writerow(["", provincia, municipio, f"{codigo}00101001", "Hombres", "Todas las edades", "2025", "999999"])  # otro sexo
        w.writerow(["", provincia, municipio, f"{codigo}00101001", "Total", "De 0 a 4 años", "2025", "999999"])  # otra edad
        w.writerow(["", provincia, municipio, f"{codigo}00101003", "Total", "Todas las edades", "2025", "."])  # no publicado
    return b"\xef\xbb\xbf" + salida.getvalue().encode("utf-8")


def _ejecutar(*argv: str) -> tuple[int, str]:
    salida = io.StringIO()
    with redirect_stdout(salida):
        rc = cpr.main(list(argv))
    return rc, salida.getvalue()


class Referencias(unittest.TestCase):
    def test_los_ficheros_de_referencia_son_los_aprobados(self):
        self.assertEqual(hashlib.sha256(RD.read_bytes()).hexdigest(), SHA_RD)
        self.assertEqual(hashlib.sha256(CONTRASTE.read_bytes()).hexdigest(), SHA_CONTRASTE)
        oficial = cpr.leer_oficial(2025, ROOT)
        self.assertEqual((len(oficial), sum(v for _, v in oficial.values())), (52, 49114494))  # «Total 49114494» de la cabecera del RD
        self.assertEqual(oficial["07"], ("Balears, Illes", 1237480))
        self.assertEqual(sum(_sumas_65034().values()), 49128297)  # «España 49128297» de la cabecera del contraste
        antiguo = cpr.leer_oficial(2022, ROOT)
        self.assertEqual(sum(v for _, v in antiguo.values()), 47475420)  # «Total 47475420» de la cabecera del RD 1037/2022
        self.assertIsNone(cpr.leer_oficial(2023, ROOT))


class DentroDeTolerancia(unittest.TestCase):
    def test_el_padron_de_referencia_no_avisa(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "65034.csv"
            ruta.write_bytes(_padron(_sumas_65034()))
            rc, salida = _ejecutar("--padron", str(ruta), "--anio", "2025")
        self.assertEqual(rc, 0)
        self.assertNotIn("::warning::", salida)
        self.assertIn("población 2025: 52 provincias contrastadas con el real decreto, 0 aviso(s)", salida)

    def test_los_filtros_ignoran_los_senuelos_y_los_numeros_de_las_cifras_son_los_del_contraste(self):
        padron = cpr.leer_padron(_padron(_sumas_65034()), 2025)
        self.assertEqual(padron, _sumas_65034())
        r = cpr.contrastar(padron, cpr.leer_oficial(2025, ROOT))
        baleares = next(f for f in r["provincias"] if f["codigo"] == "07")
        self.assertEqual((baleares["padron"], baleares["oficial"], baleares["delta"], baleares["fuera"]), (1249844, 1237480, 12364, False))
        self.assertEqual((r["espana"]["delta"], r["espana"]["fuera"]), (13803, False))  # «+13803 (+0,028 %)» de la cabecera del contraste

    def test_con_tabuladores_y_en_zip(self):
        zbuf = io.BytesIO()
        with zipfile.ZipFile(zbuf, "w") as zf:
            zf.writestr("65034.csv", _padron(_sumas_65034(), delimitador="\t"))
        self.assertEqual(cpr.leer_padron(zbuf.getvalue(), 2025), _sumas_65034())


class Mutaciones(unittest.TestCase):
    def _lanzar(self, sumas: dict[str, int], *extra: str) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "65034.csv"
            ruta.write_bytes(_padron(sumas))
            return _ejecutar("--padron", str(ruta), "--anio", "2025", *extra)

    def test_padron_mas_2_por_ciento_en_una_provincia_avisa_solo_de_ella(self):
        sumas = _sumas_65034()
        self.assertEqual(sumas["42"], 90183)  # Soria: 65034 del contraste; el RD dice 90234
        sumas["42"] = 91987  # +2 % (90183 × 1,02 = 91986,66)
        rc, salida = self._lanzar(sumas)
        avisos = [l for l in salida.splitlines() if l.startswith("::warning::")]
        self.assertEqual(rc, 0)  # por defecto no bloquea
        self.assertEqual(avisos, ["::warning::POBLACION_RD_PROVINCIA_FUERA_DE_TOLERANCIA 42 Soria: padrón 2025 91987 frente al real decreto "
                                  "90234 (+1753, +1,943 %); tolerancia aprobada ±1,5 %"])
        self.assertEqual(self._lanzar(sumas, "--bloquear")[0], 1)

    def test_padron_mas_03_por_ciento_en_todas_avisa_solo_de_espana(self):
        sumas = {c: round(v * 1.003) for c, v in _sumas_65034().items()}
        self.assertEqual(sum(sumas.values()), 49275683)
        rc, salida = self._lanzar(sumas)
        avisos = [l for l in salida.splitlines() if l.startswith("::warning::")]
        self.assertEqual(rc, 0)
        self.assertEqual(avisos, ["::warning::POBLACION_RD_ESPANA_FUERA_DE_TOLERANCIA padrón 2025 49275683 frente al real decreto "
                                  "49114494 (+161189, +0,328 %); tolerancia aprobada ±0,1 %"])

    def test_provincia_menos_2_por_ciento_tambien_avisa(self):
        sumas = _sumas_65034()
        sumas["08"] = round(sumas["08"] * 0.98)  # Barcelona: el RD dice 5983325
        _, salida = self._lanzar(sumas)
        self.assertIn("POBLACION_RD_PROVINCIA_FUERA_DE_TOLERANCIA 08 Barcelona", salida)

    def test_justo_en_el_limite_no_avisa(self):
        sumas = _sumas_65034()
        sumas["42"] = 90234 + 1353  # Δ = 1353 = 1,4994 % de 90234: dentro; 1354 (1,5005 %) ya no
        self.assertNotIn("::warning::POBLACION_RD_PROVINCIA", self._lanzar(sumas)[1])
        sumas["42"] = 90234 + 1354
        self.assertIn("::warning::POBLACION_RD_PROVINCIA_FUERA_DE_TOLERANCIA 42 Soria", self._lanzar(sumas)[1])


class ConjuntoParcialYOrigenes(unittest.TestCase):
    ARAGON = ("22", "44", "50")

    def test_conjunto_parcial_contrasta_cada_provincia_y_no_españa(self):
        sumas = {c: v for c, v in _sumas_65034().items() if c in self.ARAGON}
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "extracto.csv"
            ruta.write_bytes(_padron(sumas))
            rc, salida = _ejecutar("--padron", str(ruta))
        self.assertEqual(rc, 0)
        self.assertIn("::notice::POBLACION_RD_CONJUNTO_PARCIAL 3 de 52 provincias", salida)
        self.assertNotIn("::warning::", salida)
        self.assertIn("población 2025: 3 provincias contrastadas", salida)

    def _paquete(self, raiz: Path, sumas: dict[str, int]) -> Path:
        zbuf = io.BytesIO()
        with zipfile.ZipFile(zbuf, "w") as zf:
            zf.writestr("65034.csv", _padron(sumas))
        paquete = raiz / "paquete"
        (paquete / "materialized/inputs").mkdir(parents=True)
        (paquete / "materialized/inputs/65034.csv.zip").write_bytes(zbuf.getvalue())
        (paquete / "inventario_fuentes.json").write_text(json.dumps({"sources": [
            {"role": "target_sectioning", "path": "inputs/seccionado.zip"},
            {"role": "population", "path": "inputs/65034.csv.zip"}]}), encoding="utf-8")
        return paquete

    def test_paquete_p11_en_directorio_y_en_zip_con_resumen(self):
        sumas = _sumas_65034()
        sumas["42"] = 91987
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            paquete = self._paquete(raiz, sumas)
            resumen = raiz / "resumen.md"
            rc, salida = _ejecutar("--paquete", str(paquete), "--resumen", str(resumen))
            self.assertEqual(rc, 0)
            self.assertIn("42 Soria: padrón 2025 91987", salida)
            tabla = resumen.read_text(encoding="utf-8")
            self.assertIn("| 42 Soria | 91987 | 90234 | +1753 | +1,943 % | FUERA |", tabla)
            self.assertIn("| 07 Balears, Illes | 1249844 | 1237480 | +12364 | +0,999 % | ok |", tabla)
            zipeado = raiz / "paquete.zip"
            with zipfile.ZipFile(zipeado, "w") as zf:
                for f in paquete.rglob("*"):
                    if f.is_file():
                        zf.write(f, f.relative_to(paquete).as_posix())
            rc_zip, salida_zip = _ejecutar("--paquete", str(zipeado))
            self.assertEqual((rc_zip, salida_zip), (rc, salida))

    def test_paquete_sin_fuente_de_poblacion_no_se_compara(self):
        with tempfile.TemporaryDirectory() as d:
            paquete = Path(d) / "p"
            paquete.mkdir()
            (paquete / "inventario_fuentes.json").write_text(json.dumps({"sources": []}), encoding="utf-8")
            rc, salida = _ejecutar("--paquete", str(paquete))
            self.assertEqual(rc, 0)
            self.assertIn("::warning::POBLACION_RD_NO_COMPARABLE", salida)
            self.assertEqual(_ejecutar("--paquete", str(paquete), "--bloquear")[0], 1)

    def test_padron_ilegible_no_se_compara_y_año_sin_cifras_tampoco(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "roto.csv"
            ruta.write_bytes(b"esto no es un csv del INE")
            rc, salida = _ejecutar("--padron", str(ruta))
            self.assertEqual(rc, 0)
            self.assertIn("::warning::POBLACION_RD_NO_COMPARABLE", salida)
            self.assertEqual(_ejecutar("--padron", str(ruta), "--bloquear")[0], 1)
            rc, salida = _ejecutar("--padron", str(ruta), "--anio", "2023")
            self.assertEqual(rc, 0)
            self.assertIn("::notice::POBLACION_RD_SIN_CIFRAS_OFICIALES", salida)

    def test_seccion_repetida_es_ilegible(self):
        repetido = _padron({"42": 100}) + b'"";"42 Provincia";"42001 Municipio";"4200101002";"Total";"Todas las edades";"2025";"7"\n'
        with self.assertRaises(cpr.PadronIlegible):
            cpr.leer_padron(repetido, 2025)


if __name__ == "__main__":
    unittest.main()
