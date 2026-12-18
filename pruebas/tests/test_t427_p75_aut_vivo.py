#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: P75 de los aut (T-427), mitad de ESTADO VIVO: los votos versionados casan con el mapa vigente y el calendario
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: auditoría M-A7-03 (H-A7-01). `DatosReales` salió de `test_t427_p75_aut`: lee `publicaciones_visor.json`, la composición del run vigente y
  los MANIFEST de votos, que escriben los robots y las P00; 11 de los 20 rojos de `main` en 14 días eran este test sin que el código hubiera cambiado.
  Las pruebas del código (repositorio sintético) siguen bloqueando en `test_t427_p75_aut`.
CÓMO SE EJECUTA: solo con DDD_ESTADO_VIVO=1, hoy a mano: `DDD_ESTADO_VIVO=1 python -m unittest tests.test_t427_p75_aut_vivo`. Ningún job de CI lo exporta
  todavía: el cableado en el job `estado_vivo` y la nocturna de `p90-automatico.yml` (ruta protegida) está propuesto en `PROPUESTA_p90_estado_vivo.diff`.
  Sin la variable se salta con motivo (declarado en skips_declarados.json); NO está desactivado: es la comprobación del estado vivo.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import p75_doble_vuelta_r2 as p75  # noqa: E402


@unittest.skipUnless(os.environ.get("DDD_ESTADO_VIVO") == "1", "estado vivo: solo con DDD_ESTADO_VIVO=1 (el cableado en el workflow está propuesto y aún no aplicado)")
class DatosReales(unittest.TestCase):
    """Los votos versionados casan con la composición del run M08 vigente y con el calendario (sin red ni R2)."""

    def test_trece_aut_con_votos_del_mapa_vigente(self):
        con = sorted(p.name for p in (ROOT / p75.VOTOS_AUT).iterdir() if p.is_dir())
        self.assertEqual(con, sorted(["aut01", "aut02", "aut04", "aut05", "aut06", "aut07", "aut09", "aut10", "aut12", "aut13", "aut15", "aut16", "aut17", "aut18", "aut19"]
                         + [t for t in ("aut03", "aut08", "aut14") if t in con]))  # T-426 añade aut03, aut08 y aut14; T-676, aut18 y aut19
        vig = dict(p75.territorios_aut(ROOT))
        for t in con:
            ele = p75.eleccion_vigente_aut(ROOT, t)
            csvp, man, estado = p75.votos_aut(ROOT, t, vig[t], ele)
            if estado == "VOTOS_DE_OTRO_MAPA" and man and int(man["run_m08"]) > int(vig[t]):  # P77 por delante de la publicación (P40)
                csvp, man, estado = p75.votos_aut(ROOT, t, str(man["run_m08"]), ele)
            self.assertEqual(estado, "", t)
            self.assertEqual(man["territorio"], t)
            self.assertTrue(man["cuadre"].get("ok") or man["cuadre"].get("exacto"), t)  # reagregación u T-426

    def test_reagregacion_usa_la_composicion_del_run_vigente(self):
        import reagregacion_autonomicas as ra
        ruta, run = ra.composicion_vigente("aut17")
        self.assertEqual(run, dict(p75.territorios_aut(ROOT))["aut17"])
        self.assertEqual(ruta, ROOT / f"motor/datos/composicion/runs/aut17_{run}.csv")
        with self.assertRaises(SystemExit):
            ra.composicion_vigente("aut99")

    def test_no_aplica_no_tiene_votos(self):
        for t in p75.NO_APLICA:
            self.assertFalse((ROOT / p75.VOTOS_AUT / t).exists(), t)

    def test_aut18_y_aut19_se_procesan_y_un_cuadre_roto_las_aparta(self):
        """T-682: aut18 y aut19 ya no son NO_APLICA; un MANIFEST suyo con `cuadre.ok` falso no vale (CUADRE_NO_OK) y `procesar_aut` la deja apartada."""
        with tempfile.TemporaryDirectory() as td:
            self.assertNotIn("aut18", p75.NO_APLICA)
            self.assertNotIn("aut19", p75.NO_APLICA)
            run = dict(p75.territorios_aut(ROOT))["aut19"]
            origen = ROOT / p75.VOTOS_AUT / "aut19/202305"
            roto = Path(td) / "votos/aut19/202305"
            roto.mkdir(parents=True)
            (roto / "aut19_partidos.csv").write_bytes((origen / "aut19_partidos.csv").read_bytes())
            man = json.loads((origen / "MANIFEST.json").read_text(encoding="utf-8"))
            self.assertIs(man["cuadre"]["ok"], True)
            man["cuadre"]["ok"] = False
            (roto / "MANIFEST.json").write_text(json.dumps(man), encoding="utf-8")
            with mock.patch.object(p75, "VOTOS_AUT", Path(td) / "votos"):
                self.assertEqual(p75.votos_aut(ROOT, "aut19", run, "2023-05")[2], "CUADRE_NO_OK")
                f = p75.procesar_aut(ROOT, "aut19", run, Path(td))
                self.assertEqual((f["estado"], p75.clasificar(f)), ("CUADRE_NO_OK", "apartada"))


if __name__ == "__main__":
    unittest.main()
