"""PROYECTO: Diputado de Distrito
PRUEBA: reconstrucción de las entradas de M01 desde fuentes públicas (`motor/herramientas/reconstruir_paquete_fuentes.py`).
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: M-A1-15 (hallazgo H-A1-01): la herramienta debe fallar cerrado ante una huella que no case y dar por buena una entrada solo si su sha256 es el
  registrado. Sin red: el espejo se prueba con una copia local y un descargador inyectado; el padrón, con las filas reales de Soria versionadas
  (`motor/ejemplos/soria_2025/datos/`) y el sha256 que registra el contrato de nac42 (valor de la ejecución P10 de producción, no recalculado aquí).
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import reconstruir_paquete_fuentes as rpf  # noqa: E402

SORIA_CSV = ROOT / "motor/ejemplos/soria_2025/datos/poblacion_soria_2025.csv"


def sha(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def zip_de(miembros: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:
        for n, d in miembros.items():
            z.writestr(n, d)
    return out.getvalue()


class PadronNacional(unittest.TestCase):
    """Las filas reales de Soria, metidas en una tabla nacional con filas que NO deben entrar, reproducen el sha256 del contrato."""

    def test_soria_reproduce_la_huella_del_contrato(self):
        # foto: 2026-12-18 huellas de la ejecución P10 47096278205 de nac42 (contrato vigente), independientes de esta herramienta
        from herramientas import adquirir_fuentes_oficiales as aq
        reales = SORIA_CSV.read_bytes()
        señuelos = (
            "Total Nacional\t05 Ávila\t05001 Adanero\t0500101001 Adanero sección 01001\tTotal\tTodas las edades\t2025\t999\r\n"  # otra provincia
            "Total Nacional\t42 Soria\t42001 Abejar\t4200101001 Abejar sección 01001\tHombres\tTodas las edades\t2025\t140\r\n"  # otro sexo
            "Total Nacional\t42 Soria\t42001 Abejar\t4200101001 Abejar sección 01001\tTotal\t0 años\t2025\t3\r\n"  # otra edad
            "Total Nacional\t42 Soria\t42001 Abejar\t\tTotal\tTodas las edades\t2025\t285\r\n"  # total municipal, sin sección
        ).encode("utf-8")
        nacional = zip_de({"65034.csv": reales + señuelos})
        decl = {"population_validation": {}}
        extracto = rpf.extracto_padron(nacional, decl, 2025, ["42"])
        self.assertNotIn(b"Hombres", extracto)  # el extracto solo deja Periodo, Sexo y Edad del contrato...
        self.assertNotIn(b"0 a\xc3\xb1os", extracto)
        filtrado, cheques = aq._filter_population(extracto, decl, 2025, ["42"])  # ...y la provincia la elige la propia adquisición
        self.assertNotIn(b"Adanero", filtrado)
        self.assertEqual(cheques["rows"], 218)
        self.assertEqual(cheques["selected_section_population_total"], 90183)
        self.assertEqual(sha(aq._zip_single("65034.csv", filtrado)), "42250da4bb65052d809f3eecd9f523eac26ce4e5cea263e54af50883fcd71254")

    def test_falta_una_columna_obligatoria(self):
        nacional = zip_de({"65034.csv": "Provincias\tSecciones\tTotal\r\n".encode("utf-8")})
        with self.assertRaises(rpf.ErrorReconstruccion) as c:
            rpf.extracto_padron(nacional, {"population_validation": {}}, 2025, ["42"])
        self.assertEqual(c.exception.codigo, "PADRON_SIN_COLUMNAS")


class FuentesVersionadas(unittest.TestCase):
    def _entradas(self, d: Path, *, manifiesto_total: str | None = None, alterar_parte: bool = False, quitar_parte: bool = False) -> Path:
        partes = [b"parte-cero|", b"parte-uno|", b"parte-dos"]
        total = b"".join(partes)
        (d / "partes").mkdir()
        sumas = []
        for i, p in enumerate(partes):
            (d / "partes" / f"65034.csv.zip.part{i:02d}").write_bytes(p)
            sumas.append(f"{sha(p)}  65034.csv.zip.part{i:02d}")
        (d / "partes" / "MANIFEST_PARTES.sha256").write_text("\n".join(sumas) + "\n", encoding="utf-8")
        (d / "MANIFEST.sha256").write_text(f"{manifiesto_total or sha(total)}  inputs/65034.csv.zip\n", encoding="utf-8")
        if alterar_parte:
            (d / "partes" / "65034.csv.zip.part01").write_bytes(b"parte-UNO|")
        if quitar_parte:
            (d / "partes" / "65034.csv.zip.part02").unlink()
        return d

    def test_partes_correctas(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(rpf.leer_padron_nacional(self._entradas(Path(t))), b"parte-cero|parte-uno|parte-dos")

    def test_parte_alterada(self):
        with tempfile.TemporaryDirectory() as t, self.assertRaises(rpf.ErrorReconstruccion) as c:
            rpf.leer_padron_nacional(self._entradas(Path(t), alterar_parte=True))
        self.assertEqual(c.exception.codigo, "PARTE_SHA_DISTINTO")
        self.assertIn("65034.csv.zip.part01", c.exception.detalle)

    def test_parte_ausente(self):
        with tempfile.TemporaryDirectory() as t, self.assertRaises(rpf.ErrorReconstruccion) as c:
            rpf.leer_padron_nacional(self._entradas(Path(t), quitar_parte=True))
        self.assertEqual(c.exception.codigo, "PARTE_AUSENTE")
        self.assertIn("65034.csv.zip.part02", c.exception.detalle)

    def test_total_que_no_casa_con_el_manifiesto(self):
        with tempfile.TemporaryDirectory() as t, self.assertRaises(rpf.ErrorReconstruccion) as c:
            rpf.leer_padron_nacional(self._entradas(Path(t), manifiesto_total="0" * 64))
        self.assertEqual(c.exception.codigo, "FUENTE_SHA_DISTINTO")

    def test_sin_manifiesto(self):
        with tempfile.TemporaryDirectory() as t, self.assertRaises(rpf.ErrorReconstruccion) as c:
            rpf.leer_padron_nacional(Path(t))
        self.assertEqual(c.exception.codigo, "SIN_MANIFIESTO")


class EspejoPublico(unittest.TestCase):
    URL = "https://www.ine.es/geoserver/x?CPRO=99"

    def _indice(self, contenido: bytes, **extra) -> dict:
        ficha = {"asset": "secciones_2025_99.geojson", "sha256": sha(contenido), **extra}
        return {"repositorio": "dueño/repo", "release_tag": "fuente-prueba", "piezas": {self.URL: ficha}}

    def test_lectura_local_correcta(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "secciones_2025_99.geojson").write_bytes(b"{}")
            e = rpf.Espejo(self._indice(b"{}"), Path(t))
            self.assertEqual(e.leer(self.URL), b"{}")
            self.assertEqual(e.usadas[0]["sha256"], sha(b"{}"))

    def test_huella_distinta_falla_cerrado(self):
        with tempfile.TemporaryDirectory() as t, self.assertRaises(rpf.ErrorReconstruccion) as c:
            (Path(t) / "secciones_2025_99.geojson").write_bytes(b'{"alterado": 1}')
            rpf.Espejo(self._indice(b"{}"), Path(t)).leer(self.URL)
        self.assertEqual(c.exception.codigo, "ESPEJO_HUELLA_DISTINTA")

    def test_asset_ausente(self):
        with tempfile.TemporaryDirectory() as t, self.assertRaises(rpf.ErrorReconstruccion) as c:
            rpf.Espejo(self._indice(b"{}"), Path(t)).leer(self.URL)
        self.assertEqual(c.exception.codigo, "ESPEJO_ASSET_AUSENTE")

    def test_url_fuera_del_indice_no_va_al_ine(self):
        with self.assertRaises(rpf.ErrorReconstruccion) as c:
            rpf.Espejo(self._indice(b"{}"), descargar=lambda u: self.fail("no debe descargar")).leer(self.URL + "&page=2")
        self.assertEqual(c.exception.codigo, "FUENTE_SIN_ESPEJO")

    def test_pieza_sin_huella(self):
        indice = self._indice(b"{}")
        indice["piezas"][self.URL]["sha256"] = None
        with self.assertRaises(rpf.ErrorReconstruccion) as c:
            rpf.Espejo(indice, descargar=lambda u: self.fail("no debe descargar")).leer(self.URL)
        self.assertEqual(c.exception.codigo, "ESPEJO_PIEZA_SIN_HUELLA")

    def test_descarga_de_la_release_con_la_url_esperada(self):
        pedidas = []
        e = rpf.Espejo(self._indice(b"{}"), descargar=lambda u: pedidas.append(u) or b"{}")
        self.assertEqual(e.leer(self.URL), b"{}")
        self.assertEqual(pedidas, ["https://github.com/dueño/repo/releases/download/fuente-prueba/secciones_2025_99.geojson"])
        e2 = rpf.Espejo(self._indice(b"{}", release_tag="fuente-otra-edicion"), descargar=lambda u: pedidas.append(u) or b"{}")
        e2.leer(self.URL)
        self.assertTrue(pedidas[-1].startswith("https://github.com/dueño/repo/releases/download/fuente-otra-edicion/"))


class FechaDelDbf(unittest.TestCase):
    """GDAL escribe en la cabecera del .dbf la fecha del día (bytes 1-3: año-1900, mes, día): lo único del shapefile que sale del reloj."""

    @staticmethod
    def _zip(dia: int, geometria: bytes = b"geometria") -> bytes:
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            for nombre, datos in (("seccionado.cpg", b"UTF-8"),
                                  ("seccionado.dbf", bytes([3, 126, 12, dia]) + b"\x00" * 28 + b"registros"),
                                  ("seccionado.shp", geometria)):
                info = zipfile.ZipInfo(nombre, date_time=(2025, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                z.writestr(info, datos)
        return out.getvalue()

    def test_lee_la_fecha(self):
        self.assertEqual(rpf.fecha_dbf(self._zip(18)), date(2026, 12, 18))
        self.assertIsNone(rpf.fecha_dbf(zip_de({"otro.txt": b"x"})))

    def test_cambia_solo_los_tres_bytes(self):
        cambiado = rpf.con_fecha_dbf(self._zip(18), date(2026, 12, 3))
        self.assertEqual(sha(cambiado), sha(self._zip(3)))  # el ZIP que habría escrito GDAL el día 3
        with zipfile.ZipFile(io.BytesIO(cambiado)) as z:
            self.assertEqual(z.read("seccionado.dbf")[:4], b"\x03\x7e\x0c\x03")
            self.assertEqual(z.read("seccionado.shp"), b"geometria")
            self.assertEqual([i.filename for i in z.infolist()], ["seccionado.cpg", "seccionado.dbf", "seccionado.shp"])

    def test_recupera_la_fecha_que_reproduce_la_huella(self):
        self.assertEqual(rpf.buscar_fecha_dbf(self._zip(18), sha(self._zip(3)), date(2026, 11, 1), date(2026, 12, 18)), date(2026, 12, 3))

    def test_si_la_geometria_cambia_ninguna_fecha_lo_explica(self):
        self.assertIsNone(rpf.buscar_fecha_dbf(self._zip(18), sha(self._zip(3, b"otra geometria")), date(2026, 11, 1), date(2026, 12, 18)))


class Registro(unittest.TestCase):
    def test_contrato_real_de_soria(self):
        # foto: 2026-12-18 contrato vigente de nac42 y su última generación registrada (P10 y P00 run 47096278205)
        r = rpf.huellas_registradas("nac42")
        self.assertEqual({e["ruta"]: e["sha256"] for e in r["entradas"]}, {
            "inputs/65034.csv.zip": "42250da4bb65052d809f3eecd9f523eac26ce4e5cea263e54af50883fcd71254",
            "inputs/seccionado_2025.zip": "4e397ede4d039fc3e6d971abaad11543d075a1f9abf78bc42c381c51e8cb0eb4"})
        self.assertEqual({e["ruta"]: e["bytes"] for e in r["entradas"]}, {"inputs/65034.csv.zip": 3965, "inputs/seccionado_2025.zip": 415462})
        self.assertEqual((r["secciones"], r["poblacion"], r["provincias"]), (218, 90183, ["42"]))
        self.assertEqual(r["package_sha256"], "ad546df59cc464896cd55d04f9f48bdf48db709a3f8ebb9dbd86c9e6cdfda14c")
        self.assertEqual(r["recibo"]["run_id"], 47096278205)
        self.assertEqual(r["generacion"]["source_manifest_sha256"], "2ca49859d3fa6a5ff308fa23562bf9e0a09dabf90c36017d25058fb3d9a8abe4")

    def test_territorio_sin_contrato(self):
        with self.assertRaises(rpf.ErrorReconstruccion) as c:
            rpf.huellas_registradas("zz99")
        self.assertEqual(c.exception.codigo, "SIN_CONTRATO")


class Verificacion(unittest.TestCase):
    """`verificar` con un contrato sintético y una reconstrucción ya escrita: coincide, difiere en un fichero concreto o falla cerrado."""

    PADRON, SECCIONADO = b"padron-reconstruido", b"seccionado-reconstruido"

    def _raiz(self, t: Path, sha_padron: str | None = None) -> Path:
        carpeta = t / "motor/territorios/xx99/config"
        carpeta.mkdir(parents=True)
        contrato = f"""
validation:
  source_baseline: {{edition: '2025', population_year: 2025, section_year: 2025, population_total: 1234, target_section_count: 3,
    package_sha256: {'ab' * 32}}}
generation_state:
  package_sha256: {'ab' * 32}
  source_inputs:
  - {{path: inputs/65034.csv.zip, sha256: {sha_padron or sha(self.PADRON)}, role: population}}
  - {{path: inputs/seccionado_2025.zip, sha256: {sha(self.SECCIONADO)}, role: target_sectioning}}
territory_contract: {{province_codes: ['99']}}
resolved_source_contract:
  sources:
    population: {{artifact: {{path: inputs/65034.csv.zip, sha256: {sha_padron or sha(self.PADRON)}, bytes: {len(self.PADRON)}}}}}
    sectioning: {{artifact: {{path: inputs/seccionado_2025.zip, sha256: {sha(self.SECCIONADO)}, bytes: {len(self.SECCIONADO)}}}}}
"""
        (carpeta / "xx99_2025.yaml").write_text(contrato, encoding="utf-8")
        return t

    def _reconstruccion(self, t: Path, *, secciones: int = 3, poblacion: int = 1234, padron: bytes | None = None) -> Path:
        r = t / "reconstruida"
        (r / "inputs").mkdir(parents=True)
        (r / "inputs/65034.csv.zip").write_bytes(padron if padron is not None else self.PADRON)
        (r / "inputs/seccionado_2025.zip").write_bytes(self.SECCIONADO)
        (r / "reconstruccion.json").write_text(json.dumps({
            "recuento": {"secciones": secciones, "poblacion": poblacion}, "fecha_dbf": "2026-12-03", "fecha_dbf_origen": "indicada",
            "entorno": {"gdal": "3.10.3"}, "entradas": {}}), encoding="utf-8")
        return r

    def test_coincide(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            raiz = self._raiz(t)
            r = rpf.verificar("xx99", reconstruido=self._reconstruccion(t), raiz=raiz)
        self.assertTrue(r["ok"])
        estados = [e for e, _, _ in r["lineas"]]
        self.assertEqual(estados.count("COINCIDE"), 4)  # dos entradas y dos recuentos
        self.assertEqual(estados[-1], "NO VERIFICABLE")  # el paquete completo se informa siempre, nunca se da por bueno
        self.assertIn("ab" * 32, r["lineas"][-1][2])

    def test_una_entrada_difiere_y_se_dice_cual(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            raiz = self._raiz(t)
            r = rpf.verificar("xx99", reconstruido=self._reconstruccion(t, padron=b"otro padron"), raiz=raiz)
        self.assertFalse(r["ok"])
        malas = [(que, det) for e, que, det in r["lineas"] if e == "DIFIERE"]
        self.assertEqual(len(malas), 1)
        self.assertEqual(malas[0][0], "inputs/65034.csv.zip")
        self.assertIn(sha(self.PADRON), malas[0][1])
        self.assertIn(sha(b"otro padron"), malas[0][1])

    def test_el_recuento_distinto_del_baseline_difiere(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            raiz = self._raiz(t)
            r = rpf.verificar("xx99", reconstruido=self._reconstruccion(t, secciones=2), raiz=raiz)
        self.assertFalse(r["ok"])
        self.assertIn(("DIFIERE", "recuento de secciones", "source_baseline 3, reconstruido 2"), r["lineas"])

    def test_se_vuelven_a_medir_los_ficheros_no_se_fia_del_json(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            raiz = self._raiz(t)
            rec = self._reconstruccion(t)
            (rec / "inputs/seccionado_2025.zip").write_bytes(b"manipulado despues de reconstruir")
            r = rpf.verificar("xx99", reconstruido=rec, raiz=raiz)
            self.assertFalse(r["ok"])
            (rec / "inputs/seccionado_2025.zip").unlink()
            with self.assertRaises(rpf.ErrorReconstruccion) as c:
                rpf.verificar("xx99", reconstruido=rec, raiz=raiz)
            self.assertEqual(c.exception.codigo, "FICHERO_AUSENTE")

    def test_no_escribe_en_el_repositorio(self):
        with tempfile.TemporaryDirectory() as t:  # un «repositorio» de mentira: si la guarda fallara, no se escribiría en el real
            raiz = Path(t)
            for destino in (raiz / "salida", raiz):
                with self.assertRaises(rpf.ErrorReconstruccion) as c:
                    rpf.reconstruir("nac42", destino, raiz=raiz)
                self.assertEqual(c.exception.codigo, "SALIDA_EN_REPOSITORIO")
            self.assertFalse((raiz / "salida").exists())


class Reconstruccion(unittest.TestCase):
    """`reconstruir` de punta a punta con la adquisición sustituida (sin red ni padrón nacional): lo que se escribe, cómo se trata la fecha del `.dbf` y que
    `coincide` se mide contra la huella del contrato, nunca se afirma. Un mutante que dé siempre `coincide: True` o que no recupere la fecha lo ve."""

    PADRON = b"padron-reconstruido"
    CPG = b"UTF-8"

    @classmethod
    def _zip(cls, dia: int, geometria: bytes = b"geometria") -> bytes:
        return FechaDelDbf._zip(dia, geometria)

    def _raiz(self, t: Path) -> Path:
        raiz = t / "repo"
        carpeta = raiz / "motor/territorios/xx99/config"
        carpeta.mkdir(parents=True)
        esperado = self._zip(3)  # el ZIP que registró el contrato: el que GDAL escribió el 3-12
        contrato = f"""
validation:
  source_baseline: {{edition: '2025', population_year: 2025, section_year: 2025, population_total: 1234, target_section_count: 3,
    package_sha256: {'ab' * 32}}}
generation_state:
  package_sha256: {'ab' * 32}
  source_inputs:
  - {{path: inputs/65034.csv.zip, sha256: {sha(self.PADRON)}, role: population}}
  - {{path: inputs/seccionado_2025.zip, sha256: {sha(esperado)}, role: target_sectioning}}
territory_contract: {{province_codes: ['99']}}
resolved_source_contract:
  sources:
    population: {{artifact: {{path: inputs/65034.csv.zip, sha256: {sha(self.PADRON)}, bytes: {len(self.PADRON)}}}}}
    sectioning: {{artifact: {{path: inputs/seccionado_2025.zip, sha256: {sha(esperado)}, bytes: {len(esperado)}}}}}
"""
        (carpeta / "xx99_2025.yaml").write_text(contrato, encoding="utf-8")
        (carpeta / "fuentes_oficiales.yaml").write_text("territory: {population_year: 2025}\n", encoding="utf-8")
        return raiz

    def _reconstruir(self, t: Path, *, fecha: str = "auto", zip_del_dia: bytes | None = None, decision: str = "READY", sin_seccionado: bool = False):
        from herramientas import adquirir_fuentes_oficiales as aq  # noqa: PLC0415
        raiz = self._raiz(t)
        zip_del_dia = zip_del_dia if zip_del_dia is not None else self._zip(18)  # lo que escribiría GDAL «hoy» (18-12)

        def adquirir(*, evidence_dir, **_):
            mat = Path(evidence_dir) / "materialized/inputs"
            mat.mkdir(parents=True)
            (mat / "65034.csv.zip").write_bytes(self.PADRON)
            if not sin_seccionado:
                (mat / "seccionado_2025.zip").write_bytes(zip_del_dia)
            inventario = {"sources": [{"source_id": "poblacion_por_sexo_y_edad", "content_checks": {"rows": 3, "selected_section_population_total": 1234}}]}
            return None, inventario, None, {"decision": decision, "reasons": ["motivo de prueba"]}

        with mock.patch.object(aq, "acquire", adquirir), mock.patch.object(aq, "load_yaml", lambda *_: {}), \
                mock.patch.object(aq, "cargar_indice_espejo", lambda *_: {}), \
                mock.patch.object(rpf, "leer_padron_nacional", lambda *_: b"nacional"), \
                mock.patch.object(rpf, "extracto_padron", lambda *_a, **_k: self.PADRON):
            salida = t / "fuera"
            informe = rpf.reconstruir("xx99", salida, raiz=raiz, fecha=fecha, hoy=date(2026, 12, 18))
        return informe, salida

    def _lineas_difiere(self, informe: dict) -> dict:
        return {que: det for est, que, det in rpf.comparar(informe)["lineas"] if est == "DIFIERE"}

    def test_auto_recupera_la_fecha_y_las_dos_entradas_coinciden(self):
        with tempfile.TemporaryDirectory() as t:
            informe, salida = self._reconstruir(Path(t))
            self.assertEqual(informe["fecha_dbf"], "2026-12-03")
            self.assertTrue(informe["fecha_dbf_origen"].startswith("recuperada"))
            self.assertEqual(informe["fecha_dbf_modo"], "auto")
            self.assertTrue(all(e["coincide"] for e in informe["entradas"].values()))
            self.assertEqual((salida / "inputs/seccionado_2025.zip").read_bytes(), self._zip(3))
            self.assertEqual((salida / "inputs/65034.csv.zip").read_bytes(), self.PADRON)
            self.assertEqual(json.loads((salida / "reconstruccion.json").read_text(encoding="utf-8"))["fecha_dbf"], "2026-12-03")
            self.assertEqual(informe["recuento"], {"secciones": 3, "poblacion": 1234})
            self.assertTrue(rpf.comparar(informe)["ok"])

    def test_ninguna_deja_la_fecha_del_dia_no_coincide_y_lo_dice(self):
        with tempfile.TemporaryDirectory() as t:
            informe, salida = self._reconstruir(Path(t), fecha="ninguna")
            self.assertEqual(informe["fecha_dbf"], "2026-12-18")
            self.assertEqual(informe["fecha_dbf_modo"], "ninguna")
            self.assertTrue(informe["entradas"]["inputs/65034.csv.zip"]["coincide"])
            self.assertFalse(informe["entradas"]["inputs/seccionado_2025.zip"]["coincide"])
            self.assertEqual((salida / "inputs/seccionado_2025.zip").read_bytes(), self._zip(18))
            difiere = self._lineas_difiere(informe)
            self.assertEqual(list(difiere), ["inputs/seccionado_2025.zip"])
            self.assertIn("no se buscó la fecha del .dbf", difiere["inputs/seccionado_2025.zip"])
            self.assertNotIn("ninguna fecha del .dbf entre", difiere["inputs/seccionado_2025.zip"])  # no se puede afirmar lo que no se buscó
            self.assertFalse(rpf.comparar(informe)["ok"])

    def test_fecha_indicada_correcta_coincide(self):
        with tempfile.TemporaryDirectory() as t:
            informe, _ = self._reconstruir(Path(t), fecha="2026-12-03")
            self.assertEqual(informe["fecha_dbf_origen"], "indicada con --fecha-dbf")
            self.assertEqual(informe["fecha_dbf_modo"], "indicada")
            self.assertTrue(all(e["coincide"] for e in informe["entradas"].values()))

    def test_fecha_indicada_equivocada_no_coincide_y_lo_dice(self):
        with tempfile.TemporaryDirectory() as t:
            informe, _ = self._reconstruir(Path(t), fecha="2026-12-04")
            self.assertFalse(informe["entradas"]["inputs/seccionado_2025.zip"]["coincide"])
            detalle = self._lineas_difiere(informe)["inputs/seccionado_2025.zip"]
            self.assertIn("con la fecha indicada (2026-12-04) no coincide", detalle)
            self.assertNotIn("ninguna fecha del .dbf entre", detalle)

    def test_si_la_geometria_cambia_la_busqueda_no_encuentra_fecha_y_lo_dice(self):
        with tempfile.TemporaryDirectory() as t:
            informe, salida = self._reconstruir(Path(t), zip_del_dia=self._zip(18, b"otra geometria"))
            self.assertFalse(informe["entradas"]["inputs/seccionado_2025.zip"]["coincide"])
            self.assertEqual(informe["fecha_dbf_origen"], "escrita por GDAL (la del día)")
            self.assertEqual((salida / "inputs/seccionado_2025.zip").read_bytes(), self._zip(18, b"otra geometria"))
            self.assertIn("ninguna fecha del .dbf entre 2026-11-01 y hoy lo explica", self._lineas_difiere(informe)["inputs/seccionado_2025.zip"])

    def test_un_informe_sin_modo_de_fecha_no_afirma_que_se_buscara(self):
        informe = {"entradas": {"inputs/seccionado_2025.zip": {"coincide": False, "esperado_sha256": "a" * 64, "esperado_bytes": 1, "sha256": "b" * 64, "bytes": 1}},
                   "recuento": {}, "fecha_dbf": "2026-12-18", "fecha_dbf_origen": "x", "entorno": {"gdal": "3.10.3"},
                   "_registro": {"package_sha256": "c" * 64, "recibo": None, "generacion": None, "secciones": None, "poblacion": None}}
        detalle = self._lineas_difiere(informe)["inputs/seccionado_2025.zip"]
        self.assertIn("no consta cómo se trató la fecha del .dbf", detalle)
        self.assertNotIn("ninguna fecha del .dbf entre", detalle)

    def test_adquisicion_bloqueada_falla_cerrado(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(rpf.ErrorReconstruccion) as c:
                self._reconstruir(Path(t), decision="BLOCKED")
            self.assertEqual(c.exception.codigo, "ADQUISICION_BLOQUEADA")
            self.assertIn("motivo de prueba", str(c.exception))
            self.assertFalse((Path(t) / "fuera/inputs").exists())

    def test_entrada_que_la_adquisicion_no_produce_falla_cerrado(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(rpf.ErrorReconstruccion) as c:
                self._reconstruir(Path(t), sin_seccionado=True)
            self.assertEqual(c.exception.codigo, "ENTRADA_NO_PRODUCIDA")


class FechaIndicada(unittest.TestCase):
    def test_fecha_dbf_invalida_falla_antes_de_trabajar(self):
        with tempfile.TemporaryDirectory() as raiz, tempfile.TemporaryDirectory() as fuera:
            for mala in ("mañana", "2026-13-40", ""):
                with self.assertRaises(rpf.ErrorReconstruccion) as c:
                    rpf.reconstruir("nac42", Path(fuera) / "s", raiz=Path(raiz), fecha=mala)
                self.assertEqual(c.exception.codigo, "FECHA_DBF_INVALIDA", mala)


class LineaDeOrdenes(unittest.TestCase):
    def _main(self, *args) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            codigo = rpf.main(list(args))
        return codigo, out.getvalue(), err.getvalue()

    def test_territorio_sin_contrato_sale_con_2(self):
        codigo, _, err = self._main("verificar", "zz99")
        self.assertEqual(codigo, 2)
        self.assertIn("RECONSTRUCCION_FALLA_CERRADO SIN_CONTRATO", err)

    def test_contra_el_contrato_real_una_reconstruccion_falsa_sale_con_1_y_nombra_el_fichero(self):
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            (r / "inputs").mkdir()
            (r / "inputs/65034.csv.zip").write_bytes(b"no es el padron de Soria")
            (r / "inputs/seccionado_2025.zip").write_bytes(b"no es el seccionado de Soria")
            (r / "reconstruccion.json").write_text(json.dumps({"recuento": {"secciones": 218, "poblacion": 90183}, "fecha_dbf": None,
                                                              "fecha_dbf_origen": "", "entorno": {}, "entradas": {}}), encoding="utf-8")
            codigo, out, _ = self._main("verificar", "nac42", "--reconstruido", str(r))
        self.assertEqual(codigo, 1)
        self.assertIn("DIFIERE", out)
        self.assertIn("inputs/65034.csv.zip", out)
        self.assertIn("42250da4bb65052d809f3eecd9f523eac26ce4e5cea263e54af50883fcd71254", out)  # lo esperado, del contrato
        self.assertIn("RECONSTRUCCION_DISTINTA nac42", out)


if __name__ == "__main__":
    unittest.main()
