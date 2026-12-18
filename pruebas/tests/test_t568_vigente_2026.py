"""T-568 (D-225 opción A): la vigente del Congreso pasa a 2026-11-29 sin abortar ni dar SOURCE_GAP.

VERSIÓN: 1.2.2 · FECHA: 2026-12-18
CAMBIOS: 1.2.2 M-A8-05 (auditoría 18-12-2026): marca «# foto: 2026-12-18 motivo» en las funciones que el guardián T-728 listaba en foto_vivo_pendientes.json (caducaba el 2027-01-15); sin cambio de lógica de las aserciones.
CAMBIOS: 1.2.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t568_vigente_2026_v1.2.1_20261218.py
ANTERIOR (1.2.1): archivo/legacy/tests/test_t568_vigente_2026_v1.2.0_20261207.py
CAMBIOS 1.2.0 (T-637): `raiz_2023` superpone en `motor/territorios/` las 222 evidencias de catálogo que cita el catálogo de 2023
  congelado y lo que el cierre de una campaña puede reescribir (RUTAS_ROBOT): los 52 `nacNN_2025.yaml` y sus
  `fuentes_oficiales.yaml` (pruebas/tests/fixtures/t568_2023_evidencia, copias de main antes del cierre de nac43, 592d78b3^). Antes enlazaba la
  evidencia viva: el cierre de cada campaña la reescribe (nac43, P00 46776024414) y el catálogo de 2023 dejaba de validar
  («evaluación pre-generación contradice preparation_evidence…»). `RaizCongelada` lo comprueba.
CAMBIOS 1.1.0 (T-586): la configuración ya está en 2026 (vía b, `--solo-filas`); las pruebas de la transición parten
  del estado de 2023 congelado en pruebas/tests/fixtures/t568_2023 (copias de main antes de T-586).
  T-594: el registro de 2023 congelado incluye el catálogo anterior (con la evidencia electoral de 2023); se restituye
  la aserción `run_generate=False` (reutiliza el M06 vigente) sobre ese catálogo.
ANTERIOR (1.2.0): archivo/legacy/tests/test_t568_vigente_2026_v1.1.0_20261202.py
ANTERIOR (1.1.0): archivo/legacy/tests/test_t568_vigente_2026_v1.0.0_20261130.py
Raíz temporal: enlaces al repositorio salvo `motor/configuracion/` (copias de los ficheros que se reescriben) y `archivo/legacy/`.
Los valores esperados son literales del BOE-A-2026-20742 (`elecciones_generales_2026.yaml`) y del registro 2023.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import vigente_congreso_2026 as v  # noqa: E402

COPIAS = {"registro_electoral.yaml", "preparacion_legislatura_vigente.yaml", "legislatura_vigente.yaml",
          "contratos_infoelectoral.yaml"}


def raiz_temporal(td: Path) -> Path:
    r = td / "r"
    (r / "motor/configuracion").mkdir(parents=True)
    (r / "archivo/legacy").mkdir(parents=True)
    for p in ROOT.iterdir():
        if p.name not in {"motor", "archivo", ".git"}:
            os.symlink(p, r / p.name)
    for p in (ROOT / "archivo").iterdir():  # T-762: archivo/legacy real y vacío; el resto de archivo/, enlazado
        if p.name != "legacy":
            os.symlink(p, r / "archivo" / p.name)
    for p in (ROOT / "motor").iterdir():  # T-754: motor/ es un directorio real; dentro, todo enlazado salvo configuracion/
        if p.name != "configuracion":
            os.symlink(p, r / "motor" / p.name)
    for p in (ROOT / "motor/configuracion").iterdir():
        (shutil.copyfile if p.name in COPIAS else os.symlink)(p, r / "motor/configuracion" / p.name)
    return r


FIX_2023 = ROOT / "pruebas/tests/fixtures/t568_2023"
FIX_2023_EVIDENCIA = ROOT / "pruebas/tests/fixtures/t568_2023_evidencia"


def _superponer(src: Path, dst: Path, fijo: Path) -> None:
    """`dst` enlaza cada entrada de `src`, salvo las que hay en `fijo`, que se copian (y se bajan por directorios)."""
    dst.mkdir(parents=True, exist_ok=True)
    for p in src.iterdir():
        f = fijo / p.name
        if f.is_dir() and p.is_dir():
            _superponer(p, dst / p.name, f)
        elif f.is_file():
            shutil.copyfile(f, dst / p.name)
        else:
            os.symlink(p, dst / p.name)


def raiz_2023(td: Path) -> Path:
    """Raíz temporal con registro, preparación y vigente de 2023 (estado previo a la transición), y la evidencia de
    catálogo que ese registro cita, congelada (el cierre de una campaña reescribe la viva)."""
    r = raiz_temporal(td)
    for p in FIX_2023.iterdir():
        (r / "motor/configuracion" / p.name).unlink()
        shutil.copyfile(p, r / "motor/configuracion" / p.name)
    (r / "motor/territorios").unlink()
    _superponer(ROOT / "motor/territorios", r / "motor/territorios", FIX_2023_EVIDENCIA / "territorios")
    return r


def a_2026(r: Path) -> None:
    """Solo las 104 filas (sin contratos): el estado que el preflight y la 00 ven con la vigente en 2026."""
    f = v.universo(r)
    for rel, fn in ((v.REGISTRO, v.transformar_registro), (v.PREPARACION, v.transformar_preparacion)):
        m = r / "motor"  # T-754: constantes de la herramienta relativas a motor/
        (m / rel).write_text(fn((m / rel).read_text(encoding="utf-8"), f)[0], encoding="utf-8")


def preflight(r: Path, tid: str) -> tuple[int, dict]:
    p = subprocess.run([sys.executable, str(ROOT / "motor/herramientas/preflight_preparacion_fuente.py"), "--root-dir", str(r),
                        "--kind", "electoral", "--territory", tid, "--edition", "2025"],
                       capture_output=True, text=True, cwd=ROOT)
    return p.returncode, json.loads(p.stdout)


def plan(r: Path, tid: str) -> dict:
    p = subprocess.run([sys.executable, "-m", "herramientas.resolver_ejecucion_completa", "--territory", tid,
                        "--edition", "2025", "--execution-mode", "reuse", "--root-dir", str(r),
                        "--catalog", str(r / "motor/configuracion/catalogo_preparacion.yaml")],
                       capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0, p.stderr[-400:]
    return json.loads(p.stdout)


def valores(o, clave: str) -> list:
    if isinstance(o, dict):
        return [x for k, val in o.items() for x in ([val] if k == clave else []) + valores(val, clave)]
    if isinstance(o, list):
        return [x for e in o for x in valores(e, clave)]
    return []


class RaizCongelada(unittest.TestCase):
    """T-637: la raíz de 2023 no depende de lo que el cierre de una campaña escriba en `motor/territorios/`."""

    # foto: 2026-12-18 raíz de 2023 congelada (raiz_2023, fixture FIX_2023_EVIDENCIA, T-637): 222 evidencias citadas por su catálogo congelado; un cierre no la toca
    def test_el_catalogo_de_2023_valida_con_su_evidencia_congelada(self):
        with tempfile.TemporaryDirectory() as td:
            r = raiz_2023(Path(td))
            p = subprocess.run([sys.executable, str(ROOT / "motor/herramientas/catalogo_preparacion.py"), "--root-dir", str(r),
                                "validate"], capture_output=True, text=True, cwd=r)
            self.assertEqual(p.returncode, 0, p.stderr[-800:])
            cat = yaml.safe_load((r / "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))
            citadas = {v for t in cat["territories"] for st in (t.get("editions") or {}).values()
                       for v in ((st or {}).get("evidence") or {}).values() if v and "/evidencia/catalogo/" in v}
            self.assertEqual(len(citadas), 222)
            for rel in citadas:  # ninguna es un enlace a la evidencia viva
                self.assertFalse((r / "motor" / rel).is_symlink(), rel)
                self.assertEqual((r / "motor" / rel).read_bytes(), (FIX_2023_EVIDENCIA / rel).read_bytes(), rel)

    def test_un_cierre_simulado_en_la_evidencia_viva_no_la_cambia(self):
        with tempfile.TemporaryDirectory() as td:
            vivo = Path(td) / "vivo"
            rel = "territorios/nac08/evidencia/catalogo/generation_preflight_2025.json"
            (vivo / Path(rel).parent).mkdir(parents=True)
            (vivo / rel).write_text('{"source": {"artifact_sha256": "cierre"}}', encoding="utf-8")
            dst = Path(td) / "r"
            _superponer(vivo / "territorios", dst / "territorios", FIX_2023_EVIDENCIA / "territorios")
            self.assertEqual((dst / rel).read_bytes(), (FIX_2023_EVIDENCIA / rel).read_bytes())


class Generador(unittest.TestCase):
    def test_104_filas_y_nada_mas(self):
        f = v.universo(ROOT)
        reg_txt = (FIX_2023 / v.REGISTRO.name).read_text(encoding="utf-8")
        reg, n_reg = v.transformar_registro(reg_txt, f)
        prep, n_prep = v.transformar_preparacion((FIX_2023 / v.PREPARACION.name).read_text(encoding="utf-8"), f)
        self.assertEqual((n_reg, n_prep), (52, 52))
        antes = yaml.safe_load(reg_txt)["territories"]
        despues = yaml.safe_load(reg)["territories"]
        self.assertEqual(despues["nac22"]["election_id"], "congreso_huesca_2026-11-29")
        self.assertEqual(despues["nac22"]["election_date"], "2026-11-29")
        self.assertEqual(despues["nac28"]["title"], "Congreso de los Diputados 2026 — Madrid")
        for tid in antes:
            if not tid.startswith("nac"):  # gemelos congreso350 (K 2023) y autonómicas, intactos
                self.assertEqual(antes[tid], despues[tid], tid)
        filas = {t["territory_id"]: t for t in yaml.safe_load(prep)["territories"]}
        self.assertEqual(filas["nac11"]["election_id"], "congreso_cadiz_2026-11-29")
        self.assertIn("29-11-2026", filas["nac11"]["electoral"]["source"])
        self.assertEqual(filas["nac11"]["territorial"]["population_selected_year"], 2023)  # M06 vigente
        self.assertEqual(filas["congreso350_alava"]["election_id"], "congreso350_alava_2023-07-23")

    def test_escribir_exige_contratos_2026_y_regenera_la_vigente(self):
        with tempfile.TemporaryDirectory() as td:
            r = raiz_2023(Path(td))
            ajenos = [r / "motor/orchestracion/publicaciones_visor.json", r / "datos/abiertos/INDEX.json"]
            huellas = [hashlib.sha256(p.read_bytes()).hexdigest() for p in ajenos]
            reg0 = (r / "motor" / v.REGISTRO).read_bytes()
            self.assertEqual(v.main(["--escribir", "--root-dir", str(r)]), 3)  # sin contratos 2026: nada cambia
            self.assertEqual((r / "motor" / v.REGISTRO).read_bytes(), reg0)
            with (r / "motor" / v.CONTRATOS).open("a", encoding="utf-8") as fh:  # T-564 --escribir dejaría estos bloques
                fh.writelines(f"  {x['election_id']}:\n    territory_id: {t}\n" for t, x in v.universo(r).items())
            self.assertEqual(v.main(["--escribir", "--root-dir", str(r)]), 0)
            cfg = yaml.safe_load((r / "motor" / v.VIGENTE).read_text(encoding="utf-8"))
            self.assertEqual(cfg["nacional"]["fechas"], ["2026-11-29"])
            nac22 = next(t for t in cfg["territorios"] if t["territory_id"] == "nac22")
            self.assertEqual((nac22["election_id"], nac22["fecha"]), ("congreso_huesca_2026-11-29", "2026-11-29"))
            cabecera = (r / "motor" / v.PREPARACION).read_text(encoding="utf-8").splitlines()[:25]
            self.assertTrue(cabecera[0].startswith("# VERSIÓN: 1.2.0"))
            anterior = next(x for x in cabecera if x.startswith("# ANTERIOR: ")).removeprefix("# ANTERIOR: ")
            self.assertTrue((r / anterior).is_file())
            self.assertEqual([hashlib.sha256(p.read_bytes()).hexdigest() for p in ajenos], huellas)
            self.assertEqual(v.main(["--escribir", "--root-dir", str(r)]), 0)  # idempotente: 0 filas


class PreflightYPlan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        cls.r = raiz_2023(Path(cls.td.name))
        a_2026(cls.r)

        cls.td0 = tempfile.TemporaryDirectory()
        cls.r0 = raiz_2023(Path(cls.td0.name))

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()
        cls.td0.cleanup()

    def test_preflight_evidencia_2023_con_registro_2026_no_reutilizable(self):
        for tid, prov in (("nac22", "huesca"), ("nac01", "alava")):
            rc, out = preflight(self.r, tid)
            self.assertEqual(rc, 0, out)  # antes: rc=2 «registro electoral obsoleto»
            self.assertFalse(out["registered"])
            self.assertEqual(out["rejected_reason"], "ELECCION_DISTINTA")
            self.assertEqual(out["rejected_election_id"], f"congreso_{prov}_2023-07-23")
            self.assertEqual(out["expected_election_id"], f"congreso_{prov}_2026-11-29")

    def test_preflight_con_registro_2023_sigue_reutilizable(self):
        rc, out = preflight(self.r0, "nac01")
        self.assertEqual(rc, 0)
        self.assertTrue(out["registered"])

    def test_negativo_election_id_vacio_sigue_bloqueando(self):
        """El recibo sin election_id no se descarta como «otra elección»: preflight rc=2 y la 00 sigue en SOURCE_GAP."""
        with tempfile.TemporaryDirectory() as td:
            r = raiz_2023(Path(td))
            a_2026(r)
            cat_rel = "configuracion/catalogo_preparacion.yaml"
            m = r / "motor"  # T-754: las rutas de los datos son relativas a motor/
            (m / cat_rel).unlink()
            cat = yaml.safe_load((FIX_2023 / "catalogo_preparacion.yaml").read_text(encoding="utf-8"))  # T-594: catálogo de 2023
            ed = next(t for t in cat["territories"] if t["territory_id"] == "nac01")["editions"]["2025"]
            recibo = json.loads((ROOT / "motor" / ed["evidence"]["electoral_source"]).read_text(encoding="utf-8"))
            recibo["election_id"] = ""
            (m / "neg").mkdir()
            (m / "neg/receipt.json").write_text(json.dumps(recibo), encoding="utf-8")
            ed["evidence"]["electoral_source"] = "neg/receipt.json"
            (m / cat_rel).write_text(yaml.safe_dump(cat, allow_unicode=True, sort_keys=False), encoding="utf-8")
            rc, out = preflight(r, "nac01")
            self.assertEqual(rc, 2, out)
            self.assertIn("registro electoral obsoleto", out["error"])
            d = plan(r, "nac01")  # como antes de T-568: bloqueo de identidad → SOURCE_GAP, sin preparar
            self.assertEqual(valores(d, "run_prepare_electoral")[:1], [False])
            gap = json.dumps(valores(d, "electoral_source_gap"))
            self.assertIn("SOURCE_GAP", gap)
            self.assertIn("DURABLE_ASSET_IDENTITY_INVALID", gap)

    def test_plan_00_prepara_electoral_sin_source_gap(self):
        d = plan(self.r, "nac01")
        self.assertEqual(valores(d, "run_prepare_electoral")[:1], [True])
        self.assertNotIn("SOURCE_GAP", json.dumps(d))
        self.assertEqual(valores(d, "run_generate")[:1], [False])  # reutiliza el M06 vigente (catálogo de 2023 congelado)
        self.assertEqual(valores(plan(self.r0, "nac01"), "run_prepare_electoral")[:1], [False])  # control 2023


if __name__ == "__main__":
    unittest.main()
