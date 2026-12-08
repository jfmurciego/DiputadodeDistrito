# VERSIÓN: 1.0.2 · FECHA: 2026-11-12 · CAMBIOS: T-230b, idempotencia del registro del par ante campos derivados.
# CAMBIOS: 1.0.2 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
# ANTERIOR: archivo/legacy/tests/test_t230b_par_idempotente_v1.0.1_20261207.py
# CAMBIOS 1.0.1 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
# ANTERIOR (1.0.1): archivo/legacy/tests/test_t230b_par_idempotente_v1.0.0_20261112.py
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from herramientas import registrar_par_fuentes_legislatura as rp

SHA = "29577f2efcc4d643fc6a1b7c5c88313ecdc936fe32bee397f971f1b5dfd49d0b"


def _pair(reuse: dict, *, artifact: str = "a" * 64, pair_sha: str = SHA) -> dict:
    return {
        "schema": "x",
        "territory_id": "nac01",
        "edition": "2023",
        "territorial_source": {"run_id": 1, "artifact_sha256": artifact},
        "electoral_source": {"run_id": 2, "artifact_sha256": "b" * 64},
        "territorial_product_reuse": reuse,
        "pair_sha256": pair_sha,
    }


OLD = {"available": False, "geometric_reuse_compatible": False, "reason": "NO_TERRITORIAL_PRODUCT"}
NEW = {"available": True, "geometric_reuse_compatible": True, "reason": "SOURCE_IDENTITY_MATCH"}


class RegistroParIdempotente(unittest.TestCase):
    def _run(self, stored: dict | None, rebuilt: dict, *, verify_only: bool = False):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "motor").mkdir()  # árbol temporal con motor/: la herramienta resuelve los datos bajo tmp/motor
        path = (
            tmp / "motor/territorios" / rebuilt["territory_id"] / "evidencia/pares_fuentes"
            / rebuilt["edition"] / f"{rebuilt['pair_sha256']}.json"
        )
        if stored is not None:
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(stored, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        before = path.read_bytes() if stored is not None else None
        (tmp / "rv.json").write_text("{}", encoding="utf-8")
        with mock.patch.object(rp, "build_pair", return_value=rebuilt), mock.patch.object(
            rp, "_set_pair_pointer"
        ) as pointer:
            result = rp.register_pair(
                root_dir=tmp, territory="Congreso Álava",
                remote_verification_path=tmp / "rv.json", verify_only=verify_only,
            )
        return result, path, before, pointer

    def test_alava_solo_cambia_campo_derivado_acepta_sin_reescribir(self):
        for verify_only in (False, True):
            result, path, before, _ = self._run(_pair(OLD), _pair(NEW), verify_only=verify_only)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(result["territorial_product_reuse"], OLD)
            self.assertEqual(result["pair_sha256"], SHA)

    def test_receipt_real_de_alava(self):
        root = Path(__file__).resolve().parents[2]
        real = root / "motor/territorios/nac01/evidencia/pares_fuentes/2025" / f"{SHA}.json"
        if not real.is_file():
            self.skipTest("receipt de Álava no presente")
        stored = json.loads(real.read_text(encoding="utf-8"))
        self.assertEqual(stored["territorial_product_reuse"]["reason"], "NO_TERRITORIAL_PRODUCT")
        rebuilt = {**stored, "territorial_product_reuse": NEW}
        result, path, before, _ = self._run(stored, rebuilt)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(result["territorial_product_reuse"]["reason"], "NO_TERRITORIAL_PRODUCT")
        otro = {**rebuilt, "electoral_source": {**stored["electoral_source"], "run_id": 1}}
        with self.assertRaisesRegex(rp.PreparedSourcePairBlock, "contradictorio"):
            self._run(stored, otro)

    def test_contradiccion_real_sigue_bloqueando(self):
        with self.assertRaisesRegex(rp.PreparedSourcePairBlock, "contradictorio"):
            self._run(_pair(OLD), _pair(NEW, artifact="c" * 64))
        with self.assertRaisesRegex(rp.PreparedSourcePairBlock, "contradictorio"):
            self._run(_pair(OLD), _pair(OLD, artifact="c" * 64), verify_only=True)

    def test_identico_y_nuevo(self):
        result, path, before, pointer = self._run(_pair(NEW), _pair(NEW))
        self.assertEqual(path.read_bytes(), before)
        pointer.assert_called_once()
        result, path, before, _ = self._run(None, _pair(NEW))
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), _pair(NEW))
        with self.assertRaisesRegex(rp.PreparedSourcePairBlock, "ausente"):
            self._run(None, _pair(NEW), verify_only=True)


if __name__ == "__main__":
    unittest.main()
