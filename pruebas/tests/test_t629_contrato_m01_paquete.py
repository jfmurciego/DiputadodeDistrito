"""PROYECTO: Diputado de Distrito
PRUEBA: T-629, P21 alinea el contrato del runner con el paquete de fuentes antes de M01.
VERSIÓN: 1.0.4
CAMBIOS: 1.0.4 (auditoría M-A1-02): las fuentes instaladas en motor/inputs/ y en .ddd-sources/materialized/ son las del propio paquete (copias de
  evidence/materialized/inputs/), no bytes `b"x"`: la admisión compara ahora el sha256 real del fichero con el declarado y los bytes
  inventados no coinciden con ninguno. Lo que se comprueba no cambia.
CAMBIOS: 1.0.3 M-A8-05 (auditoría 18-12-2026): marca «# foto: 2026-12-18 motivo» en las funciones que el guardián T-728 listaba en foto_vivo_pendientes.json (caducaba el 2027-01-15); sin cambio de lógica de las aserciones.
CAMBIOS: 1.0.2 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t629_contrato_m01_paquete_v1.0.3_20261218.py
ANTERIOR (1.0.3): archivo/legacy/tests/test_t629_contrato_m01_paquete_v1.0.2_20261218.py
ANTERIOR (1.0.2): archivo/legacy/tests/test_t629_contrato_m01_paquete_v1.0.1_20261207.py
FECHA: 2026-12-18
ANTERIOR (1.0.1): archivo/legacy/tests/test_t629_contrato_m01_paquete_v1.0.0_20261202.py
CAMBIOS 1.0.1 (T-637): el contrato de nac43 de partida es el de 2023 congelado antes del cierre de Tarragona
  (pruebas/tests/fixtures/t568_2023_evidencia, 592d78b3^), no el vivo: el cierre de la campaña lo llevó a 2025 y el test dejaba
  de reproducir la incoherencia. Lo que se comprueba no cambia.
MOTIVO: run 46695828840, job 142861387643 (nac43, campaña): «Fuentes aprobadas no llegaron a rutas M01:
  motor/inputs/seccionado_2023.zip». El contrato de `main` sigue en 2023 y el paquete es de 2025.
Todo en directorios temporales; el contrato real de nac43 solo se lee.
"""
from __future__ import annotations

import shutil
import unittest
from pathlib import Path

import yaml

from tests.test_materializacion_contratos_nacionales import population_package, temp_root

ROOT = Path(__file__).resolve().parents[2]
REL = "motor/territorios/nac43/config/nac43_2025.yaml"
CONTRATO_2023 = ROOT / "pruebas/tests/fixtures/t568_2023_evidencia" / REL.removeprefix("motor/")  # fixture plana  # T-637: previo al cierre de nac43


class ContratoM01DesdePaquete(unittest.TestCase):
    def _raiz(self, td: str) -> tuple[Path, Path, Path]:
        root = Path(td)
        params = root / REL
        params.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(CONTRATO_2023, params)
        package = population_package(root, [("4300101001", 830_000)], population_year=2025, section_year=2025)
        # Lo que P21 instala desde ddd-official-inputs con la declaración de 2025: los ficheros del propio paquete (1.0.3).
        (root / "motor/inputs").mkdir(parents=True, exist_ok=True)
        for nombre in ("seccionado_2025.zip", "65034.csv.zip"):
            shutil.copy2(package / "evidence/materialized/inputs" / nombre, root / "motor/inputs" / nombre)
        return root, params, package

    # foto: 2026-12-18 contrato de nac43 previo al cierre (fixture t568_2023_evidencia) copiado a tmp: 2025 es la edición a la que el arreglo lo alinea (D-236), no un cierre
    def test_contrato_actual_reproduce_el_fallo_y_el_arreglo_lo_resuelve(self):
        from herramientas.contrato_m01_desde_paquete import main, rutas_m01_faltantes

        with temp_root("nac43", "Congreso Tarragona", ["43"]) as td:
            root, params, package = self._raiz(td)
            self.assertEqual(rutas_m01_faltantes(root, params), ["inputs/seccionado_2023.zip"])
            self.assertEqual(main(["--root-dir", str(root), "--params", REL, "--package", str(package),
                                   "--comprobar-rutas"]), 0)
            cfg = yaml.safe_load(params.read_text(encoding="utf-8"))
            self.assertEqual(cfg["io"]["input"]["seccionado"]["path"], "inputs/seccionado_2025.zip")
            self.assertEqual(cfg["io"]["input"]["population_cip"]["filters"]["year_value"], 2025)
            self.assertEqual((cfg["meta"]["source_population_year"], cfg["meta"]["source_section_year"]), (2025, 2025))
            self.assertEqual(rutas_m01_faltantes(root, params), [])

    def test_contrato_ya_alineado_no_se_toca(self):
        from herramientas.contrato_m01_desde_paquete import alinear

        with temp_root("nac43", "Congreso Tarragona", ["43"]) as td:
            root, params, package = self._raiz(td)
            self.assertEqual(alinear(root, Path(REL), package)["decision"], "REMATERIALIZADO")
            antes = params.read_bytes()
            self.assertEqual(alinear(root, Path(REL), package)["decision"], "SIN_CAMBIOS")
            self.assertEqual(params.read_bytes(), antes)

    def test_sin_rutas_sigue_fallando_con_el_mensaje_de_siempre(self):
        from herramientas.contrato_m01_desde_paquete import main

        with temp_root("nac43", "Congreso Tarragona", ["43"]) as td:
            root, _params, package = self._raiz(td)
            (root / "motor/inputs/seccionado_2025.zip").unlink()
            with self.assertRaisesRegex(SystemExit, "Fuentes aprobadas no llegaron a rutas M01: inputs/seccionado_2025.zip"):
                main(["--root-dir", str(root), "--params", REL, "--package", str(package), "--comprobar-rutas"])

    def test_paquete_de_otro_territorio_o_edicion_se_para(self):
        import json
        from herramientas.contrato_m01_desde_paquete import alinear

        with temp_root("nac11", "Congreso Cádiz", ["11"]) as otro, temp_root("nac43", "Congreso Tarragona", ["43"]) as td:
            root, params, package = self._raiz(td)
            antes = params.read_bytes()
            ajeno = population_package(Path(otro), [("1100101001", 900_000)], population_year=2025, section_year=2025)
            with self.assertRaisesRegex(SystemExit, "PAQUETE_OTRO_TERRITORIO: el paquete es de nac11 y el contrato de nac43"):
                alinear(root, Path(REL), ajeno)
            manifest = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
            manifest["edition"] = 2026
            (package / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(SystemExit, "PAQUETE_OTRA_EDICION: el paquete es de 2026 y el contrato de 2025"):
                alinear(root, Path(REL), package)
            self.assertEqual(params.read_bytes(), antes)

    def test_manifiesto_sin_claves_o_con_id_legacy_no_para(self):
        import json
        from ddd_core.territorio_ids import id_legacy
        from herramientas.contrato_m01_desde_paquete import alinear

        with temp_root("nac43", "Congreso Tarragona", ["43"]) as td:
            root, params, package = self._raiz(td)
            ruta = package / "manifest.json"
            original = json.loads(ruta.read_text(encoding="utf-8"))
            for nombre, cambio in (
                ("sin territory_id ni edition", lambda m: (m.pop("territory_id", None), m.pop("edition", None))),
                ("id legacy y edición como texto", lambda m: m.update(territory_id=id_legacy("nac43"), edition="2025")),
            ):
                with self.subTest(nombre):
                    m = dict(original)
                    cambio(m)
                    ruta.write_text(json.dumps(m), encoding="utf-8")
                    self.assertIn(alinear(root, Path(REL), package)["decision"], ("REMATERIALIZADO", "SIN_CAMBIOS"))
            cfg = yaml.safe_load(params.read_text(encoding="utf-8"))
            self.assertEqual(cfg["io"]["input"]["seccionado"]["path"], "inputs/seccionado_2025.zip")


DOCKER_FALSO = """#!/usr/bin/env bash
# docker run --rm -v X:/app -w /app --entrypoint python IMAGEN args... → python args (con /app = $PWD)
args=(); salta=1
while [[ $# -gt 0 ]]; do
  if [[ $salta == 1 ]]; then
    case "$1" in --entrypoint) shift 2; salta=2; continue;; *) shift; continue;; esac
  elif [[ $salta == 2 ]]; then shift; salta=0; continue; fi
  args+=("${1//\\/app/$PWD}"); shift
done
exec python "${args[@]}"
"""


class PasoDelWorkflow(unittest.TestCase):
    """El bloque `run` real de «Instalar fuentes en sus rutas contractuales», bajo `bash -eo pipefail`."""

    def _run(self, root: Path, stage: str):
        import os
        import subprocess

        wf = yaml.safe_load((ROOT / ".github/workflows/p20-distritos.yml").read_text(encoding="utf-8"))
        paso = next(s for s in wf["jobs"]["m01"]["steps"] if s.get("name") == "Instalar fuentes en sus rutas contractuales")
        self.assertNotIn("if", paso)  # corre en todas las etapas
        bin_dir = root / "_bin"
        bin_dir.mkdir()
        (bin_dir / "docker").write_text(DOCKER_FALSO, encoding="utf-8")
        (bin_dir / "sudo").write_text('#!/usr/bin/env bash\n"$@"\n', encoding="utf-8")
        for f in bin_dir.iterdir():
            f.chmod(0o755)
        env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}", PARAMS=REL, STAGE=stage, GITHUB_SHA="x",
                   PYTHONPATH=os.pathsep.join((str(ROOT / "motor"), str(ROOT))))
        return subprocess.run(["bash", "-eo", "pipefail", "-c", paso["run"]], cwd=root, env=env,
                              capture_output=True, text=True)

    def _raiz(self, td: str) -> Path:
        root = Path(td)
        (root / REL).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(CONTRATO_2023, root / REL)
        mat = root / ".ddd-sources/materialized/inputs"
        mat.mkdir(parents=True)
        package = population_package(root, [("4300101001", 830_000)], population_year=2025, section_year=2025)
        for nombre in ("seccionado_2025.zip", "65034.csv.zip"):  # 1.0.3: las del paquete, no bytes inventados
            shutil.copy2(package / "evidence/materialized/inputs" / nombre, mat / nombre)
        package.rename(root / ".ddd-source-package")
        return root

    def test_m01_instala_alinea_y_pasa(self):
        with temp_root("nac43", "Congreso Tarragona", ["43"]) as td:
            root = self._raiz(td)
            r = self._run(root, "M01")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("REMATERIALIZADO", r.stdout)
            cfg = yaml.safe_load((root / REL).read_text(encoding="utf-8"))
            self.assertEqual(cfg["io"]["input"]["seccionado"]["path"], "inputs/seccionado_2025.zip")

    def test_m01_sin_fuentes_falla(self):
        with temp_root("nac43", "Congreso Tarragona", ["43"]) as td:
            root = self._raiz(td)
            (root / ".ddd-sources/materialized/inputs/seccionado_2025.zip").unlink()
            r = self._run(root, "M01")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("Fuentes aprobadas no llegaron a rutas M01: inputs/seccionado_2025.zip", r.stderr)

    def test_otra_etapa_alinea_sin_comprobar_rutas(self):
        with temp_root("nac43", "Congreso Tarragona", ["43"]) as td:
            root = self._raiz(td)
            r = self._run(root, "M04")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("REMATERIALIZADO", r.stdout)
            self.assertFalse((root / "motor/inputs/seccionado_2025.zip").exists())


if __name__ == "__main__":
    unittest.main()
