"""T-737 (regresión de T-598b): el snapshot de EleccionesDB que lee el P12 desde R2 tiene productor, y todo producto «fijo» leído de R2 también.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
FECHA: 2026-12-07
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: la P00 de aut18 y aut19 (run 47507292269) salió con 51 en P12: sin el snapshot en R2 ni en Actions y sin ningún paso que lo subiera.

(a) Ensayo del P12 de aut18 con R2 simulado (nada va al R2 real): el P12 sin snapshot reproduce el fallo (51); tras el productor
    (`p15_snapshot`, pasos reales de P10) lo encuentra en R2 sin mirar Actions.
(b) Tabla de productos fijos (literal): cada `producto_r2.py bajar --fijo X` de los workflows tiene un `subir --fijo X`, y no hay
    lectores de `ci-productos/fijos` fuera de `producto_r2.py`.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows"
HERR = ROOT / "motor/herramientas" / "regenerar_snapshot_eleccionesdb.py"
REGISTRO = ROOT / "motor/configuracion" / "procedencia_eleccionesdb_legacy.json"
PIN_REAL = "668f8eeefe0c19f427367ee2b44f0050c30b93d39f7300fad3d6f381966d91fc"  # literal: ELECCIONESDB_SNAPSHOT_SHA256 de P10

# Productos fijos de R2 (ci-productos/fijos/<nombre>): quién los produce y quién los lee. Literal, no recalculado del código.
FIJOS = {
    # El P12 también siembra (respaldo: pasa de Actions a R2 un artefacto vigente y validado); el productor propio es p15_snapshot.
    "ddd-eleccionesdb-snapshot": {"productores": {("p10-fuentes", "p15_snapshot"), ("p10-fuentes", "p12_electorales")},
                                  "lectores": {("p10-fuentes", "p12_electorales"), ("p10-fuentes", "p15_snapshot")}},  # p15 relee lo que sembró
    "imagenes-distritos-ultimo": {"productores": {("p10-fuentes", "p14_imagenes")}, "lectores": {("p10-fuentes", "p14_imagenes")}},
}


def _doc(nombre: str) -> dict:
    return yaml.safe_load((WF / f"{nombre}.yml").read_text(encoding="utf-8"))


def _upstream_sqlite(ruta: Path, extra_votos: int = 0) -> Path:
    """Export upstream mínimo con Ceuta (aut18) y Melilla (aut19) de la elección 247 (Locales 2023) de EleccionesDB."""
    con = sqlite3.connect(ruta)
    con.executescript(
        """
        CREATE TABLE elecciones(id INTEGER,fecha TEXT);
        CREATE TABLE elecciones_fuentes(eleccion_id INTEGER,fuente TEXT,url_fuente TEXT,observaciones TEXT);
        CREATE TABLE territorios(id INTEGER,tipo TEXT,codigo_ccaa TEXT,codigo_provincia TEXT,codigo_municipio TEXT,codigo_distrito TEXT,codigo_seccion TEXT);
        CREATE TABLE resumen_territorial(eleccion_id INTEGER,territorio_id INTEGER);
        CREATE TABLE partidos(id INTEGER,siglas TEXT,denominacion TEXT);
        CREATE TABLE votos_territoriales(eleccion_id INTEGER,territorio_id INTEGER,partido_id INTEGER,votos INTEGER);
        """
    )
    con.execute("INSERT INTO elecciones VALUES(247,'2023-05-28')")
    con.execute("INSERT INTO elecciones_fuentes VALUES(247,'Gobierno','https://example.test/resultados','procedencia oficial')")
    for tid, ccaa, prov in ((1, "18", "51"), (2, "19", "52")):
        con.execute("INSERT INTO territorios VALUES(?,?,?,?,?,?,?)", (tid, "seccion", ccaa, prov, "001", "01", "1"))
        con.execute("INSERT INTO resumen_territorial VALUES(247,?)", (tid,))
        con.execute("INSERT INTO votos_territoriales VALUES(247,?,1,?)", (tid, 10 + tid + extra_votos))
    con.execute("INSERT INTO partidos VALUES(1,'P','Partido')")
    con.commit()
    con.close()
    return ruta


def _registro(carpeta: Path, pin: str, artefacto_id: int = 777) -> Path:
    ruta = carpeta / "registro.json"
    ruta.write_text(json.dumps({"schema": "ddd-eleccionesdb-legacy-provenance/1.0", "snapshots": {pin: {
        "retrieved_at": "2026-09-27T05:22:04Z",
        "upstream_artifact": {"artifact_id": artefacto_id, "created_at": "2026-09-27T05:22:04Z", "extracted_sqlite_sha256": "0" * 64}}}}))
    return ruta


class Productor(unittest.TestCase):
    """Rebanadas del productor: elegir el export, comparar con el pin, no dejar nada subible si el sha256 es otro."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.up = _upstream_sqlite(self.tmp / "eleccionesdb.sqlite")

    def _tool(self, *a, **env):
        e = {**os.environ, "GITHUB_OUTPUT": str(self.tmp / "out"), "GITHUB_STEP_SUMMARY": str(self.tmp / "resumen"), **env}
        return subprocess.run([sys.executable, str(HERR), *a], capture_output=True, text=True, env=e)

    def _pin_de_este_export(self) -> str:
        """sha256 del snapshot que sale de `self.up` (con un pin imposible, el .sqlite queda en trabajo/ y se mide con hashlib)."""
        r = self._tool("construir", "--source", str(self.up), "--created-at", "2026-12-05T00:00:00Z", "--artefacto-id", "1",
                       "--salida", str(self.tmp / "medir"), "--registro", str(_registro(self.tmp, "f" * 64)), "--pin", "f" * 64)
        self.assertEqual(r.returncode, 60, r.stderr)
        return hashlib.sha256((self.tmp / "medir" / "trabajo" / "ddd-eleccionesdb-snapshot.sqlite").read_bytes()).hexdigest()

    def test_1_elegir_prefiere_el_registrado_vivo(self):
        lista = {"artifacts": [
            {"id": 900, "name": "eleccionesdb-descargas", "expired": False, "created_at": "2026-12-01T00:00:00Z", "size_in_bytes": 5},
            {"id": 777, "name": "eleccionesdb-descargas", "expired": False, "created_at": "2026-09-27T05:22:04Z", "size_in_bytes": 5},
            {"id": 950, "name": "eleccionesdb-descargas", "expired": True, "created_at": "2026-12-04T00:00:00Z", "size_in_bytes": 5}]}
        (self.tmp / "a.json").write_text(json.dumps(lista))
        r = self._tool("elegir", "--artefactos", str(self.tmp / "a.json"), "--registro", str(_registro(self.tmp, "a" * 64)), "--pin", "a" * 64)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["id"], 777)
        self.assertIn("id=777", (self.tmp / "out").read_text())
        # sin el registrado vivo, el más reciente no caducado
        lista["artifacts"].pop(1)
        (self.tmp / "a.json").write_text(json.dumps(lista))
        r = self._tool("elegir", "--artefactos", str(self.tmp / "a.json"), "--registro", str(_registro(self.tmp, "a" * 64)), "--pin", "a" * 64)
        self.assertEqual(json.loads(r.stdout)["id"], 900)

    def test_2_sin_artefacto_vigente_sale_con_61(self):
        (self.tmp / "a.json").write_text(json.dumps({"artifacts": [{"id": 1, "name": "eleccionesdb-descargas", "expired": True, "created_at": "x"}]}))
        r = self._tool("elegir", "--artefactos", str(self.tmp / "a.json"), "--registro", str(_registro(self.tmp, "a" * 64)), "--pin", "a" * 64)
        self.assertEqual(r.returncode, 61)
        self.assertIn("SNAPSHOT_SIN_ARTEFACTO_UPSTREAM", r.stderr)

    def test_3_otro_sha256_no_deja_producto_y_resume_diferencias(self):
        pin = "b" * 64
        r = self._tool("construir", "--source", str(self.up), "--created-at", "2026-12-05T00:00:00Z", "--artefacto-id", "42",
                       "--salida", str(self.tmp / "s"), "--registro", str(_registro(self.tmp, pin)), "--pin", pin)
        self.assertEqual(r.returncode, 60, r.stdout + r.stderr)
        self.assertFalse((self.tmp / "s" / "producto").exists(), "con otro sha256 no debe quedar nada que subir")
        comp = json.loads((self.tmp / "s" / "comprobacion.json").read_text())
        self.assertFalse(comp["coincide"])
        self.assertIn(247, comp["elecciones"])
        self.assertEqual(comp["filas_por_eleccion"]["247"], {"resumen_territorial": 2, "votos_territoriales": 2})
        self.assertIn("NO COINCIDE", r.stdout)
        self.assertIn("SNAPSHOT_PIN_DISTINTO", (self.tmp / "resumen").read_text())

    def test_4_con_el_pin_deja_el_producto_con_el_retrieved_at_del_registro(self):
        pin = self._pin_de_este_export()
        r = self._tool("construir", "--source", str(self.up), "--created-at", "2026-12-05T00:00:00Z", "--artefacto-id", "42",
                       "--salida", str(self.tmp / "s"), "--registro", str(_registro(self.tmp, pin)), "--pin", pin)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        prod = self.tmp / "s" / "producto"
        self.assertEqual(sorted(p.name for p in prod.iterdir()), ["ddd-eleccionesdb-snapshot.json", "ddd-eleccionesdb-snapshot.sqlite"])
        meta = json.loads((prod / "ddd-eleccionesdb-snapshot.json").read_text())
        self.assertEqual(meta["snapshot_sha256"], pin)
        self.assertEqual(hashlib.sha256((prod / "ddd-eleccionesdb-snapshot.sqlite").read_bytes()).hexdigest(), pin)
        self.assertEqual(meta["retrieved_at"], "2026-09-27T05:22:04Z", "el que acredita el registro de procedencia, no el del nuevo artefacto")
        self.assertEqual(self._tool("verificar", "--dir", str(prod), "--pin", pin).returncode, 0)

    def test_4b_pin_sin_retrieved_at_en_el_registro_no_deja_producto(self):
        pin = self._pin_de_este_export()
        sin = self.tmp / "sin.json"
        sin.write_text(json.dumps({"snapshots": {}}))
        r = self._tool("construir", "--source", str(self.up), "--created-at", "2026-12-05T00:00:00Z", "--artefacto-id", "42",
                       "--salida", str(self.tmp / "s"), "--registro", str(sin), "--pin", pin)
        self.assertEqual(r.returncode, 63, r.stdout + r.stderr)
        self.assertFalse((self.tmp / "s" / "producto").exists())

    def test_5_verificar_rechaza_huella_y_fecha_invalidas(self):
        pin = self._pin_de_este_export()
        self._tool("construir", "--source", str(self.up), "--created-at", "2026-12-05T00:00:00Z", "--artefacto-id", "42",
                   "--salida", str(self.tmp / "s"), "--registro", str(_registro(self.tmp, pin)), "--pin", pin)
        prod = self.tmp / "s" / "producto"
        self.assertEqual(self._tool("verificar", "--dir", str(prod), "--pin", "0" * 64).returncode, 52)
        meta = json.loads((prod / "ddd-eleccionesdb-snapshot.json").read_text())
        meta["retrieved_at"] = "ayer"
        (prod / "ddd-eleccionesdb-snapshot.json").write_text(json.dumps(meta))
        self.assertEqual(self._tool("verificar", "--dir", str(prod), "--pin", pin).returncode, 54)
        self.assertEqual(self._tool("verificar", "--dir", str(self.tmp / "vacio"), "--pin", pin).returncode, 52)

    def test_6_upstream_distinto_cambia_el_sha256(self):
        """Control: otro export (otros votos) NO produce el pin del export anterior."""
        pin = self._pin_de_este_export()
        otro = _upstream_sqlite(self.tmp / "otro.sqlite", extra_votos=5)
        r = self._tool("construir", "--source", str(otro), "--created-at", "2026-12-05T00:00:00Z", "--artefacto-id", "43",
                       "--salida", str(self.tmp / "s2"), "--registro", str(_registro(self.tmp, pin)), "--pin", pin)
        self.assertEqual(r.returncode, 60)


class EnsayoP12Aut18(unittest.TestCase):
    """(a) El P12 de aut18 con R2 simulado: sin productor, 51 (la regresión); con el productor real de P10, lo encuentra en R2."""

    def setUp(self):
        from tests import _t598b
        self._t = _t598b
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.r2 = _t598b.r2_simulado(self.tmp)
        self.up = _upstream_sqlite(self.tmp / "eleccionesdb.sqlite")
        self.log = self.tmp / "gh.log"
        b = self.tmp / "bin-gh"
        b.mkdir()
        # `gh` falso: Actions sin ningún artefacto `ddd-eleccionesdb-snapshot` (caducado, como el 05-12) y cada llamada anotada.
        (b / "gh").write_text(f"#!/bin/bash\necho \"$*\" >> {self.log}\necho '{{\"artifacts\":[]}}'\n")
        (b / "gh").chmod(0o755)
        self.path = f"{b}:{self.r2['PATH_R2']}:{os.environ['PATH']}"
        self.pin = self._pin()
        self.doc = _doc("p10-fuentes")

    def _pin(self) -> str:
        t = self.tmp / "medir"
        subprocess.run([sys.executable, str(HERR), "construir", "--source", str(self.up), "--created-at", "2026-12-05T00:00:00Z", "--artefacto-id", "1",
                        "--salida", str(t), "--registro", str(_registro(self.tmp, "f" * 64)), "--pin", "f" * 64], capture_output=True)
        return hashlib.sha256((t / "trabajo" / "ddd-eleccionesdb-snapshot.sqlite").read_bytes()).hexdigest()

    def _run_paso(self, job: str, nombre: str, **extra):
        run = next(p["run"] for p in self.doc["jobs"][job]["steps"] if p.get("name") == nombre)
        if "motor/configuracion/procedencia_eleccionesdb_legacy.json" in run:  # el pin del ensayo no es el real: su propio registro de procedencia
            run = run.replace("motor/configuracion/procedencia_eleccionesdb_legacy.json", str(_registro(self.tmp, self.pin)))
        env = {**os.environ, **{k: v for k, v in self.r2.items() if k != "PATH_R2"}, "PATH": self.path, "PYTHONPATH": str(ROOT / "motor"),
               "ELECCIONESDB_SNAPSHOT_SHA256": self.pin, "GITHUB_REPOSITORY": "o/r", "GITHUB_OUTPUT": os.devnull,
               "GITHUB_STEP_SUMMARY": str(self.tmp / "resumen"), "RUNNER_TEMP": str(self.tmp / "rt")}
        env.update(extra)
        cwd = self.tmp / "w" if job == "p12_electorales" else ROOT
        cwd.mkdir(exist_ok=True)
        return subprocess.run(["bash", "-eo", "pipefail", "-c", run], cwd=cwd, env=env, capture_output=True, text=True)

    def _run_p12(self):
        run = next(p["run"] for p in self.doc["jobs"]["p12_electorales"]["steps"]
                   if p.get("name") == "Recuperar snapshot EleccionesDB durable y verificar huella")
        run = self._t.con_ruta_absoluta(run)
        env = {**os.environ, **{k: v for k, v in self.r2.items() if k != "PATH_R2"}, "PATH": self.path, "PYTHONPATH": str(ROOT / "motor"),
               "ELECCIONESDB_SNAPSHOT_SHA256": self.pin, "GITHUB_REPOSITORY": "o/r", "GITHUB_OUTPUT": os.devnull}
        w = self.tmp / "w"
        if w.exists():
            shutil.rmtree(w)
        w.mkdir()
        return subprocess.run(["bash", "-eo", "pipefail", "-c", run], cwd=w, env=env, capture_output=True, text=True), w

    def _sembrar(self, **extra):
        """Los pasos reales del productor que no tocan la red de GitHub: reconstruir y subir a R2 (el export ya «bajado»)."""
        rt = self.tmp / "rt" / "snapshot"
        rt.mkdir(parents=True, exist_ok=True)
        shutil.copy(self.up, rt / "eleccionesdb.sqlite")
        e = {"ARTEFACTO_ID": "1", "CREADO": "2026-12-05T00:00:00Z", **extra}
        r1 = self._run_paso("p15_snapshot", "Reconstruir y comparar con el pin (sin secretos de R2)", **e)
        if r1.returncode:
            return r1
        return self._run_paso("p15_snapshot", "Subir a R2 (solo con el sha256 del pin) y comprobar lo sembrado")

    def test_1_sin_productor_el_p12_sale_con_51(self):
        r, _ = self._run_p12()
        self.assertEqual(r.returncode, 51, r.stdout + r.stderr)
        self.assertIn("ni en R2 ni en Actions", r.stdout + r.stderr)

    def test_2_tras_el_productor_el_p12_lo_encuentra_en_r2_sin_mirar_actions(self):
        s = self._sembrar()
        self.assertEqual(s.returncode, 0, s.stdout + s.stderr)
        self.assertIn("SNAPSHOT_VERIFICADO", s.stdout)
        self.assertTrue((Path(self.r2["FAKE_BUCKET"]) / "ci-productos/fijos/ddd-eleccionesdb-snapshot.json").is_file())
        r, w = self._run_p12()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Snapshot EleccionesDB desde R2 (huella verificada)", r.stdout)
        self.assertFalse(self.log.exists(), "el P12 no debe consultar Actions")
        self.assertTrue((w / "snapshot" / "ddd-eleccionesdb-snapshot.sqlite").is_file())
        meta = json.loads((w / "snapshot" / "ddd-eleccionesdb-snapshot.json").read_text())
        self.assertIn(247, meta["election_ids"])  # Ceuta (aut18) y Melilla (aut19): la elección 247
        self.assertEqual(sorted(c["codigo_ccaa"] for c in meta["territory_slices"] if c["eleccionesdb_election_id"] == 247), ["18", "19"])

    def test_3_con_otro_sha256_no_se_siembra_nada(self):
        s = self._sembrar(ELECCIONESDB_SNAPSHOT_SHA256="e" * 64)
        self.assertEqual(s.returncode, 60, s.stdout + s.stderr)
        self.assertFalse((Path(self.r2["FAKE_BUCKET"]) / "ci-productos").exists(), "no debe escribirse nada en R2")

    def _gh_con_export(self, lista: dict | None):
        """`gh` falso del upstream: la lista de artefactos (o error 1 si `lista` es None) y el zip anidado del export."""
        import zipfile
        interno = self.tmp / "eleccionesdb_sqlite.zip"
        with zipfile.ZipFile(interno, "w") as z:
            z.write(self.up, "datos/eleccionesdb.sqlite")
        externo = self.tmp / "descargas.zip"
        with zipfile.ZipFile(externo, "w") as z:
            z.write(interno, "x/eleccionesdb_sqlite.zip")
        (self.tmp / "lista.json").write_text(json.dumps(lista or {}))
        (self.tmp / "bin-gh" / "gh").write_text(f"""#!/bin/bash
echo "$*" >> {self.log}
case "$*" in
  *"artifacts?name=eleccionesdb-descargas"*) {'exit 1' if lista is None else f"cat {self.tmp / 'lista.json'}"} ;;
  *"/zip"*) cat {externo} ;;
  *) exit 1 ;;
esac
""")

    def test_6_pasos_de_bajada_del_export_bajo_pipefail(self):
        """Los pasos «Elegir» y «Bajar» reales (con `gh` falso): el id y la fecha elegidos llegan al paso siguiente y el sqlite queda en su sitio."""
        self._gh_con_export({"artifacts": [{"id": 31, "name": "eleccionesdb-descargas", "expired": False,
                                            "created_at": "2026-12-03T00:00:00Z", "size_in_bytes": 9}]})
        salida = self.tmp / "gh_output"
        r = self._run_paso("p15_snapshot", "Elegir el export upstream vigente (sin secretos de R2)", GITHUB_OUTPUT=str(salida))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(dict(l.split("=", 1) for l in salida.read_text().split()), {"id": "31", "created_at": "2026-12-03T00:00:00Z"})
        r = self._run_paso("p15_snapshot", "Bajar el export upstream (sin secretos de R2)", ARTEFACTO_ID="31")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.tmp / "rt" / "snapshot" / "eleccionesdb.sqlite").is_file())
        self.assertIn("repos/hmeleiro/eleccionesdb-etl/actions/artifacts/31/zip", self.log.read_text())

    def test_7_upstream_sin_respuesta_sale_con_62_y_sin_artefacto_con_61(self):
        self._gh_con_export(None)
        r = self._run_paso("p15_snapshot", "Elegir el export upstream vigente (sin secretos de R2)", GITHUB_OUTPUT=str(self.tmp / "o"))
        self.assertEqual(r.returncode, 62, r.stdout + r.stderr)
        self._gh_con_export({"artifacts": []})
        r = self._run_paso("p15_snapshot", "Elegir el export upstream vigente (sin secretos de R2)", GITHUB_OUTPUT=str(self.tmp / "o"))
        self.assertEqual(r.returncode, 61, r.stdout + r.stderr)

    def test_4_el_paso_de_subida_solo_corre_con_el_pin_y_lleva_las_claves_de_r2(self):
        pasos = self.doc["jobs"]["p15_snapshot"]["steps"]
        nombres = [p.get("name") for p in pasos]
        self.assertLess(nombres.index("Reconstruir y comparar con el pin (sin secretos de R2)"),
                        nombres.index("Subir a R2 (solo con el sha256 del pin) y comprobar lo sembrado"))
        subida = next(p for p in pasos if str(p.get("name", "")).startswith("Subir a R2"))
        for k in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_ACCOUNT_ID", "R2_BUCKET"):
            self.assertIn(k, subida["env"])
        for p in pasos:  # secretos de R2 solo en el paso de subida
            if p is not subida:
                self.assertNotIn("secrets.R2", json.dumps(p.get("env") or {}))
        job = self.doc["jobs"]["p15_snapshot"]
        self.assertIn("github.ref == 'refs/heads/main'", job["if"])
        self.assertIn("!inputs.campana", job["if"])
        self.assertEqual(self.doc["env"]["ELECCIONESDB_SNAPSHOT_SHA256"], PIN_REAL)  # el pin no cambia

    def test_5_el_registro_de_procedencia_acredita_el_pin(self):
        reg = json.loads(REGISTRO.read_text(encoding="utf-8"))
        self.assertIn(PIN_REAL, reg["snapshots"])  # el retrieved_at del producto sale de aquí


class ProductosFijos(unittest.TestCase):
    """(b) Todo producto fijo leído de R2 tiene productor: tabla literal contra lo que dicen los workflows."""

    @staticmethod
    def _usos(orden: str) -> dict[str, set[tuple[str, str]]]:
        salida: dict[str, set[tuple[str, str]]] = {}
        for f in sorted(WF.glob("*.yml")):
            doc = yaml.safe_load(f.read_text(encoding="utf-8"))
            for jn, job in (doc.get("jobs") or {}).items():
                for p in job.get("steps") or []:
                    for m in re.finditer(rf"producto_r2\.py {orden} --fijo (\S+)", str(p.get("run", ""))):
                        salida.setdefault(m.group(1), set()).add((f.stem, jn))
        return salida

    def test_cada_fijo_leido_tiene_productor_y_la_tabla_es_exacta(self):
        lectores, productores = self._usos("bajar"), self._usos("subir")
        self.assertEqual(set(lectores) | set(productores), set(FIJOS), "producto fijo nuevo: añádelo a la tabla con su productor")
        for fijo, ficha in FIJOS.items():
            with self.subTest(fijo=fijo):
                self.assertEqual(productores.get(fijo), ficha["productores"])
                self.assertEqual(lectores.get(fijo), ficha["lectores"])
                self.assertTrue(productores.get(fijo), f"{fijo}: sin productor")

    def test_nadie_mas_lee_ci_productos_fijos(self):
        permitidos = {"motor/herramientas/producto_r2.py", "motor/herramientas/regenerar_snapshot_eleccionesdb.py"}
        for base in ("herramientas", ".github/workflows"):
            for f in sorted((ROOT / base).rglob("*")):
                if not f.is_file() or f.suffix not in {".py", ".yml", ".sh"} or f.relative_to(ROOT).as_posix() in permitidos:
                    continue
                for n, linea in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    if "ci-productos/fijos" in linea and not linea.lstrip().startswith("#") and "# T-598b" not in linea:
                        self.fail(f"{f.relative_to(ROOT)}:{n} usa ci-productos/fijos fuera de producto_r2.py")

    def test_control_negativo_un_lector_sin_productor_se_detecta(self):
        lectores, productores = self._usos("bajar"), self._usos("subir")
        lectores["fijo-fantasma"] = {("p10-fuentes", "p12_electorales")}
        self.assertNotEqual(set(lectores) | set(productores), set(FIJOS))


if __name__ == "__main__":
    unittest.main()
