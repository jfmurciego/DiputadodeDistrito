#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-516 (D-217): el guion de lanzar compone el dispatch desde una ficha D-52 y no envía nunca en las pruebas.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
FECHA: 2026-11-30
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: fija las salidas 2 (ficha caducada o petición fuera de su alcance) y 3 (falta la frase) con las dos fichas 1.1.0 de la
  #1075 (copias en `tests/fixtures/guion_lanzar/`), y que el comando impreso es el que se enviaría. El valor esperado sale
  de las fichas, no del código. Ninguna prueba ejecuta `gh`: el envío se simula con una función.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import datetime as dt
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "guion_lanzar"
GUION = ROOT / "herramientas" / "guion_lanzar.py"
NOCHE = FIX / "2026-11-29_noche-generales.md"
REGEN = FIX / "2026-11-29_regeneracion-exacto-un-hilo.md"
ANTES = "2026-11-30T10:00"

sys.path.insert(0, str(ROOT / "herramientas"))
import guion_lanzar  # noqa: E402


def cli(ficha: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(GUION), str(ficha), "--ahora", ANTES, *args],
                          capture_output=True, text=True, cwd=ROOT)


def con_frase(origen: Path, destino: Path, frase: str, hora: str = "2026-11-30 11:00") -> Path:
    """Copia la ficha real con la frase del propietario rellenada (la ficha real sigue PENDIENTE)."""
    t = origen.read_text(encoding="utf-8")
    t = re.sub(r"^(- Frase literal del propietario:).*$", rf"\1 {frase}", t, flags=re.M)
    t = re.sub(r"^(- Fecha y hora de la frase \(Europe/Madrid\):).*$", rf"\1 {hora}", t, flags=re.M)
    destino.write_text(t, encoding="utf-8")
    return destino


class Fichas(unittest.TestCase):
    def test_las_fichas_reales_siguen_en_borrador(self):
        for f in (NOCHE, REGEN):
            self.assertIn("VERSIÓN: 1.1.0", f.read_text(encoding="utf-8"))
            self.assertIn("Frase literal del propietario: PENDIENTE", f.read_text(encoding="utf-8"))


class SinFrase(unittest.TestCase):
    def test_noche_sin_frase_sale_3_y_no_imprime_comando(self):
        r = cli(NOCHE, "--workflow", "00", "--territorio", "nac42")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(r.stdout, "")

    def test_regeneracion_sin_frase_sale_3(self):
        r = cli(REGEN, "--workflow", "00", "--territorio", "nac43")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(r.stdout, "")

    def test_frase_que_no_nombra_la_ficha_sale_3(self):
        with tempfile.TemporaryDirectory() as d:
            f = con_frase(NOCHE, Path(d) / NOCHE.name, "«Adelante.»")
            r = cli(f, "--workflow", "00", "--territorio", "nac42")
            self.assertEqual(r.returncode, 3, r.stderr)


class Alcance(unittest.TestCase):
    def test_nac22_esta_fuera_en_la_noche(self):
        r = cli(NOCHE, "--workflow", "00", "--territorio", "nac22")
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_autonomica_y_territorio_inexistente_salen_2(self):
        for t in ("aut01", "nac99"):
            self.assertEqual(cli(NOCHE, "--workflow", "00", "--territorio", t).returncode, 2, t)

    def test_regeneracion_nac12_y_nac48_fuera_nac22_dentro(self):
        # FUERA de la ficha: nac12 en la ola 1 y nac48. nac22 está en la ola 2.
        self.assertEqual(cli(REGEN, "--workflow", "00", "--territorio", "nac12").returncode, 2)
        self.assertEqual(cli(REGEN, "--workflow", "00", "--territorio", "nac48").returncode, 2)
        self.assertEqual(cli(REGEN, "--workflow", "00", "--territorio", "nac22").returncode, 3)
        self.assertEqual(cli(REGEN, "--workflow", "00", "--territorio", "nac43").returncode, 3)

    def test_fuera_gana_a_sin_frase(self):
        self.assertEqual(cli(NOCHE, "--workflow", "00", "--territorio", "nac22", "nac42").returncode, 2)

    def test_gestor_sin_inputs_en_la_ficha_sale_2(self):
        r = cli(REGEN, "--workflow", "gestor", "--territorio", "nac43", "--plan-seco")
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_la_00_es_de_un_territorio(self):
        r = cli(NOCHE, "--workflow", "00", "--territorio", "nac42", "nac43")
        self.assertEqual(r.returncode, 64, r.stderr)


class Caducidad(unittest.TestCase):
    def test_noche_caducada_sale_2_aunque_falte_la_frase(self):
        r = subprocess.run([sys.executable, str(GUION), str(NOCHE), "--workflow", "00", "--territorio", "nac42",
                            "--ahora", "2026-12-03T00:00"], capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("caducada", r.stderr)

    def test_regeneracion_caduca_14_dias_despues_de_la_frase(self):
        with tempfile.TemporaryDirectory() as d:
            f = con_frase(REGEN, Path(d) / REGEN.name,
                          "«Autorizo 2026-11-29_regeneracion-exacto-un-hilo, prueba.»", "2026-11-30 11:00")
            base = [sys.executable, str(GUION), str(f), "--workflow", "00", "--territorio", "nac43"]
            dentro = subprocess.run(base + ["--ahora", "2026-12-14T10:59"], capture_output=True, text=True, cwd=ROOT)
            fuera = subprocess.run(base + ["--ahora", "2026-12-14T11:01"], capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(dentro.returncode, 0, dentro.stderr)
            self.assertEqual(fuera.returncode, 2, fuera.stderr)

    def test_estado_cerrado_sale_2(self):
        with tempfile.TemporaryDirectory() as d:
            t = NOCHE.read_text(encoding="utf-8").replace("Estado: `BORRADOR`", "Estado: `PARADA`")
            f = Path(d) / NOCHE.name
            f.write_text(t, encoding="utf-8")
            self.assertEqual(cli(f, "--workflow", "00", "--territorio", "nac42").returncode, 2)


class Comando(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.noche = con_frase(NOCHE, Path(self.d.name) / NOCHE.name,
                               "«Autorizo 2026-11-29_noche-generales tal como figura en la ficha (gasto semanal 20 %).»")

    def inputs(self, salida: str) -> dict[str, str]:
        args = shlex.split(salida.replace("\\\n", " "))
        self.assertEqual(args[:5], ["gh", "api", "-X", "POST",
                                    args[4]])
        return {m.group(1): m.group(2) for a in args if (m := re.match(r"inputs\[(\w+)\]=(.*)$", a, re.S))}

    def test_00_soria_con_los_inputs_de_la_ficha(self):
        r = cli(self.noche, "--workflow", "00", "--territorio", "nac42")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("repos/jfmurciego/DiputadodeDistrito/actions/workflows/ejecucion-completa-proyecto.yml/dispatches", r.stdout)
        self.assertIn("ref=main", r.stdout)
        self.assertEqual(self.inputs(r.stdout), {
            "data_edition": "2025", "execution_mode": "Reutilizar progreso existente",
            "optimization_algorithm": "Canónico", "motor": "motor2", "publication_mode": "electoral",
            "publish_result": "false", "lanzado_por_eleccion": "false", "cadena_electoral": "false",
            "territory_id": "Congreso Soria"})

    def test_gestor_plan_seco_no_pide_frase_y_no_lanza(self):
        r = cli(NOCHE, "--workflow", "gestor", "--territorio", "nac42", "nac43", "--plan-seco")
        self.assertEqual(r.returncode, 0, r.stderr)
        i = self.inputs(r.stdout)
        self.assertEqual(i["solo_plan"], "true")
        self.assertEqual(i["territorios"], "42,43")
        self.assertEqual((i["inicio"], i["publicar"], i["ensemble"], i["mapa"], i["max_paralelo"], i["modo"]),
                         ("reutilizar progreso", "no", "ninguno", "407", "3", "gestor"))

    def test_gestor_lanzar_exige_frase(self):
        self.assertEqual(cli(NOCHE, "--workflow", "gestor", "--territorio", "nac42").returncode, 3)
        r = cli(self.noche, "--workflow", "gestor", "--territorio", "nac42")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.inputs(r.stdout)["solo_plan"], "false")

    def test_regeneracion_usa_el_modo_de_la_ficha(self):
        f = con_frase(REGEN, Path(self.d.name) / REGEN.name,
                      "«Autorizo 2026-11-29_regeneracion-exacto-un-hilo, prueba.»")
        r = cli(f, "--workflow", "00", "--territorio", "nac43")
        self.assertEqual(r.returncode, 0, r.stderr)
        i = self.inputs(r.stdout)
        self.assertEqual((i["execution_mode"], i["territory_id"], i["publish_result"]),
                         ("Generar desde fuente territorial acreditada", "Congreso Tarragona", "false"))

    def test_por_defecto_no_envia(self):
        llamadas: list = []
        rc = guion_lanzar.main([str(self.noche), "--workflow", "00", "--territorio", "nac42"],
                               enviar_fn=llamadas.append, ahora=dt.datetime(2026, 11, 30, 10, tzinfo=guion_lanzar.TZ))
        self.assertEqual((rc, llamadas), (0, []))

    def test_enviar_pasa_exactamente_lo_impreso_a_la_funcion_simulada(self):
        llamadas: list = []
        rc = guion_lanzar.main([str(self.noche), "--workflow", "00", "--territorio", "nac42", "--enviar"],
                               enviar_fn=lambda c: llamadas.append(c) or 0,
                               ahora=dt.datetime(2026, 11, 30, 10, tzinfo=guion_lanzar.TZ))
        self.assertEqual(rc, 0)
        self.assertEqual(len(llamadas), 1)
        self.assertEqual(llamadas[0][:4], ["gh", "api", "-X", "POST"])
        self.assertIn("inputs[territory_id]=Congreso Soria", llamadas[0])

    def test_enviar_sin_frase_no_envia(self):
        llamadas: list = []
        rc = guion_lanzar.main([str(NOCHE), "--workflow", "00", "--territorio", "nac42", "--enviar"],
                               enviar_fn=llamadas.append, ahora=dt.datetime(2026, 11, 30, 10, tzinfo=guion_lanzar.TZ))
        self.assertEqual((rc, llamadas), (3, []))

    def test_ficha_que_publica_sale_2(self):
        t = self.noche.read_text(encoding="utf-8").replace("- **Publica:** NO", "- **Publica:** SÍ")
        f = Path(self.d.name) / "2026-11-29_noche-generales.md"
        f.write_text(t, encoding="utf-8")
        self.assertEqual(cli(f, "--workflow", "00", "--territorio", "nac42").returncode, 2)


if __name__ == "__main__":
    unittest.main()
