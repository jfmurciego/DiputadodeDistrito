#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-733: la P40 de una campaña restaura de R2 el mínimo M06 (`ddd-minimo-<run>-M06-<espacio>`) cuando el artefacto caducó en Actions.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.3
CAMBIOS: 1.0.3 (M-A7-04 y M-A6-04, auditoría 18-12): el control «antes» deshace primero (`tests._a704`) los `timeout-minutes` y las dos líneas de la puerta geométrica (`pip install shapely==2.1.1` y `export DDD_EXIGIR_GEOMETRIA=1`) que la P40 1.15.3 añade; sin ello la comparación con la copia 1.12.1 fallaba por esas claves y no por T-733. El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t733_p40_minimo_m06_r2_v1.0.2_20261218.py
NOMBRE DE VERSIÓN: Mínimo M06 de R2 en la P40 de campaña
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS 1.0.2 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR (1.0.2): archivo/legacy/tests/test_t733_p40_minimo_m06_r2_v1.0.1_20261207.py
ANTERIOR (1.0.1): archivo/legacy/tests/test_t733_p40_minimo_m06_r2_v1.0.0_20261204.py
CAMBIOS 1.0.1: T-598b (P40 1.14.0): la descarga de campaña mira antes los productos de R2 (`producto_r2.py`, ruta absoluta en el
  ensayo); la `aws` de prueba contesta «no existe» a sus consultas (una campaña anterior a T-598b no tiene nada en
  `ci-productos/`), y el control «antes» deshace primero T-598b. El resto del ensayo, igual.
CAMBIOS 1.0.0: fichero nuevo (T-733).
MOTIVO: las 52 provincias nacionales de 2026 tienen su M06 solo en Actions (el primero caduca el 16-12, run 46941228328 de nac08) y su
  mínimo en R2. Ensayo con el paso REAL del workflow (`bash -eo pipefail`, `gh` y `aws` de prueba): el mismo territorio con su artefacto
  de Actions y con él caducado da el mismo GeoJSON byte a byte en `describe-production` (el lector real del producto), y el mínimo lo
  construye el empaquetador real (`archivar_artefactos_r2.empaquetar_minimo`, con la auditoría como `--extra`, igual que P20). El estado
  es sintético (la nube no baja R2); el run y el espacio son literales del run 46941228328. Controles negativos: sha256 alterado en el
  índice, MANIFEST_MINIMO que no cuadra, digest de git distinto, sin mínimo, y artefacto no caducado: todos fallan cerrado.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import stat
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
from tests import _t733  # noqa: E402
from tests import _t598b  # noqa: E402  T-598b
import archivar_artefactos_r2 as arc  # noqa: E402

WF = ROOT / ".github" / "workflows" / "p40-publicacion.yml"
RUN = "46941228328"
NS = f"campaign-{RUN}-1--01--nac08"  # elemento del lote `<run>:<espacio>` (generaciones_m06/46941228328.json)
T = "nac08"
ORIGEN = f"ddd-state-{RUN}-M06-{NS}"
AUDIT = f"ddd-audit-{RUN}-{NS}"
ENV_R2 = {"R2_BUCKET": "cubo", "R2_ACCOUNT_ID": "cta", "AWS_ACCESS_KEY_ID": "x", "AWS_SECRET_ACCESS_KEY": "y"}


def _geojson_zip() -> bytes:
    fc = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"district_id": f"D{i}"},
         "geometry": {"type": "Polygon", "coordinates": [[[i, 0], [i + 1, 0], [i + 1, 1], [i, 0]]]}} for i in range(2)]}
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(zipfile.ZipInfo("nac08_2025_m06_distritos.geojson", (2026, 1, 1, 0, 0, 0)), json.dumps(fc))  # fecha fija: bytes deterministas
    return b.getvalue()


def _arbol(base: Path) -> None:
    """Estado M06 y auditoría de un territorio de campaña (lo que bajaría `gh run download`)."""
    st, au = base / "estado", base / ".ddd-m06-audit"
    st.mkdir(parents=True)
    au.mkdir(parents=True)
    (st / "nac08_2025_m06_distritos.geojson.zip").write_bytes(_geojson_zip())
    (st / "nac08_2025_m06_composicion_distritos.csv").write_text("CUSEC_KEY,district_id,section_pop\n0801901001,D0,10\n", encoding="utf-8")
    (st / "manifest.json").write_text("{}", encoding="utf-8")
    status = {"territory_id": T, "run_id": RUN, "params": "cfg/nac08.yaml", "territorial_certification_status": "PASS"}
    (au / "production_status.json").write_text(json.dumps(status), encoding="utf-8")
    (au / "nac08_2025_m06_contiguedad_geometrica.json").write_text(json.dumps({"decision": "PASS"}), encoding="utf-8")


def _zip_dir(d: Path, destino: Path) -> Path:
    with zipfile.ZipFile(destino, "w") as z:
        for f in sorted(d.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(d).as_posix())
    return destino


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class _Entorno:
    """Raíz de trabajo: helper real, `gh` y `aws` falsos, índice de R2, manifiesto de la campaña en git y el lote."""

    def __init__(self, test: unittest.TestCase, caducado: bool = True, en_indice: bool = True, sha_indice: str | None = None,
                 digest_git: str | None = None, alterar_minimo: bool = False):
        self.tmp = t = Path(tempfile.mkdtemp())
        test.addCleanup(shutil.rmtree, t, True)
        for sub in ("motor/herramientas", "motor/orchestracion", ".ddd-publication", "bin", "cfg", "fuente"):
            (t / sub).mkdir(parents=True, exist_ok=True)
        for f in ("p40_respaldo_r2.py", "restaurar_estado_r2.py", "fuente_r2.py", "aws_r2.py"):
            shutil.copy(ROOT / "motor/herramientas" / f, t / "motor/herramientas" / f)
        (t / "cfg" / "nac08.yaml").write_text("meta: {territory_id: nac08, territory: Barcelona}\nvalidation: {expected_districts: 2}\n", encoding="utf-8")
        _arbol(t / "fuente")
        estado_zip = _zip_dir(t / "fuente" / "estado", t / "estado.zip")
        sha_estado = _sha(estado_zip.read_bytes())
        gen = t / "fuente" / f"{RUN}.json"
        gen.write_text("{}", encoding="utf-8")
        td = t / "empaquetar"
        td.mkdir()
        minimo = arc.empaquetar_minimo((t / "fuente" / ".ddd-m06-audit", gen))({"name": ORIGEN, "run": RUN}, estado_zip, td)
        datos = minimo.read_bytes()
        if alterar_minimo:  # un fichero cambiado y el sha256 del índice recalculado: solo MANIFEST_MINIMO lo delata
            b = io.BytesIO()
            with zipfile.ZipFile(io.BytesIO(datos)) as zi, zipfile.ZipFile(b, "w") as zo:
                for n in zi.namelist():
                    zo.writestr(n, b"otro" if n.endswith("_m06_distritos.geojson.zip") else zi.read(n))
            datos = b.getvalue()
        (t / "minimo.zip").write_bytes(datos)
        arts = {}
        if en_indice:
            arts["interno/estados/nacionales/barcelona/ultimo/minimo-m06.zip"] = {
                "artefacto": f"ddd-minimo-{RUN}-M06-{NS}", "artefacto_origen": ORIGEN, "run_id": RUN, "territorio": T,
                "sha256": sha_indice or _sha(datos), "sha256_estado_original": sha_estado,
                "url": "r2://cubo/interno/estados/nacionales/barcelona/ultimo/minimo-m06.zip"}
        (t / "motor/orchestracion" / "archivo_r2.json").write_text(json.dumps({"artefactos": arts}), encoding="utf-8")
        d = t / "motor/territorios" / T / "evidencia" / "ejecuciones_completas"
        d.mkdir(parents=True)
        (d / f"{RUN}.json").write_text(json.dumps({"territory_id": T, "phases": [
            {"artifact": ORIGEN, "artifact_digest": f"sha256:{digest_git or sha_estado}"}]}), encoding="utf-8")
        self.log = t / "llamadas.log"
        self.log.write_text("", encoding="utf-8")
        fuente = t / "fuente"
        vivo = json.dumps({"total_count": 1, "artifacts": [{"name": ORIGEN, "expired": False}]})
        api = "echo 'gh: Not Found (HTTP 404)' >&2; exit 1" if caducado else f"echo '{vivo}'; exit 0"
        gh = f'''#!/usr/bin/env bash
cd "{t}"
if [[ "$1" == api ]]; then
  echo "gh api $2" >> llamadas.log
  {api}
fi
if [[ "$1" == run && "$2" == download ]]; then
  dir=""; while [[ $# -gt 0 ]]; do [[ "$1" == --dir ]] && dir="$2"; shift; done
  echo "gh run download" >> llamadas.log
  if [[ -f falla_descarga ]]; then echo "error fetching artifacts: HTTP 404: Not Found" >&2; exit 1; fi
  mkdir -p "$dir/{ORIGEN}" "$dir/{AUDIT}"
  cp -r "{fuente}/estado/." "$dir/{ORIGEN}/"; cp -r "{fuente}/.ddd-m06-audit/." "$dir/{AUDIT}/"; exit 0
fi
exit 2
'''
        aws = f'''#!/usr/bin/env bash
echo "aws $*" >> "{t}/llamadas.log"
# T-598b: los productos de la campaña no están en ci-productos/ (campaña anterior a T-598b).
if [[ "$1 $2" == "s3api head-object" ]]; then echo "An error occurred (404) when calling the HeadObject operation: Not Found" >&2; exit 254; fi
if [[ "$1 $2" == "s3api list-objects-v2" ]]; then echo null; exit 0; fi
cp "{t}/minimo.zip" "$4"
'''
        for nombre, texto in (("gh", gh), ("aws", aws)):
            p = t / "bin" / nombre
            p.write_text(texto, encoding="utf-8")
            p.chmod(p.stat().st_mode | stat.S_IEXEC)
        if caducado:
            (t / "falla_descarga").write_text("", encoding="utf-8")

    def con_actions(self):
        (self.tmp / "falla_descarga").unlink(missing_ok=True)

    def ejecutar(self, antes: bool = False) -> subprocess.CompletedProcess:
        wf = yaml.safe_load(WF.read_text(encoding="utf-8"))
        pasos = {s.get("name"): s for j in wf["jobs"].values() for s in j.get("steps", [])}
        run = pasos["Recuperar ejecución solicitada como fuente transitoria"]["run"]
        norm = pasos["Normalizar lote de ejecuciones solicitadas"]["run"]
        if antes:
            run = _t733.texto(_t598b.texto_p40(run))
        run = _t598b.con_ruta_absoluta(run)  # T-598b: la herramienta de R2 por ruta absoluta (el paso corre en un directorio temporal)
        prod = str(self.tmp / "production")
        marca = "cat > .ddd-publication/lote.sh <<'SH'\n"
        ini = norm.index(marca) + len(marca)
        lote = norm[ini:norm.index("\nSH\n", ini) + 1]
        (self.tmp / ".ddd-publication" / "run-ids.txt").write_text(f"{RUN}:{NS}\n", encoding="utf-8")
        (self.tmp / ".ddd-publication" / "lote.sh").write_text(lote.replace("/tmp/production", prod), encoding="utf-8")
        script = self.tmp / "paso.sh"
        script.write_text(run.replace("/tmp/production", prod), encoding="utf-8")
        env = {**os.environ, **ENV_R2, "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}", "GITHUB_REPOSITORY": "o/r"}
        return subprocess.run(["bash", "-eo", "pipefail", str(script)], cwd=self.tmp, env=env, capture_output=True, text=True)

    def describir(self) -> list[dict]:
        out = self.tmp / "desc.json"
        p = subprocess.run([sys.executable, str(ROOT / "motor/herramientas" / "registro_publicaciones_visor.py"), "describe-production",
                            "--production-root", str(self.tmp / "production"), "--run-id", RUN, "--output", str(out)],
                           cwd=self.tmp, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": os.pathsep.join((str(ROOT / "motor"), str(ROOT)))})
        if p.returncode != 0:
            raise AssertionError(p.stdout + p.stderr)
        d = json.loads(out.read_text(encoding="utf-8"))
        return d if isinstance(d, list) else d.get("descriptors", d.get("products", []))

    def llamadas(self) -> str:
        return self.log.read_text(encoding="utf-8")


def _sin_ruta(ds: list[dict]) -> list[dict]:
    return [{k: v for k, v in x.items() if k != "local_source"} for x in ds]


class Aceptacion(unittest.TestCase):
    def test_caducado_en_actions_publica_el_mismo_geojson_byte_a_byte_que_con_el_artefacto(self):
        e = _Entorno(self)
        e.con_actions()
        p = e.ejecutar()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("modo=campana segundos", p.stdout)
        con_actions = e.describir()
        geo_actions = Path(con_actions[0]["local_source"]).read_bytes()

        e2 = _Entorno(self)  # mismo estado, artefacto caducado
        p2 = e2.ejecutar()
        self.assertEqual(p2.returncode, 0, p2.stdout + p2.stderr)
        self.assertIn("modo=campana+r2", p2.stdout)
        self.assertEqual(e2.llamadas().count("aws s3 cp"), 1)
        con_r2 = e2.describir()
        self.assertEqual([x["kind"] for x in con_r2], ["canonical_m06"])  # solo el mapa
        self.assertEqual(_sin_ruta(con_r2), _sin_ruta(con_actions))
        geo_r2 = Path(con_r2[0]["local_source"]).read_bytes()
        self.assertEqual(geo_r2, geo_actions)
        self.assertEqual(geo_r2, _geojson_zip())  # el valor esperado, del estado de partida
        self.assertEqual(Path(con_r2[0]["local_source"]).relative_to(e2.tmp / "production").as_posix(),
                         Path(con_actions[0]["local_source"]).relative_to(e.tmp / "production").as_posix())
        # el manifiesto viene de git, como con Actions
        man = e2.tmp / "production" / f"ddd-full-run-manifest-{RUN}-{NS}" / "manifest.json"
        self.assertEqual(man.read_bytes(), (e2.tmp / "motor/territorios" / T / "evidencia" / "ejecuciones_completas" / f"{RUN}.json").read_bytes())

    def test_con_el_texto_anterior_el_caducado_se_rechaza_sin_mirar_r2(self):
        e = _Entorno(self)
        p = e.ejecutar(antes=True)
        self.assertEqual(p.returncode, 43, p.stdout + p.stderr)
        self.assertIn(f"LOTE_RECHAZADO: el run {RUN} no se pudo descargar para {NS}", p.stdout + p.stderr)
        self.assertNotIn("aws", e.llamadas())


class FallaCerrada(unittest.TestCase):
    def _rechazo(self, e: _Entorno, motivo: str) -> None:
        p = e.ejecutar()
        salida = p.stdout + p.stderr
        self.assertEqual(p.returncode, 43, salida)
        self.assertIn(f"LOTE_RECHAZADO: P40_PRODUCTO_CADUCADO: {T}: el run {RUN}", salida)
        self.assertIn(motivo, salida)
        self.assertEqual([f for f in (e.tmp / "production").rglob("*") if f.is_file()], [])  # nada a medias

    def test_sha256_alterado_en_el_indice(self):
        self._rechazo(_Entorno(self, sha_indice="0" * 64), "no es el del índice")

    def test_minimo_alterado_con_sha_del_indice_recalculado_lo_delata_manifest_minimo(self):
        self._rechazo(_Entorno(self, alterar_minimo=True), "distinto del de MANIFEST_MINIMO")

    def test_digest_del_manifiesto_de_git_distinto(self):
        self._rechazo(_Entorno(self, digest_git="1" * 64), "manifiesto de la campaña en git")

    def test_sin_minimo_en_el_indice(self):
        self._rechazo(_Entorno(self, en_indice=False), f"no hay ddd-minimo-{RUN}-M06-{NS} en R2")

    def test_artefacto_no_caducado_conserva_el_error_de_siempre_y_no_toca_r2(self):
        e = _Entorno(self, caducado=False)
        (e.tmp / "falla_descarga").write_text("", encoding="utf-8")  # 5xx o red: la API lo da vivo
        p = e.ejecutar()
        self.assertEqual(p.returncode, 43, p.stdout + p.stderr)
        self.assertIn(f"LOTE_RECHAZADO: el run {RUN} no se pudo descargar para {NS}", p.stdout + p.stderr)
        # T-598b: R2 se consulta antes (head-object de los productos, que no están), pero el mínimo no se baja.
        self.assertNotIn("aws s3 cp", e.llamadas())
        self.assertIn(f"name={ORIGEN}", e.llamadas())  # se pregunta por ESE artefacto, no por el run compartido


def _deshacer_pythonpath_t754(o):
    """T-754 (paso 2): el PYTHONPATH del workflow pasó de la raíz a `motor:raíz`; se deshace solo ese valor exacto."""
    if isinstance(o, dict):
        return {k: _deshacer_pythonpath_t754(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_deshacer_pythonpath_t754(v) for v in o]
    return "${{ github.workspace }}" if o == "${{ github.workspace }}/motor:${{ github.workspace }}" else o


class Cabeceras(unittest.TestCase):
    def test_deshacer_devuelve_la_1_12_1(self):
        cur = yaml.safe_load(WF.read_text(encoding="utf-8"))
        old = yaml.safe_load((ROOT / "archivo/legacy" / "workflows" / "p40-publicacion_v1.12.1_20261204.yml").read_text(encoding="utf-8"))
        self.assertNotEqual(cur["jobs"], old["jobs"])
        from tests import _t746b  # T-746b (P40 1.15.0): sin el `exit 1` del resumen de la subida a R2
        from tests import _t531
        from tests import _a704  # M-A7-04 y fragmentos (P40 1.15.3): lo más nuevo se deshace primero
        cur = _t531.deshacer_p40(_a704.deshacer_nombre("p40-publicacion", cur))  # T-531 (P40 1.15.2): sin empaquetar ni validar los datos abiertos
        cur = _deshacer_pythonpath_t754(cur)  # T-754: la copia legacy ya lleva las rutas de motor/, no el PYTHONPATH nuevo
        from tests import _t754
        cur = _t754.deshacer(cur)  # T-754: sin las adaptaciones posteriores a la mudanza (motor/datos/composicion)
        self.assertEqual(_t733.deshacer(_t746b.deshacer(_t598b.deshacer("p40-publicacion", cur)["jobs"])), old["jobs"])  # T-598b se deshace antes


if __name__ == "__main__":
    unittest.main()
