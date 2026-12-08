# -*- coding: utf-8 -*-
"""T-529: el mapa de almacenamiento declara dónde vive cada clase de dato y el repositorio no escribe nada fuera de él.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.2.0 · FECHA: 2026-12-05 · ESTADO: candidato
ANTERIOR: archivo/legacy/tests/test_t529_mapa_almacenamiento_v1.1.1_20261205.py
CAMBIOS: 1.2.0 (tarea B, tema 6): ya no sube artefactos ningún workflow; el control negativo del detector usa un nombre sintético
  (`ddd-historico-x`) en lugar de leer los workflows, y un test fija que el repositorio no sube ninguno.
ANTERIOR (1.1.1): archivo/legacy/tests/test_t529_mapa_almacenamiento_v1.1.0_20261202.py
CAMBIOS: 1.1.1 (T-598b): el control negativo del detector usa `ddd-historico-` (P00 Campaña): `ddd-audit-` ya no se sube.
CAMBIOS: 1.1.0 (T-598b): los dos sentidos: además de «lo que se sube está en el mapa», «lo que lista el mapa se sube»
  (un prefijo de `artefactos` sin ningún `upload-artifact` que empiece por él falla), con su control negativo.
  1.0.0: fichero nuevo.
MOTIVO: hallazgo E-6 de T-509. Falla si un `upload-artifact`, un prefijo de R2 escrito por el código o una clave de los
índices y contratos no está en `motor/orchestracion/mapa_almacenamiento.yaml`. Lista, sin fallar todavía, las clases
irrepetibles con menos de dos copias (el fallo duro y la poda condicionada entran al cerrar T-528). No lee el bucket.
"""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
MAPA = ROOT / "motor/orchestracion" / "mapa_almacenamiento.yaml"
REPETIBLE = {"si", "parcial", "no", "desconocido"}
# Literales de R2 que escribe el código: dos segmentos como mínimo, para no confundir rutas locales (`fuentes/…`).
RX_R2_LITERAL = re.compile(
    r"""["'](?:r2://[a-z0-9-]+/)?"""
    r"""((?:arc-[ep]/[a-z0-9][a-z0-9_-]*/?|interno/[a-z0-9][a-z0-9_-]*/?|web/actual/|publicado/[a-z0-9][a-z0-9_-]*))"""
)
RX_R2_REF = re.compile(r"(?:r2://[a-z0-9-]+/)?((?:arc-[ep]|interno)/[A-Za-z0-9_./-]+)")


def cargar() -> dict:
    return yaml.safe_load(MAPA.read_text(encoding="utf-8"))


def _prefijos_artefactos(mapa: dict) -> list[str]:
    return [p for c in mapa["clases"] for p in c.get("artefactos", [])]


def _cubre_r2(mapa: dict, clave: str) -> bool:
    for c in mapa["clases"]:
        if any(clave.startswith(p) for p in c.get("prefijos_r2", [])):
            return True
        if any(re.search(p, clave) for p in c.get("patrones_r2", [])):
            return True
    return False


def nombres_upload_artifact() -> dict[str, str]:
    """Parte literal (antes de `${{`) del `name` de cada `actions/upload-artifact` → workflow."""
    salida: dict[str, str] = {}
    for f in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        doc = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        for job in (doc.get("jobs") or {}).values():
            for paso in (job or {}).get("steps") or []:
                if str(paso.get("uses", "")).startswith("actions/upload-artifact"):
                    nombre = str((paso.get("with") or {}).get("name", "")).strip()
                    salida[re.split(r"\$\{\{", nombre)[0]] = f.name
    return salida


def prefijos_sin_upload(mapa: dict, subidos: dict[str, str]) -> list[str]:
    return sorted({p for p in _prefijos_artefactos(mapa) if not any(n.startswith(p) for n in subidos)})


def literales_r2_del_codigo() -> dict[str, str]:
    salida: dict[str, str] = {}
    rutas = list((ROOT / "motor/herramientas").glob("*.py")) + list((ROOT / "motor/ddd_core").rglob("*.py"))
    rutas += list((ROOT / ".github" / "workflows").glob("*.yml"))
    for f in sorted(rutas):
        for m in RX_R2_LITERAL.finditer(f.read_text(encoding="utf-8", errors="ignore")):
            salida.setdefault(m.group(1), str(f.relative_to(ROOT)))
    return salida


def claves_de_indices_y_contratos() -> dict[str, str]:
    """Claves de R2 que citan los índices versionados y los contratos (motor/territorios/ y motor/configuracion/historico_epoca/)."""
    salida: dict[str, str] = {}
    orq = ROOT / "motor/orchestracion"
    for k in json.loads((orq / "archivo_r2.json").read_text(encoding="utf-8"))["artefactos"]:
        salida.setdefault(k, "motor/orchestracion/archivo_r2.json")
    for v in json.loads((orq / "fuentes_r2.json").read_text(encoding="utf-8"))["fuentes"].values():
        if v.get("clave"):
            salida.setdefault(v["clave"], "motor/orchestracion/fuentes_r2.json")
    for k in json.loads((orq / "almacen_m06_r2.json").read_text(encoding="utf-8"))["objetos"]:
        salida.setdefault(k, "motor/orchestracion/almacen_m06_r2.json")
    for base in (ROOT / "motor/territorios", ROOT / "motor/configuracion" / "historico_epoca"):
        for f in sorted(base.rglob("*")):
            if f.suffix not in {".json", ".yaml", ".yml", ".csv"} or not f.is_file():
                continue
            for m in RX_R2_REF.finditer(f.read_text(encoding="utf-8", errors="ignore")):
                clave = m.group(1)
                if clave.count("/") >= 2:  # `arc-e/.` y similares en prosa no son claves
                    salida.setdefault(clave, str(f.relative_to(ROOT)))
    return salida


def irrepetibles_con_menos_de_dos_copias(mapa: dict) -> list[dict]:
    """Clases irrepetibles (o sin dato) con menos de dos copias; las transitorias cuentan en su clase de destino."""
    return [
        c for c in mapa["clases"]
        if c["repetible"] in {"no", "desconocido"} and not c.get("transitoria_de") and (c["copias"] or 0) < 2
    ]


class MapaAlmacenamiento(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mapa = cargar()

    def test_estructura(self):
        ids = [c["id"] for c in self.mapa["clases"]]
        self.assertEqual(len(ids), len(set(ids)), "ids repetidos")
        for c in self.mapa["clases"]:
            with self.subTest(clase=c["id"]):
                for campo in ("descripcion", "donde", "copias", "repetible", "regeneracion"):
                    self.assertIn(campo, c)
                self.assertTrue(c["donde"])
                self.assertIn(c["repetible"], REPETIBLE)
                self.assertTrue(c["copias"] is None or (isinstance(c["copias"], int) and c["copias"] >= 0))
                if c.get("transitoria_de"):
                    self.assertIn(c["transitoria_de"], ids)
                for p in c.get("patrones_r2", []):
                    re.compile(p)

    def test_cada_upload_artifact_tiene_clase(self):
        prefijos = _prefijos_artefactos(self.mapa)
        sin = {n: w for n, w in nombres_upload_artifact().items() if not any(n.startswith(p) for p in prefijos)}
        self.assertEqual(sin, {}, f"upload-artifact sin clase en {MAPA.name}: {sin}")

    def test_ningun_workflow_sube_artefactos_de_actions(self):
        """Tema 6 (tarea B): el almacenamiento de GitHub está al límite; todo producto va a R2."""
        self.assertEqual(nombres_upload_artifact(), {})

    def test_cada_prefijo_del_mapa_se_sube(self):
        """El otro sentido (T-598b): un prefijo de `artefactos` que ningún workflow sube es un sitio que ya no existe."""
        self.assertEqual(prefijos_sin_upload(self.mapa, nombres_upload_artifact()), [],
                         f"prefijos de `artefactos` en {MAPA.name} que ningún upload-artifact sube")

    def test_el_detector_ve_un_prefijo_muerto(self):
        mapa = cargar()
        mapa["clases"][0].setdefault("artefactos", []).append("ci-unittest-")
        self.assertEqual(prefijos_sin_upload(mapa, nombres_upload_artifact()), ["ci-unittest-"])

    def test_cada_prefijo_r2_del_codigo_tiene_clase(self):
        sin = {p: f for p, f in literales_r2_del_codigo().items() if not _cubre_r2(self.mapa, p)}
        self.assertEqual(sin, {}, f"prefijos de R2 sin clase en {MAPA.name}: {sin}")

    def test_cada_clave_de_indices_y_contratos_tiene_clase(self):
        sin = {k: f for k, f in claves_de_indices_y_contratos().items() if not _cubre_r2(self.mapa, k)}
        self.assertEqual(sin, {}, f"claves de R2 sin clase en {MAPA.name} (primeras 10): {dict(list(sin.items())[:10])}")

    def test_el_detector_ve_una_clase_que_falta(self):
        """Sin la clase de los estados de etapa, el detector de upload-artifact tiene que dar error."""
        mapa = cargar()
        mapa["clases"] = [c for c in mapa["clases"] if c["id"] != "actions_estados_etapa"]
        prefijos = _prefijos_artefactos(mapa)
        sin = [n for n in {"ddd-historico-x": "p00.yml"} if not any(n.startswith(p) for p in prefijos)]
        self.assertIn("ddd-historico-x", sin)
        mapa = cargar()
        mapa["clases"] = [c for c in mapa["clases"] if c["id"] != "paquetes_p10"]
        self.assertFalse(_cubre_r2(mapa, "arc-e/paquetes-p10/x.zip"))

    def test_lista_irrepetibles_con_menos_de_dos_copias(self):
        """Informe, no fallo: el fallo duro entra cuando cierre T-528."""
        lista = irrepetibles_con_menos_de_dos_copias(self.mapa)
        sys.stderr.write("\nT-529 · irrepetibles con menos de dos copias (aviso, no falla):\n")
        for c in lista:
            sys.stderr.write(f"  - {c['id']}: copias={c['copias']} repetible={c['repetible']} · {c['donde']}\n")
        self.assertGreaterEqual(len(lista), 1, "el informe debe ver al menos paquetes_p10")
        self.assertIn("paquetes_p10", [c["id"] for c in lista])
        self.assertNotIn("git_arbol_main", [c["id"] for c in lista])


if __name__ == "__main__":
    unittest.main()
