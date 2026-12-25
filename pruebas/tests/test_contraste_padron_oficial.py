"""M-A2-10: el contraste padrón (INE 65034) / cifras oficiales (RD 1117/2025) se recalcula fila a fila.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.0 (auditoría 18-12-2026, M-A2-10): fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
QUÉ PRUEBA: las 52 filas de `motor/configuracion/contraste_poblacion_seccion_2025_rd1117.csv` (D-236 B, T-586) salen de dos fuentes:
  la cifra oficial de `poblacion_oficial_provincias_2025-01-01.csv` (RD 1117/2025, sha256 del XML del BOE en su cabecera) y la tabla
  INE 65034 (periodo 2025, Sexo Total, «Todas las edades»: total provincial y suma de las 36.554 secciones con dato). La imagen de CI
  no lleva `motor/inputs/` (.dockerignore): el extracto de esas filas del 65034 vive en
  `pruebas/tests/fixtures/contraste_padron_oficial/padron_65034_2025.csv` (sha256 literal aquí y en `motor/inputs/MANIFEST.sha256`
  para el ZIP) y, donde existen las partes de `motor/inputs/partes/`, otra prueba lo rehace desde el ZIP real y lo compara.
  Un valor editado a mano en el CSV (cualquiera de sus cinco columnas numéricas) o en el extracto hace fallar la comparación.
  Mide y no decide: la fuente de K y la tolerancia (≤1,5 % por provincia, ≤0,1 % en España; la fija `test_t594_datos_oficiales_pendientes`) son del propietario y no se tocan.
Regenerar el extracto (necesita `motor/inputs/partes/`): `python pruebas/tests/test_contraste_padron_oficial.py --regenerar-fixture`
  e imprime el sha256 nuevo para `SHA256_EXTRACTO`.
"""
from __future__ import annotations

import csv
import hashlib
import sys
import tempfile
import unittest
import zipfile
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRASTE = ROOT / "motor/configuracion/contraste_poblacion_seccion_2025_rd1117.csv"
RD1117 = ROOT / "motor/configuracion/poblacion_oficial_provincias_2025-01-01.csv"
EXTRACTO = ROOT / "pruebas/tests/fixtures/contraste_padron_oficial/padron_65034_2025.csv"
PARTES = ROOT / "motor/inputs/partes"
MANIFEST = ROOT / "motor/inputs/MANIFEST.sha256"
DOC_POLITICA = ROOT / "documentacion/POLITICA_K_LIMITES_Y_ESQUEMA.md"
DOC_REGLA = ROOT / ".claude/rules/contratos.md"
# foto: 2026-12-18 contenido inmutable de una fuente (ZIP 65034 del INE, descarga del 16-02-2026) y de su extracto; no es un cierre del proyecto
SHA256_ZIP_65034 = "91d3ff9a90bac1c06e26df97179daa325b65fa77c9209879d6a40333b17057f3"
SHA256_EXTRACTO = "8bb635bd259cea17ad44ceb2db40bc7c906585458438254795ca49e6145ce4f9"
COLUMNAS = ["codigo", "poblacion_rd1117_2025", "poblacion_65034_provincia_2025", "poblacion_65034_suma_secciones_2025",
            "diferencia_65034_menos_rd", "diferencia_pct"]
NECESITA = b"\tTotal\tTodas las edades\t2025\t"  # Sexo Total, Edad «Todas las edades», Periodo 2025


def _filas(path: Path) -> list[dict]:
    return list(csv.DictReader(l for l in path.read_text(encoding="utf-8").splitlines() if not l.startswith("#")))


def _lineas_del_periodo(f, tam: int = 1 << 24):
    """Líneas del CSV (bytes) que contienen NECESITA, leyendo por bloques (el CSV pesa 1,6 GB)."""
    resto = b""
    while True:
        bloque = f.read(tam)
        datos = resto + bloque
        if bloque:
            corte = datos.rfind(b"\n") + 1
            if corte == 0:
                resto = datos
                continue
        else:
            corte = len(datos)
        zona, resto = datos[:corte], datos[corte:]
        pos = zona.find(NECESITA)
        while pos >= 0:
            ini = zona.rfind(b"\n", 0, pos) + 1
            fin = zona.find(b"\n", pos)
            fin = len(zona) if fin < 0 else fin
            yield zona[ini:fin]
            pos = zona.find(NECESITA, fin)
        if not bloque:
            return


def extraer_de_las_partes(partes: list[Path]) -> tuple[int, dict, dict]:
    """(total nacional, {provincia: total}, {sección de 10 cifras: habitantes}) del ZIP unido, solo con dato numérico."""
    with tempfile.TemporaryDirectory() as t:
        union = Path(t) / "65034.csv.zip"
        h = hashlib.sha256()
        with open(union, "wb") as out:
            for p in partes:
                datos = p.read_bytes()
                h.update(datos)
                out.write(datos)
        if h.hexdigest() != SHA256_ZIP_65034:
            raise AssertionError(f"la unión de las partes no es el ZIP del INE: {h.hexdigest()}")
        nacional, provincias, secciones = None, {}, {}
        with zipfile.ZipFile(union) as z, z.open("65034.csv") as f:
            for linea in _lineas_del_periodo(f):
                campos = linea.decode("utf-8").rstrip("\r\n").split("\t")
                total = campos[7]
                if total == '""':  # el INE marca así la sección que no existe ese año: no es un dato
                    continue
                valor = int(total.replace(".", ""))  # «.» y «..» (no publicado) romperían aquí a propósito
                if campos[3]:
                    secciones[campos[3][:10]] = valor
                elif campos[2]:
                    continue  # municipio
                elif campos[1]:
                    provincias[campos[1][:2]] = valor
                else:
                    nacional = valor
        return nacional, provincias, secciones


def escribir_extracto(destino: Path, nacional: int, provincias: dict, secciones: dict) -> None:
    cabecera = [
        "# PROYECTO: Diputado de Distrito", "# VERSIÓN: 1.0.0", "# FECHA: 2026-12-18", "# ANTERIOR: ninguna (fichero nuevo)",
        "# QUÉ ES: extracto de la tabla INE 65034 (periodo 2025, Sexo Total, Edad «Todas las edades») del ZIP motor/inputs/65034.csv.zip,",
        f"#   sha256 {SHA256_ZIP_65034} (unión de motor/inputs/partes/65034.csv.zip.part00…03): total nacional, total de cada provincia",
        "#   y habitantes de cada sección con dato (se omiten las 338 marcadas «\"\"» por el INE, sección inexistente ese año), sin puntos de miles.",
        "#   Lo lee pruebas/tests/test_contraste_padron_oficial.py porque la imagen de CI no lleva motor/inputs/.",
        "#   Regenerar: python pruebas/tests/test_contraste_padron_oficial.py --regenerar-fixture",
        "nivel,codigo,poblacion", f"nacional,ES,{nacional}"]
    cuerpo = [f"provincia,{k},{provincias[k]}" for k in sorted(provincias)] + [f"seccion,{k},{secciones[k]}" for k in sorted(secciones)]
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n".join(cabecera + cuerpo) + "\n", encoding="utf-8")


def leer_extracto(path: Path) -> tuple[int, dict, dict]:
    nacional, provincias, secciones = None, {}, {}
    for f in _filas(path):
        v = int(f["poblacion"])
        if f["nivel"] == "nacional":
            nacional = v
        elif f["nivel"] == "provincia":
            provincias[f["codigo"]] = v
        else:
            assert f["nivel"] == "seccion", f
            secciones[f["codigo"]] = v
    return nacional, provincias, secciones


def porcentaje(diferencia: int, oficial: int) -> str:
    """Diferencia en % con tres decimales, en aritmética exacta (mitades al par), con el formato del CSV («-0.058»)."""
    m = round(Fraction(diferencia * 100 * 1000, oficial))
    return f"{'-' if m < 0 else ''}{abs(m) // 1000}.{abs(m) % 1000:03d}"


def recalcular(extracto: tuple[int, dict, dict], rd: dict[str, int]) -> list[list[str]]:
    """Las filas del contraste, una por provincia del RD 1117/2025: oficial, total INE, suma de sus secciones, diferencia y %."""
    _, provincias, secciones = extracto
    suma: dict[str, int] = {}
    for cusec, habitantes in secciones.items():
        suma[cusec[:2]] = suma.get(cusec[:2], 0) + habitantes
    filas = []
    for codigo in sorted(rd):
        dif = provincias[codigo] - rd[codigo]
        filas.append([codigo, str(rd[codigo]), str(provincias[codigo]), str(suma.get(codigo, 0)), str(dif), porcentaje(dif, rd[codigo])])
    return filas


def filas_distintas(csv_path: Path, extracto: tuple[int, dict, dict], rd: dict[str, int]) -> list[str]:
    """Una línea por fila del CSV que no es la recalculada (o por fila que sobra o falta)."""
    esperadas = recalcular(extracto, rd)
    reales = [[f[c] for c in COLUMNAS] for f in _filas(csv_path)]
    errores = []
    if [r[0] for r in reales] != [e[0] for e in esperadas]:
        errores.append(f"códigos de provincia distintos: {[r[0] for r in reales]} ≠ {[e[0] for e in esperadas]}")
        return errores
    for real, esperada in zip(reales, esperadas):
        if real != esperada:
            errores.append(f"provincia {real[0]}: CSV {real[1:]} ≠ recalculado {esperada[1:]}")
    return errores


def rd_oficial() -> dict[str, int]:
    return {f["codigo"]: int(f["poblacion"]) for f in _filas(RD1117)}


class ContrasteRecalculado(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.extracto = leer_extracto(EXTRACTO)
        cls.rd = rd_oficial()

    def test_el_extracto_es_el_fijado(self):
        self.assertEqual(hashlib.sha256(EXTRACTO.read_bytes()).hexdigest(), SHA256_EXTRACTO)
        self.assertIn(SHA256_ZIP_65034, EXTRACTO.read_text(encoding="utf-8")[:1500])
        self.assertIn(f"{SHA256_ZIP_65034}  inputs/65034.csv.zip", MANIFEST.read_text(encoding="utf-8"))  # el ZIP del que sale es el del repositorio

    def test_las_52_filas_del_contraste_se_recalculan_una_a_una(self):
        self.assertEqual(filas_distintas(CONTRASTE, self.extracto, self.rd), [])
        # foto: 2026-12-18 conteos de una fuente inmutable (padrón 2025 del ZIP del INE y RD 1117/2025), no un cierre del proyecto
        self.assertEqual((len(self.rd), len(self.extracto[1]), len(self.extracto[2])), (52, 52, 36554))
        self.assertEqual(len(_filas(CONTRASTE)), 52)

    def test_suma_de_secciones_igual_al_total_provincial_y_total_nacional(self):
        nacional, provincias, _ = self.extracto
        for f in recalcular(self.extracto, self.rd):
            self.assertEqual(f[2], f[3], f[0])  # secciones = total provincial del INE, exacto
        self.assertEqual(sum(provincias.values()), nacional)
        # foto: 2026-12-18 totales de la fuente inmutable (INE 65034 periodo 2025; RD 1117/2025, anexo): contenido de un dato oficial
        self.assertEqual((nacional, sum(self.rd.values())), (49128297, 49114494))

    def test_rango_provincial_medido(self):
        pct = {f[0]: Fraction(f[5]) for f in recalcular(self.extracto, self.rd)}  # % con tres decimales, recalculado arriba
        minimo, maximo = min(pct.values()), max(pct.values())
        self.assertEqual((minimo, maximo), (Fraction("-0.391"), Fraction("0.999")))
        self.assertEqual({k for k, v in pct.items() if v == minimo}, {"04", "08"})  # Almería y Barcelona
        self.assertEqual({k for k, v in pct.items() if v == maximo}, {"07"})  # Baleares
        nacional, _, _ = self.extracto
        self.assertEqual(porcentaje(nacional - sum(self.rd.values()), sum(self.rd.values())), "0.028")
        politica = DOC_POLITICA.read_text(encoding="utf-8")
        for texto in (politica, DOC_REGLA.read_text(encoding="utf-8")):
            self.assertIn("−0,39 %…+1,00 %", texto)  # el rango que citan los documentos es el medido (2 decimales de −0,391 % y +0,999 %)
        for medido in ("−0,391 % en Almería y Barcelona", "+0,999 % en Baleares", "en España es +0,028 %"):
            self.assertIn(medido, politica)


class EdicionesAManoCaen(unittest.TestCase):
    """Controles negativos: cambiar un valor en una copia debe hacer fallar la comparación (y la copia sin cambios, no)."""

    @classmethod
    def setUpClass(cls):
        cls.extracto = leer_extracto(EXTRACTO)
        cls.rd = rd_oficial()
        cls.lineas = CONTRASTE.read_text(encoding="utf-8").splitlines()

    def _copia(self, directorio: str, lineas: list[str]) -> Path:
        p = Path(directorio) / "contraste.csv"
        p.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        return p

    def test_la_copia_sin_editar_pasa(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(filas_distintas(self._copia(t, self.lineas), self.extracto, self.rd), [])

    def test_cualquier_columna_numerica_editada_cae(self):
        for codigo in ("01", "07", "52"):
            i = next(n for n, l in enumerate(self.lineas) if l.startswith(codigo + ","))
            celdas = self.lineas[i].split(",")
            for col in range(1, 6):
                editada = list(celdas)
                editada[col] = editada[col][:-1] + ("1" if editada[col][-1] != "1" else "2")
                lineas = list(self.lineas)
                lineas[i] = ",".join(editada)
                with tempfile.TemporaryDirectory() as t:
                    res = filas_distintas(self._copia(t, lineas), self.extracto, self.rd)
                self.assertEqual(len(res), 1, (codigo, col, res))
                self.assertTrue(res[0].startswith(f"provincia {codigo}:"), res)

    def test_fila_que_falta_o_que_sobra_cae(self):
        i = next(n for n, l in enumerate(self.lineas) if l.startswith("30,"))
        with tempfile.TemporaryDirectory() as t:
            sin = self.lineas[:i] + self.lineas[i + 1:]
            self.assertIn("códigos de provincia distintos", filas_distintas(self._copia(t, sin), self.extracto, self.rd)[0])
            de_mas = self.lineas + [self.lineas[i]]
            self.assertIn("códigos de provincia distintos", filas_distintas(self._copia(t, de_mas), self.extracto, self.rd)[0])

    def test_el_total_se_recalcula_desde_las_secciones_no_se_copia(self):
        nacional, provincias, secciones = self.extracto
        cusec = next(k for k in sorted(secciones) if k.startswith("42"))  # Soria
        tocado = dict(secciones)
        tocado[cusec] += 1  # una sección con un habitante más: la suma de Soria ya no es el total del INE
        res = filas_distintas(CONTRASTE, (nacional, provincias, tocado), self.rd)
        self.assertEqual(len(res), 1)
        self.assertTrue(res[0].startswith("provincia 42:"), res)


class ExtractoFrenteAlZipReal(unittest.TestCase):
    def test_el_extracto_es_lo_que_sale_de_las_partes_del_repositorio(self):
        partes = sorted(PARTES.glob("65034.csv.zip.part*"))
        if not partes:  # la imagen Docker de CI no lleva motor/inputs/ (.dockerignore): allí valen el sha256 y el manifiesto de la clase de arriba
            return
        self.assertEqual(len(partes), 4)
        self.assertEqual(extraer_de_las_partes(partes), leer_extracto(EXTRACTO))


if __name__ == "__main__":
    if sys.argv[1:] == ["--regenerar-fixture"]:
        partes_ = sorted(PARTES.glob("65034.csv.zip.part*"))
        escribir_extracto(EXTRACTO, *extraer_de_las_partes(partes_))
        print(f"{EXTRACTO.relative_to(ROOT)} sha256 {hashlib.sha256(EXTRACTO.read_bytes()).hexdigest()}")
    else:
        unittest.main()
