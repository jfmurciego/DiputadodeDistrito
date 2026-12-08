#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del catálogo de procedencia (T-74)
VERSIÓN: 1.4.2 · FECHA: 2026-11-29 · ESTADO: candidato
CAMBIOS: 1.4.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS: 1.4.1 (T-530): el índice sintético de R2 usa la clave nueva `interno/…` con `ddd-minimo-<run>-M06` (ya no `ddd-state-`); fixture regenerado.
  1.4.0 (T-326): en PR (DDD_EN_PR=1) el catálogo versionado se compara con generar() sobre una raíz congelada
  (pruebas/tests/fixtures/catalogo_procedencia, sha256 en MANIFEST.json); la comparación con el fichero vivo sigue en main, la nocturna y el job «Estado vivo».
  Pérdida asumida: en PR no se detecta que el catálogo vivo difiera de generar(ROOT) (edición a mano o cambio de publicaciones.yaml/
  catalogo_preparacion.yaml/contratos_infoelectoral.yaml sin regenerar): solo lo ve el push a main. Un cambio de generar() sí falla en PR.
  1.3.0 (T-300): fija «motor» (Deslinde y su versión del pyproject) y «fuentes_oficiales.resultados_electorales» (de contratos_infoelectoral).
  1.2.2 (T-203): sin literal de id viejo (guardián T-220): id_legacy('aut01').
  1.2.1 (T-203): en el repositorio, 0 fuentes vacías con ids nuevos y «eleccion» en todos los productos.
  1.2.0 (T-203): «eleccion» por producto y fuente hallada por id nuevo (aut/nac).
  1.1.0 (T-203): aviso ORIGEN_M06_NO_PUBLICADO por (territorio, elección).
ANTERIOR: archivo/legacy/tests/test_catalogo_procedencia_v1.4.0_20261114.py
FUNCIÓN: registros sintéticos: producto completo, M08 publicado sin sha256 (ERROR), composición de un M06 no
  publicado (AVISO), determinismo; y en el repositorio, catálogo versionado igual al regenerado y sin errores.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import catalogo_procedencia as cp  # noqa: E402
from ddd_core.territorio_ids import id_legacy  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402

H = "a" * 64


def escribir(raiz: Path, rel: str, datos) -> None:
    p = raiz / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(datos) if rel.endswith(".json") else datos, encoding="utf-8")


def repo_sintetico(raiz: Path, sha_m08=H) -> None:
    prod = {"repository": "r", "territory_id": "t1", "territory_label": "T1", "publication_status": "PUBLICABLE"}
    escribir(raiz, "motor/orchestracion/publicaciones_visor.json", {"products": [
        dict(prod, id="m06-t1-10", kind="canonical_m06", run_id="10", blob_sha="b6", sha256=H),
        dict(prod, id="m08-t1-10", kind="canonical_m08", run_id="10", blob_sha="b8", sha256=sha_m08),
    ], "ensembles": []})
    escribir(raiz, "motor/orchestracion/archivo_r2.json", {"artefactos": {"interno/estados/x/t1/publicado/minimo-m06.zip": {
        "territorio": "t1", "run_id": "10", "artefacto": "ddd-minimo-10-M06", "artefacto_origen": "ddd-state-10-M06",
        "url": "r2://x/interno/estados/x/t1/publicado/minimo-m06.zip", "sha256": "c" * 64}}})
    escribir(raiz, "motor/datos/composicion/MANIFEST.json", {"territorios": {"t1": {
        "run_id": "9", "sha256_m06": "f" * 64, "sha256_csv": "d" * 64}}})
    escribir(raiz, "motor/configuracion/catalogo_preparacion.yaml", (
        "default_edition: '2025'\nterritories:\n- territory_id: t1\n  editions:\n    '2025':\n"
        "      preparation_evidence: {run_id: 5, package_sha256: " + "e" * 64 + "}\n"
        "      evidence: {electoral_source: territorios/t1/evidencia/fuentes_electorales/2025/" + H + "/7/receipt.json}\n"))


class CatalogoSintetico(unittest.TestCase):
    def test_producto_completo_y_avisos(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            repo_sintetico(raiz)
            cat = cp.generar(raiz)
            t = cat["territorios"]["t1"]
            self.assertEqual(t["fuente_territorial"]["package_sha256"], "e" * 64)
            self.assertEqual(t["fuente_electoral"]["identity_sha256"], H)
            m06 = next(p for p in t["productos"] if p["producto"] == "M06")
            self.assertEqual(m06["copias_r2"][0]["url"], "r2://x/interno/estados/x/t1/publicado/minimo-m06.zip")
            self.assertEqual(m06["copia_git"]["blob_sha"], "b6")
            self.assertEqual(cat["resumen"]["errores"], 0)
            codigos = {(i["codigo"], i["producto"]) for i in cat["incoherencias"]}
            self.assertIn(("ORIGEN_M06_NO_PUBLICADO", "composicion"), codigos)
            self.assertIn(("SIN_COPIA_R2", "M08"), codigos)
            self.assertEqual(cp.serializar(cat), cp.serializar(cp.generar(raiz)))

    def test_origen_m06_por_eleccion(self):
        # El sha256_m06 es el del M06 de 2023: vale para 2023 (sin election_date) y no para una composición de 2026.
        for extra, avisa in (({}, False), ({"election_date": "2026-11-29"}, True)):
            with tempfile.TemporaryDirectory() as d:
                raiz = Path(d)
                repo_sintetico(raiz)
                escribir(raiz, "motor/datos/composicion/MANIFEST.json", {"territorios": {"t1": dict(
                    {"run_id": "9", "sha256_m06": H, "sha256_csv": "d" * 64}, **extra)}})
                cat = cp.generar(raiz)
                codigos = {(i["codigo"], i["producto"]) for i in cat["incoherencias"]}
                self.assertEqual(("ORIGEN_M06_NO_PUBLICADO", "composicion") in codigos, avisa, extra)

    def test_publicado_sin_sha256_es_error_y_comprobar_falla(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            repo_sintetico(raiz, sha_m08=None)
            self.assertEqual(cp.main(["--raiz", d]), 0)
            self.assertEqual(cp.generar(raiz)["resumen"]["errores"], 1)
            self.assertEqual(cp.main(["--raiz", d, "--comprobar"]), 1)

    def test_comprobar_detecta_catalogo_desfasado(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            repo_sintetico(raiz)
            cp.main(["--raiz", d])
            self.assertEqual(cp.main(["--raiz", d, "--comprobar"]), 0)
            escribir(raiz, "motor/orchestracion/archivo_r2.json", {"artefactos": {}})
            self.assertEqual(cp.main(["--raiz", d, "--comprobar"]), 1)


FIXTURE = ROOT / "pruebas/tests" / "fixtures" / "catalogo_procedencia"


def raiz_congelada(tmp: Path) -> Path:
    """Copia de la raíz congelada (entradas de generar() y su salida), tras verificar el sha256 de cada fichero."""
    files = json.loads((FIXTURE / "MANIFEST.json").read_text(encoding="utf-8"))["files"]
    for rel, sha in files.items():
        if hashlib.sha256((FIXTURE / rel).read_bytes()).hexdigest() != sha:
            raise AssertionError(f"fixture catalogo_procedencia alterado: {rel}")
    raiz = tmp / "raiz"
    # Solo se omite el MANIFEST.json de la raíz: datos/composicion y datos/resultados traen el suyo y son entradas del catálogo.
    shutil.copytree(FIXTURE, raiz, ignore=lambda d, names: ["MANIFEST.json"] if Path(d) == FIXTURE else [])
    return raiz


class CatalogoVersionado(unittest.TestCase):
    def _comprobar(self, raiz: Path):
        cat = cp.generar(raiz)
        versionado = (raiz_motor(raiz) / cp.SALIDA).read_text(encoding="utf-8")
        self.assertEqual(versionado, cp.serializar(cat),
                         "Regenera con: python motor/herramientas/catalogo_procedencia.py")
        self.assertEqual(cat["resumen"]["errores"], 0, cp.informe(cat))

    @unittest.skipUnless(os.environ.get("DDD_EN_PR") == "1", "la comparación con el estado vivo corre en main, nocturna y «Estado vivo»")
    def test_versionado_coincide_en_raiz_congelada(self):
        with tempfile.TemporaryDirectory() as d:
            self._comprobar(raiz_congelada(Path(d)))

    @unittest.skipIf(os.environ.get("DDD_EN_PR") == "1", "en PR el estado vivo puede cambiar bajo la PR: se prueba la raíz congelada")
    def test_versionado_coincide_y_sin_errores(self):
        self._comprobar(ROOT)

    def test_la_raiz_congelada_es_coherente_siempre(self):
        with tempfile.TemporaryDirectory() as d:
            self._comprobar(raiz_congelada(Path(d)))


class ProcedenciaPorEleccion(unittest.TestCase):
    def test_eleccion_en_cada_producto_y_fuente_por_id_nuevo(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            viejo = id_legacy("aut01")  # el visor aún publica con ids viejos
            repo_sintetico(raiz)
            v = json.loads((raiz / "motor/orchestracion/publicaciones_visor.json").read_text(encoding="utf-8"))
            v["products"][0]["territory_id"] = v["products"][1]["territory_id"] = viejo
            v["products"][1]["election_date"] = "2019-11-10"
            escribir(raiz, "motor/orchestracion/publicaciones_visor.json", v)
            escribir(raiz, "motor/configuracion/catalogo_preparacion.yaml",
                     "default_edition: '2025'\nterritories:\n- territory_id: aut01\n  editions:\n    '2025':\n"
                     "      preparation_evidence: {run_id: 7, package_sha256: " + H + "}\n")
            t = cp.generar(raiz)["territorios"][viejo]
            self.assertEqual({p["producto"]: p["eleccion"] for p in t["productos"]},
                             {"M06": "2023-07-23", "M08": "2019-11-10"})
            self.assertEqual(t["fuente_territorial"]["run_id"], "7")


    def test_repositorio_fuentes_y_eleccion_completas(self):
        cat = cp.generar(ROOT)
        vacias = [t for t, x in cat["territorios"].items()
                  if any(p["publicacion"] == "PUBLICABLE" for p in x["productos"]) and not x["fuente_territorial"]]
        self.assertEqual(vacias, [])
        self.assertTrue(all(p.get("eleccion") for x in cat["territorios"].values() for p in x["productos"]))


class MotorYResultadosOficiales(unittest.TestCase):
    def test_motor_y_fuente_de_resultados(self):
        cat = json.loads((raiz_motor(ROOT) / cp.SALIDA).read_text(encoding="utf-8"))
        version = re.search(r'^version\s*=\s*"([^"]+)"',
                            (ROOT / "motor/paquetes/deslinde/pyproject.toml").read_text(encoding="utf-8"), re.M).group(1)
        self.assertEqual(cat["motor"], {"nombre": "Deslinde", "version": version})
        res = cat["fuentes_oficiales"]["resultados_electorales"]["2023-07-23"]
        self.assertTrue(res["url"].startswith("https://infoelectoral.interior.gob.es/"))
        self.assertRegex(res["sha256"], r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
