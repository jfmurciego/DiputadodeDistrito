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
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "guion_lanzar"
GUION = ROOT / "herramientas" / "guion_lanzar.py"
NOCHE = FIX / "2026-11-29_noche-generales.md"
REGEN = FIX / "2026-11-29_regeneracion-exacto-un-hilo.md"
REGEN_P00 = FIX / "v2" / "2026-11-29_regeneracion-exacto-un-hilo.md"  # T-591a-3a: copia de la ficha 2.0.1 (lanza «P00 Campaña»)
SHA_REGEN_P00 = "5497676fa670cbb95909d9882a9ed4eec356eecd48af6e2e81ce0d5e86d918b5"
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
        # T-591a-2: el Gestor retirado se rechaza antes de leer la ficha (64), aunque la ficha no lo nombre.
        r = cli(REGEN, "--workflow", "gestor", "--territorio", "nac43")
        self.assertEqual(r.returncode, 64, r.stderr)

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

    # T-591a-2: el Gestor se retira; estos dos casos (plan en seco y lanzar) exigen ahora que se rechace con salida 64
    # (uso) y el motivo, con o sin frase y con o sin `--plan-seco` (que ya no existe). El modo P00 llega con T-591a-3.
    def test_gestor_plan_seco_no_pide_frase_y_no_lanza(self):
        r = cli(NOCHE, "--workflow", "gestor", "--territorio", "nac42", "nac43")
        self.assertEqual(r.returncode, 64, r.stderr)
        self.assertIn("se retiró en T-591a-2", r.stderr)
        self.assertEqual(r.stdout, "")
        self.assertEqual(cli(NOCHE, "--workflow", "gestor", "--territorio", "nac42", "--plan-seco").returncode, 64)

    def test_gestor_lanzar_exige_frase(self):
        self.assertEqual(cli(NOCHE, "--workflow", "gestor", "--territorio", "nac42").returncode, 64)
        r = cli(self.noche, "--workflow", "gestor", "--territorio", "nac42")  # con frase, también
        self.assertEqual(r.returncode, 64, r.stderr)
        self.assertEqual(r.stdout, "")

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


class Revision1097(unittest.TestCase):
    """Fallos que halló el revisor en la #1097."""

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.dir = Path(self.d.name)

    def regen(self, frase: str) -> Path:
        return con_frase(REGEN, self.dir / REGEN.name, frase)

    def test_1_ahora_con_enviar_sale_64_y_no_envia(self):
        f = con_frase(NOCHE, self.dir / NOCHE.name, "«Autorizo 2026-11-29_noche-generales (gasto semanal 20 %).»")
        llamadas: list = []
        with self.assertRaises(SystemExit) as cm:  # en proceso y con envío simulado: ningún test llega a `gh`
            guion_lanzar.main([str(f), "--workflow", "00", "--territorio", "nac42", "--enviar", "--ahora", ANTES],
                              enviar_fn=llamadas.append)
        self.assertEqual((cm.exception.code, llamadas), (64, []))

    def test_2_la_frase_debe_nombrar_la_fase(self):
        f = self.regen("«Autorizo 2026-11-29_regeneracion-exacto-un-hilo.»")
        r = cli(f, "--workflow", "00", "--territorio", "nac43")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(r.stdout, "")

    def test_2_la_frase_acota_el_alcance_a_su_fase(self):
        prueba = self.regen("«Autorizo 2026-11-29_regeneracion-exacto-un-hilo, prueba.»")
        self.assertEqual(cli(prueba, "--workflow", "00", "--territorio", "nac43").returncode, 0)
        self.assertEqual(cli(prueba, "--workflow", "00", "--territorio", "nac26").returncode, 2)  # ola 1
        self.assertEqual(cli(prueba, "--workflow", "00", "--territorio", "nac22").returncode, 2)  # ola 2
        ola2 = self.regen("«Autorizo 2026-11-29_regeneracion-exacto-un-hilo, ola 2.»")
        self.assertEqual(cli(ola2, "--workflow", "00", "--territorio", "nac22").returncode, 0)
        self.assertEqual(cli(ola2, "--workflow", "00", "--territorio", "nac43").returncode, 2)
        ola3 = self.regen("«Autorizo 2026-11-29_regeneracion-exacto-un-hilo, ola 3.»")
        self.assertEqual(cli(ola3, "--workflow", "00", "--territorio", "nac05").returncode, 0)  # del resto
        self.assertEqual(cli(ola3, "--workflow", "00", "--territorio", "nac26").returncode, 2)
        self.assertEqual(cli(ola3, "--workflow", "00", "--territorio", "nac48").returncode, 2)  # FUERA

    def test_2_ola_1_no_se_confunde_con_ola_10_ni_acepta_nac12(self):
        ola1 = self.regen("«Autorizo 2026-11-29_regeneracion-exacto-un-hilo, ola 1.»")
        self.assertEqual(cli(ola1, "--workflow", "00", "--territorio", "nac26").returncode, 0)
        self.assertEqual(cli(ola1, "--workflow", "00", "--territorio", "nac12").returncode, 2)  # FUERA en la ola 1

    def test_3_solo_los_estados_vigentes_valen(self):
        for estado in ("COMPLETADA", "PARADA", "CADUCADA", "ARCHIVADA"):
            f = self.dir / NOCHE.name
            f.write_text(NOCHE.read_text(encoding="utf-8").replace("Estado: `BORRADOR`", f"Estado: `{estado}`"), encoding="utf-8")
            self.assertEqual(cli(f, "--workflow", "00", "--territorio", "nac42").returncode, 2, estado)
        f = self.dir / NOCHE.name
        f.write_text(NOCHE.read_text(encoding="utf-8").replace("Estado: `BORRADOR`", "Estado: borrador"), encoding="utf-8")
        self.assertEqual(cli(f, "--workflow", "00", "--territorio", "nac42").returncode, 2)  # sin «Estado: `…`»
        f.write_text(NOCHE.read_text(encoding="utf-8").replace("Estado: `BORRADOR`", "Estado: `EN_CURSO`"), encoding="utf-8")
        self.assertEqual(cli(f, "--workflow", "00", "--territorio", "nac42").returncode, 3)  # vigente, sin frase

    def test_4_las_cadenas_van_en_false_salvo_peticion_explicita(self):
        f = con_frase(NOCHE, self.dir / NOCHE.name, "«Autorizo 2026-11-29_noche-generales (gasto semanal 20 %).»")
        r = cli(f, "--workflow", "00", "--territorio", "nac42")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("inputs[cadena_electoral]=false", r.stdout)
        # la regeneración no los menciona: salen en false igualmente
        g = self.regen("«Autorizo 2026-11-29_regeneracion-exacto-un-hilo, prueba.»")
        out = cli(g, "--workflow", "00", "--territorio", "nac43").stdout
        self.assertIn("inputs[cadena_electoral]=false", out)
        self.assertIn("inputs[lanzado_por_eleccion]=false", out)

    def test_4_validar_inputs_rechaza_booleano_malo_cadena_en_true_y_required_ausente(self):
        v = guion_lanzar.validar_inputs
        base = {"territory_id": "Congreso Soria", "publish_result": "false", "cadena_electoral": "false",
                "lanzado_por_eleccion": "false"}
        v("ejecucion-completa-proyecto.yml", base)
        with self.assertRaises(guion_lanzar.Salida):
            v("ejecucion-completa-proyecto.yml", base | {"publish_result": "no"})
        with self.assertRaises(guion_lanzar.Salida):
            v("ejecucion-completa-proyecto.yml", base | {"cadena_electoral": "true"})
        with self.assertRaises(guion_lanzar.Salida):
            v("ejecucion-completa-proyecto.yml", base | {"lanzado_por_eleccion": "true"})
        v("ejecucion-completa-proyecto.yml", base | {"cadena_electoral": "true"}, frozenset({"cadena_electoral"}))
        sin_territorio = {k: x for k, x in base.items() if k != "territory_id"}
        v("ejecucion-completa-proyecto.yml", sin_territorio)  # tiene valor por defecto: vale
        # un input obligatorio sin valor por defecto debe venir (formulario simulado: ninguno de los reales lo carece)
        falso = {"territory_id": {"required": True, "type": "string"}, "publish_result": {"type": "boolean", "default": False}}
        with mock.patch.object(guion_lanzar, "_esquema", return_value=falso):
            with self.assertRaises(guion_lanzar.Salida):
                v("x.yml", {"publish_result": "false"})
            v("x.yml", {"publish_result": "false", "territory_id": "Congreso Soria"})



class P00(unittest.TestCase):
    """T-591a-3a: «P00 Campaña» (`p00-campana.yml`). Valores esperados: los de la ficha 2.0.1 («Qué se lanza»:
    `eleccion=vigente`, `inicio=Generar desde fuente territorial acreditada`, `modo=comprobar y lanzar`, `publicar=no`)
    traducidos a las opciones del botón de p00-campana.yml."""

    def setUp(self):
        import hashlib
        self.assertEqual(hashlib.sha256(REGEN_P00.read_bytes()).hexdigest(), SHA_REGEN_P00, "fixture alterada")
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)

    def inputs(self, salida: str) -> dict[str, str]:
        return dict(re.findall(r"inputs\[(\w+)\]=([^'\n]*)", salida))

    def test_plan_seco_no_pide_frase_y_solo_comprueba(self):
        r = cli(REGEN_P00, "--workflow", "p00", "--territorio", "nac43", "--plan-seco")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("actions/workflows/p00-campana.yml/dispatches", r.stdout)
        self.assertEqual(self.inputs(r.stdout), {"eleccion": "legislatura vigente",
                                                 "inicio": "Regenerar desde la fuente acreditada",
                                                 "modo": "Solo comprobar", "territorios": "nac43", "publicar": "no"})

    def test_lanzar_exige_frase(self):
        self.assertEqual(cli(REGEN_P00, "--workflow", "p00", "--territorio", "nac43").returncode, 3)
        f = con_frase(REGEN_P00, Path(self.d.name) / REGEN_P00.name,
                      "«Autorizo 2026-11-29_regeneracion-exacto-un-hilo, prueba.»", "2026-11-30 11:00")
        r = cli(f, "--workflow", "p00", "--territorio", "nac43")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.inputs(r.stdout)["modo"], "Comprobar y lanzar")

    def test_fuera_del_alcance_sale_2(self):
        self.assertEqual(cli(REGEN_P00, "--workflow", "p00", "--territorio", "nac12", "--plan-seco").returncode, 2)  # FUERA de la ficha

    def test_ficha_sin_p00_sale_2(self):
        r = cli(NOCHE, "--workflow", "p00", "--territorio", "nac42", "--plan-seco")  # la noche solo nombra la 00 y el Gestor
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("no lanza «P00 Campaña»", r.stderr)

    def test_plan_seco_solo_con_p00(self):
        self.assertEqual(cli(REGEN, "--workflow", "00", "--territorio", "nac43", "--plan-seco").returncode, 64)

    def test_valor_desconocido_falla_cerrado(self):
        t = REGEN_P00.read_text(encoding="utf-8").replace("`inicio=Generar desde fuente territorial acreditada`",
                                                         "`inicio=Lo que sea`")
        f = Path(self.d.name) / REGEN_P00.name
        f.write_text(t, encoding="utf-8")
        r = cli(f, "--workflow", "p00", "--territorio", "nac43", "--plan-seco")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("no es una opción de p00-campana.yml", r.stderr)

    def test_publicar_si_sale_2(self):
        t = REGEN_P00.read_text(encoding="utf-8").replace("`publicar=no`", "`publicar=sí`")
        f = Path(self.d.name) / REGEN_P00.name
        f.write_text(t, encoding="utf-8")
        self.assertEqual(cli(f, "--workflow", "p00", "--territorio", "nac43", "--plan-seco").returncode, 2)


class P00Gemelos(unittest.TestCase):
    """T-591a-3a: cada caso de `--workflow 00` que la 3c retira con la 00, repetido contra «P00 Campaña» sobre la ficha
    2.0.1 (REGEN_P00). Las fases y el FUERA son los de esa ficha; la noche no lanza la P00 (ver P00.test_ficha_sin_p00)."""

    FRASE = "«Autorizo 2026-11-29_regeneracion-exacto-un-hilo, prueba.»"

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.dir = Path(self.d.name)

    def regen(self, frase: str, hora: str = "2026-11-30 11:00") -> Path:
        return con_frase(REGEN_P00, self.dir / REGEN_P00.name, frase, hora)

    def con_estado(self, estado: str) -> Path:
        f = self.dir / REGEN_P00.name
        f.write_text(REGEN_P00.read_text(encoding="utf-8").replace("Estado: `BORRADOR`", estado), encoding="utf-8")
        return f

    def p00(self, ficha: Path, *territorios: str) -> subprocess.CompletedProcess:
        return cli(ficha, "--workflow", "p00", "--territorio", *territorios)

    # SinFrase
    def test_sin_frase_sale_3_y_no_imprime(self):
        r = self.p00(REGEN_P00, "nac43")
        self.assertEqual((r.returncode, r.stdout), (3, ""), r.stderr)

    def test_frase_que_no_nombra_la_ficha_sale_3(self):
        self.assertEqual(self.p00(self.regen("«Adelante.»"), "nac43").returncode, 3)

    # Alcance
    def test_nac12_y_nac48_fuera_nac22_dentro(self):
        self.assertEqual(self.p00(REGEN_P00, "nac12").returncode, 2)
        self.assertEqual(self.p00(REGEN_P00, "nac48").returncode, 2)
        self.assertEqual(self.p00(REGEN_P00, "nac22").returncode, 3)
        self.assertEqual(self.p00(REGEN_P00, "nac43").returncode, 3)

    # Caducidad y estado
    def test_caduca_14_dias_despues_de_la_frase(self):
        base = [sys.executable, str(GUION), str(self.regen(self.FRASE)), "--workflow", "p00", "--territorio", "nac43"]
        dentro = subprocess.run(base + ["--ahora", "2026-12-14T10:59"], capture_output=True, text=True, cwd=ROOT)
        fuera = subprocess.run(base + ["--ahora", "2026-12-14T11:01"], capture_output=True, text=True, cwd=ROOT)
        self.assertEqual((dentro.returncode, fuera.returncode), (0, 2), dentro.stderr + fuera.stderr)

    def test_solo_los_estados_vigentes_valen(self):
        for estado in ("COMPLETADA", "PARADA", "CADUCADA", "ARCHIVADA"):
            self.assertEqual(self.p00(self.con_estado(f"Estado: `{estado}`"), "nac43").returncode, 2, estado)
        self.assertEqual(self.p00(self.con_estado("Estado: borrador"), "nac43").returncode, 2)
        self.assertEqual(self.p00(self.con_estado("Estado: `EN_CURSO`"), "nac43").returncode, 3)

    # Comando y envío
    def test_comando_con_los_inputs_de_la_ficha(self):
        r = self.p00(self.regen(self.FRASE), "nac43")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("repos/jfmurciego/DiputadodeDistrito/actions/workflows/p00-campana.yml/dispatches", r.stdout)
        self.assertIn("ref=main", r.stdout)
        i = Comando.inputs(self, r.stdout)
        self.assertEqual(i, {"eleccion": "legislatura vigente", "inicio": "Regenerar desde la fuente acreditada",
                             "modo": "Comprobar y lanzar", "territorios": "nac43", "publicar": "no"})
        self.assertNotIn("cadena_electoral", i)  # la P00 no tiene cadenas que poner en false
        self.assertNotIn("lanzado_por_eleccion", i)

    def test_por_defecto_no_envia_y_enviar_pasa_lo_impreso(self):
        f, ahora = self.regen(self.FRASE), dt.datetime(2026, 12, 1, 10, tzinfo=guion_lanzar.TZ)
        llamadas: list = []
        self.assertEqual(guion_lanzar.main([str(f), "--workflow", "p00", "--territorio", "nac43"],
                                           enviar_fn=llamadas.append, ahora=ahora), 0)
        self.assertEqual(llamadas, [])
        rc = guion_lanzar.main([str(f), "--workflow", "p00", "--territorio", "nac43", "--enviar"],
                               enviar_fn=lambda c: llamadas.append(c) or 0, ahora=ahora)
        self.assertEqual((rc, len(llamadas)), (0, 1))
        self.assertEqual(llamadas[0][:4], ["gh", "api", "-X", "POST"])
        self.assertIn("inputs[territorios]=nac43", llamadas[0])

    def test_enviar_sin_frase_no_envia(self):
        llamadas: list = []
        rc = guion_lanzar.main([str(REGEN_P00), "--workflow", "p00", "--territorio", "nac43", "--enviar"],
                               enviar_fn=llamadas.append, ahora=dt.datetime(2026, 12, 1, 10, tzinfo=guion_lanzar.TZ))
        self.assertEqual((rc, llamadas), (3, []))

    def test_ficha_que_publica_sale_2(self):
        f = self.regen(self.FRASE)
        t = f.read_text(encoding="utf-8")
        self.assertIn("- **Publica:** NO", t)
        f.write_text(t.replace("- **Publica:** NO", "- **Publica:** SÍ"), encoding="utf-8")
        self.assertEqual(self.p00(f, "nac43").returncode, 2)

    # Fases (Revision1097)
    def test_la_frase_debe_nombrar_la_fase(self):
        r = self.p00(self.regen("«Autorizo 2026-11-29_regeneracion-exacto-un-hilo.»"), "nac43")
        self.assertEqual((r.returncode, r.stdout), (3, ""), r.stderr)

    def test_la_frase_acota_el_alcance_a_su_fase(self):
        prueba = self.regen(self.FRASE)
        self.assertEqual([self.p00(prueba, t).returncode for t in ("nac43", "nac26", "nac22")], [0, 2, 2])
        ola2 = self.regen("«Autorizo 2026-11-29_regeneracion-exacto-un-hilo, ola 2.»")
        self.assertEqual([self.p00(ola2, t).returncode for t in ("nac22", "nac43")], [0, 2])
        ola3 = self.regen("«Autorizo 2026-11-29_regeneracion-exacto-un-hilo, ola 3.»")
        self.assertEqual([self.p00(ola3, t).returncode for t in ("nac05", "nac26", "nac48")], [0, 2, 2])
        ola1 = self.regen("«Autorizo 2026-11-29_regeneracion-exacto-un-hilo, ola 1.»")
        self.assertEqual([self.p00(ola1, t).returncode for t in ("nac26", "nac12")], [0, 2])

    def test_validar_inputs_de_la_p00(self):
        v = guion_lanzar.validar_inputs
        base = {"territorios": "nac43", "eleccion": "legislatura vigente", "inicio": "Regenerar desde la fuente acreditada",
                "modo": "Solo comprobar", "publicar": "no"}
        v("p00-campana.yml", base)
        for k, malo in (("modo", "lanzar"), ("eleccion", "vigente"), ("publicar", "false"), ("inicio", "Reutilizar")):
            with self.assertRaises(guion_lanzar.Salida, msg=k):
                v("p00-campana.yml", base | {k: malo})
        with self.assertRaises(guion_lanzar.Salida):  # `territorios` es obligatorio y no tiene valor por defecto
            v("p00-campana.yml", {k: x for k, x in base.items() if k != "territorios"})
        with self.assertRaises(guion_lanzar.Salida):
            v("p00-campana.yml", base | {"cadena_electoral": "false"})  # no es un input de la P00

if __name__ == "__main__":
    unittest.main()
