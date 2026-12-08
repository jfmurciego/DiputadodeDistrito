"""T-570: el catálogo vivo de las 52 circunscripciones del Congreso no bloquea la 00 «Reutilizar» por linaje.

VERSIÓN: 1.4.0 · FECHA: 2026-12-02
ANTERIOR: 1.3.0 (git:origin/main; sin copia en archivo/legacy/ por ser test)
CAMBIOS 1.4.0 (T-696): el test de nac22 ya no fija el run del paquete (cambia con cada P10): comprueba paquete↔manifiesto.
CAMBIOS 1.3.0 (T-693): la aserción «nac08 pendiente» usa catálogo sintético, no el estado vivo del catálogo real.
CAMBIOS 1.2.0 (T-672b): la exención se limita al bloqueo «territorial_source→territorial_product» y la pendiente exige
también que el run_id del preflight (no solo el de su `source`) coincida con `preparation_evidence`.
CAMBIOS 1.1.0 (T-672): una fuente nueva con «evaluación de generación pendiente» explícita (generation_preflight del
catálogo con decision/evaluation_status PENDING, ligado al mismo run y sha256 del paquete registrado y con
generation_enabled distinto de true) no cuenta como bloqueo de linaje: es el estado transitorio que escribe la P10/P11
hasta regenerar el mapa. Sin pendiente (caso nac22) sigue contando. Nada se infiere por fechas.
Causa (nac22): una P10 posterior (45141456090) re-registró el paquete fuente en el catálogo, pero el producto M06 vigente
(43772965482) enlaza el paquete 43772965482 en su manifiesto; `build_plan` daba DURABLE_LINEAGE_INCOMPATIBLE:
territorial_source→territorial_product. El valor esperado es literal: run y sha256 del recibo 43772965482.
"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from herramientas.resolver_ejecucion_completa import build_plan  # noqa: E402

NAC22_PAQUETE = {
    "run_id": 43772965482,
    "artifact_sha256": "5eb0cd85d8e328aaac758a4a280374e8a3680a548a39003ded7b1b0a7da17eaf",
}


ENLACE_FUENTE_PRODUCTO = "territorial_source→territorial_product"


def _fila_2025(catalogo: dict, territorio: str) -> dict:
    fila = next(t for t in catalogo["territories"] if t["territory_id"] == territorio)
    return fila["editions"]["2025"]


def generacion_pendiente(edicion: dict, root: Path = ROOT) -> bool:
    """True solo si el catálogo declara de forma explícita «evaluación de generación pendiente» del paquete registrado.

    Exige: generation_enabled distinto de true; generation_preflight legible con decision y evaluation_status PENDING,
    y su `run_id` y su `source` (run_id, artifact_sha256) iguales a los de `preparation_evidence` (la pendiente es de ESTE paquete).
    """
    if edicion.get("generation_enabled") is True:
        return False
    ruta = (edicion.get("evidence") or {}).get("generation_preflight")
    if not ruta or not (root / ruta).is_file():
        return False
    try:
        ev = json.loads((root / ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    prep = edicion.get("preparation_evidence") or {}
    src = ev.get("source") or {}
    return (
        ev.get("kind") == "generation_preflight"
        and ev.get("decision") == "PENDING"
        and ev.get("evaluation_status") == "PENDING"
        and str(ev.get("run_id")) == str(prep.get("run_id"))
        and str(src.get("run_id")) == str(prep.get("run_id"))
        and src.get("artifact_sha256") == prep.get("artifact_sha256")
    )


def bloqueos_de_linaje(catalogo_path: Path, root: Path = ROOT, territorios=None, raiz_evidencia: Path = ROOT) -> dict:
    """Bloqueos DURABLE_LINEAGE de la 00 «Reutilizar», sin contar los de generación pendiente explícita."""
    cat = yaml.safe_load(catalogo_path.read_text(encoding="utf-8"))
    bloqueadas = {}
    for t in territorios or [f"nac{i:02d}" for i in range(1, 53)]:
        try:
            build_plan(territory=t, edition="2025", execution_mode="reuse", catalog=catalogo_path, root_dir=root)
        except ValueError as exc:
            msg = str(exc)
            if "DURABLE_LINEAGE" not in msg:
                continue
            # Solo el bloqueo fuente→producto puede ser una pendiente; cualquier otra contradicción de linaje cuenta.
            if ENLACE_FUENTE_PRODUCTO in msg and generacion_pendiente(_fila_2025(cat, t), raiz_evidencia):
                continue
            bloqueadas[t] = msg
    return bloqueadas


class LinajeCongreso(unittest.TestCase):
    def test_nac22_catalogo_apunta_al_paquete_que_enlaza_su_manifiesto(self):
        """Invariante válido en cualquier estado: si el producto M06 enlaza un paquete, el catálogo apunta al mismo
        o hay una pendiente explícita (generation_preflight PENDING) ligada al paquete registrado."""
        cat = yaml.safe_load((ROOT / "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))
        ed = _fila_2025(cat, "nac22")
        prep = ed["preparation_evidence"]
        self.assertTrue(prep.get("run_id") and prep.get("artifact_sha256"))
        try:
            bloq = bloqueos_de_linaje(ROOT / "motor/configuracion/catalogo_preparacion.yaml", territorios=["nac22"])
        except Exception as exc:  # noqa: BLE001
            self.fail(str(exc))
        self.assertEqual(bloq, {})

    def test_las_52_planifican_sin_bloqueo_de_linaje(self):
        self.assertEqual(bloqueos_de_linaje(ROOT / "motor/configuracion/catalogo_preparacion.yaml"), {})


class GeneracionPendiente(unittest.TestCase):
    """T-672: pendiente explícita → no bloquea; sin pendiente (nac22) → bloquea."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)

    def _catalogo_temporal(self, cambios: dict):
        cat = copy.deepcopy(yaml.safe_load((ROOT / "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8")))
        for t, f in cambios.items():
            f(_fila_2025(cat, t))
        ruta = self.raiz / "catalogo.yaml"
        ruta.write_text(yaml.safe_dump(cat, allow_unicode=True, sort_keys=False), encoding="utf-8")
        return ruta, cat

    def _paquete_nuevo(self, run_id: int, sha: str):
        """Paquete fuente regenerado que el producto M06 vigente todavía no enlaza (lo que hace la P10)."""
        def f(ed):
            ed["preparation_evidence"].update(run_id=run_id, artifact_sha256=sha)
        return f

    def _con_pendiente(self, t: str, run_id: int, sha: str):
        """Lo anterior + preflight PENDING ligado a ese paquete (lo que registra la P11/P10)."""
        def f(ed):
            self._paquete_nuevo(run_id, sha)(ed)
            rel = f"evidencia_{t}.json"
            (self.raiz / rel).write_text(json.dumps({
                "kind": "generation_preflight", "decision": "PENDING", "evaluation_status": "PENDING",
                "run_id": run_id, "source": {"run_id": run_id, "artifact_sha256": sha},
            }), encoding="utf-8")
            ed.setdefault("evidence", {})["generation_preflight"] = rel
            ed["generation_enabled"] = False
        return f

    def test_sin_pendiente_bloquea_como_nac22(self):
        ruta, _ = self._catalogo_temporal({"nac22": self._paquete_nuevo(46800000001, "0" * 64)})
        self.assertIn("nac22", bloqueos_de_linaje(ruta, territorios=["nac22"], raiz_evidencia=self.raiz))

    def test_con_pendiente_explicita_no_bloquea(self):
        ruta, _ = self._catalogo_temporal({"nac22": self._con_pendiente("nac22", 46800000001, "0" * 64)})
        self.assertEqual(bloqueos_de_linaje(ruta, territorios=["nac22"], raiz_evidencia=self.raiz), {})

    def test_pendiente_de_otro_paquete_ya_habilitada_o_sin_fichero_no_vale(self):
        _, cat = self._catalogo_temporal({"nac22": self._con_pendiente("nac22", 46800000001, "0" * 64)})
        ed = _fila_2025(cat, "nac22")
        self.assertTrue(generacion_pendiente(ed, self.raiz))
        otro = copy.deepcopy(ed)
        otro["preparation_evidence"]["artifact_sha256"] = "f" * 64
        self.assertFalse(generacion_pendiente(otro, self.raiz))
        # Solo el run_id de nivel superior del preflight difiere (source.run_id y sha256 coinciden).
        ruta = self.raiz / ed["evidence"]["generation_preflight"]
        ev = json.loads(ruta.read_text(encoding="utf-8"))
        ev["run_id"] = 46800000099
        ruta.write_text(json.dumps(ev), encoding="utf-8")
        self.assertFalse(generacion_pendiente(ed, self.raiz))
        ev["run_id"] = int(ed["preparation_evidence"]["run_id"])
        ruta.write_text(json.dumps(ev), encoding="utf-8")
        habilitada = copy.deepcopy(ed)
        habilitada["generation_enabled"] = True
        self.assertFalse(generacion_pendiente(habilitada, self.raiz))
        sin_fichero = copy.deepcopy(ed)
        sin_fichero["evidence"]["generation_preflight"] = "no/existe.json"
        self.assertFalse(generacion_pendiente(sin_fichero, self.raiz))

    def test_la_exencion_solo_cubre_fuente_a_producto(self):
        ruta, _ = self._catalogo_temporal({"nac22": self._con_pendiente("nac22", 46800000001, "0" * 64)})
        otro = ValueError("CONTINUE_DURABLE_BLOCK: DURABLE_LINEAGE_INCOMPATIBLE: territorial_product→certificacion: x")
        with unittest.mock.patch(f"{__name__}.build_plan", side_effect=otro):
            self.assertIn("nac22", bloqueos_de_linaje(ruta, territorios=["nac22"], raiz_evidencia=self.raiz))

    def test_nac01_a_11_con_pendiente_sintetica_no_bloquean_y_el_catalogo_real_no_bloquea_nac08(self):
        # T-693: «pendiente» sobre catálogo sintético (el estado vivo de nac08 cambia con cada campaña).
        ids = [f"nac{i:02d}" for i in range(1, 12)]
        ruta, cat = self._catalogo_temporal({t: self._con_pendiente(t, 46800000002, "1" * 64) for t in ids})
        self.assertTrue(generacion_pendiente(_fila_2025(cat, "nac08"), self.raiz))
        self.assertEqual(bloqueos_de_linaje(ruta, territorios=ids, raiz_evidencia=self.raiz), {})
        real = ROOT / "motor/configuracion/catalogo_preparacion.yaml"
        self.assertEqual(bloqueos_de_linaje(real, territorios=["nac08"]), {})


if __name__ == "__main__":
    unittest.main()
