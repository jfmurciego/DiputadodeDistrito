#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del fallo cerrado de las siglas sin casar / sin homologar (M-A5-06, auditoría 18-12-2026, H-A5-06)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: una sigla sin regla ya no degrada resultados en silencio: `doble_vuelta.generar` falla por encima de `--max-sin-casar-pct`
  (0,5 % por defecto, el tope de la P75, que la aparta como COBERTURA_BAJA) y `reagregacion_historico` sale con código ≠ 0 si queda
  alguna sigla sin homologar. Valores esperados escritos a mano; la medición de «ningún territorio versionado supera el 0,5 %» se
  hace aquí con los datos de git (autonómicas vigentes y 52 provincias de 2023-07), no con el código bajo prueba.
"""
import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import doble_vuelta as dv  # noqa: E402
import doble_vuelta_cobertura as cob  # noqa: E402
import p75_doble_vuelta_r2 as p75  # noqa: E402
import test_t418_p75 as t418  # noqa: E402  (módulo, no clases: solo sus fixtures de P75 con R2 simulado)

try:
    import reagregacion_historico as rh
except ImportError:  # pragma: no cover
    rh = None

BLOQUES_REAL = ROOT / "motor/configuracion/bloques_partidos_2026-11-25.csv"
ALIAS_REAL = ROOT / "motor/configuracion/alias_partidos_generales.csv"
BLOQUES = "eleccion,siglas,denominacion,bloque_propuesto,motivo\n2023-07,PP,PP,Derecha nacional,x\n2023-07,PSOE,PSOE,Izquierdas,x\n"


def votos_csv(d: Path, filas: dict) -> Path:
    p = d / "v.csv"
    p.write_text("district_id,party,votes\n" + "".join(f"1,{k},{v}\n" for k, v in filas.items()), encoding="utf-8")
    return p


class DobleVueltaFalloCerrado(unittest.TestCase):
    def test_sigla_inventada_con_el_30_por_ciento_falla_y_no_escribe_nada(self):
        # el caso de la auditoría (t_homolog.py): antes solo avisaba y esos votos se abstenían en la segunda vuelta
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            v = votos_csv(d, {"PP": 30, "PSOE": 28, "VOX": 7, "SUMAR": 5, "PARTIDO-INVENTADO-ZZ": 30})
            with self.assertRaises(dv.SinCasarExcedido) as cm:
                dv.generar(v, BLOQUES_REAL, "2023-07", d / "s.csv", d / "m.json", None, ALIAS_REAL)
            self.assertIn("1 partidos con 30 votos (30.00 %)", str(cm.exception))
            self.assertIn("PARTIDO-INVENTADO-ZZ=30", str(cm.exception))
            self.assertIsInstance(cm.exception, ValueError)
            self.assertEqual(sorted(p.name for p in d.iterdir()), ["v.csv"])  # ni salida ni manifiesto

    def test_el_tope_exacto_pasa_y_un_voto_mas_falla(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "b.csv").write_text(BLOQUES, encoding="utf-8")
            ok = votos_csv(d, {"PP": 9000, "PSOE": 950, "ZZ": 50})  # 50 de 10 000 = 0,5 % exacto: no lo supera
            err = io.StringIO()
            with redirect_stderr(err):
                dv.generar(ok, d / "b.csv", "2023-07", d / "s.csv")
            self.assertIn("1 partidos con 50 votos (0.50 %)", err.getvalue())
            self.assertTrue((d / "s.csv").is_file())
            (d / "s.csv").unlink()
            mal = votos_csv(d, {"PP": 9000, "PSOE": 949, "ZZ": 51})  # 51 de 10 000 = 0,51 %
            with self.assertRaisesRegex(dv.SinCasarExcedido, r"0\.51 %.*0\.5 %"):
                dv.generar(mal, d / "b.csv", "2023-07", d / "s.csv")
            self.assertFalse((d / "s.csv").exists())
            dv.generar(mal, d / "b.csv", "2023-07", d / "s.csv", max_sin_casar_pct=0.6)  # el tope se puede ajustar de forma explícita
            self.assertTrue((d / "s.csv").is_file())
            with self.assertRaises(ValueError):
                dv.generar(ok, d / "b.csv", "2023-07", d / "s.csv", max_sin_casar_pct=-1)

    def test_sin_votos_sin_casar_no_hay_aviso_ni_fallo(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "b.csv").write_text(BLOQUES, encoding="utf-8")
            err = io.StringIO()
            with redirect_stderr(err):
                dv.generar(votos_csv(d, {"PP": 60, "PSOE": 40}), d / "b.csv", "2023-07", d / "s.csv")
            self.assertEqual(err.getvalue(), "")

    def test_la_cli_sale_con_1_y_error_y_acepta_el_tope(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "b.csv").write_text(BLOQUES, encoding="utf-8")
            v = votos_csv(d, {"PP": 60, "PSOE": 30, "ZZ": 10})
            base = [sys.executable, str(ROOT / "motor/herramientas/doble_vuelta.py"), "--votos", str(v), "--bloques", str(d / "b.csv"),
                    "--eleccion", "2023-07", "--salida", str(d / "s.csv")]
            r = subprocess.run(base, capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("::error title=DOBLE_VUELTA_SIN_CASAR::1 partidos con 10 votos (10.00 %)", r.stderr)
            self.assertFalse((d / "s.csv").exists())
            r = subprocess.run(base + ["--max-sin-casar-pct", "10"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("::warning title=DOBLE_VUELTA_SIN_CASAR", r.stderr)
            self.assertTrue((d / "s.csv").is_file())

    def test_el_tope_por_defecto_es_0_5_y_el_de_la_p75_es_el_mismo(self):
        self.assertEqual(dv.MAX_SIN_CASAR_PCT_DEFECTO, 0.5)
        self.assertEqual(p75.UMBRAL_SIN_CASAR, 0.5)


class P75ApartaPorEncimaDelTope(unittest.TestCase):
    def test_un_1_por_ciento_sin_casar_es_cobertura_baja_y_no_error(self):
        # ZZZ: 2 votos de 202 = 0,9901 % (antes, con el 5 %, pasaba como OK; ahora se aparta con sus cifras, sin subir nada)
        base = t418.P75("test_exito_con_valores_a_mano")
        inf, zips = base.correr({t418.RUN: t418.paquete(votos=t418.VOTOS + "1,ZZZ,2,\n")})
        f = inf["territorios"][0]
        self.assertEqual((f["estado"], f["sin_casar_pct"], f["votos_total"]), ("COBERTURA_BAJA", 0.9901, 202))
        self.assertEqual(zips, {})
        self.assertIn("COBERTURA_BAJA", p75.APARTADAS)  # apartada (clase no fallo): el resto de territorios sigue

    def test_un_0_5_por_ciento_exacto_sigue_siendo_ok(self):
        base = t418.P75("test_exito_con_valores_a_mano")
        # 199 votos casados + 1 sin casar = 1/200 = 0,5 % exacto
        votos = t418.VOTOS.replace("1,XX,5,\n", "1,XX,4,\n1,ZZZ,1,\n")
        inf, zips = base.correr({t418.RUN: t418.paquete(votos=votos)})
        f = inf["territorios"][0]
        self.assertEqual((f["estado"], f["sin_casar_pct"]), ("OK", 0.5))
        self.assertEqual(len(zips), 1)


@unittest.skipIf(rh is None, "falta shapely")
class ReagregacionFalloCerradoDeSiglas(unittest.TestCase):
    def test_sigla_inventada_sale_con_2_y_la_anota(self):
        # el caso de la auditoría: antes `ganador_homologado` devolvía ganador y el proceso salía con 0
        hom = {("201111", "28", "PP-EU"): "PP", ("201111", "28", "PP"): "PP"}
        sin = set()
        g = rh.ganador_homologado({"PP": 30, "PP-EU": 10, "PARTIDO-INVENTADO-ZZ": 35}, hom, "201111", "28", sin)
        self.assertEqual(g, "PP")  # 30 + 10 = 40 > 35: devuelve ganador, la sigla queda anotada
        self.assertEqual(sin, {("201111", "28", "PARTIDO-INVENTADO-ZZ")})
        with tempfile.TemporaryDirectory() as t:
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(rh.cerrar(Path(t), True, sin), 2)
            self.assertEqual(json.loads((Path(t) / "siglas_sin_homologar.json").read_text(encoding="utf-8")),
                             [["201111", "28", "PARTIDO-INVENTADO-ZZ"]])
            self.assertIn("::error title=SIGLAS_SIN_HOMOLOGAR::1 siglas sin regla", err.getvalue())
            self.assertIn("201111/28/PARTIDO-INVENTADO-ZZ", err.getvalue())

    def test_sin_siglas_sin_homologar_y_cuadre_correcto_sale_con_0(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(rh.cerrar(Path(t), True, set()), 0)
            self.assertFalse((Path(t) / "siglas_sin_homologar.json").exists())

    def test_el_cuadre_roto_prevalece_con_1(self):
        with tempfile.TemporaryDirectory() as t:
            with redirect_stderr(io.StringIO()):
                self.assertEqual(rh.cerrar(Path(t), False, {("201111", "28", "ZZ")}), 1)
            self.assertEqual(rh.cerrar(Path(t), False, set()), 1)

    def test_la_homologacion_versionada_cubre_todas_las_siglas_de_la_reagregacion_publicada(self):
        # medido en git: 3 501 pares (elección, provincia, sigla) de los 52 territorios × 6 elecciones; ninguno sin fila de homologación,
        # así que el fallo cerrado no rompe ninguna reagregación actual (solo una sigla nueva sin regla)
        hom = {(r["eleccion"], r["provincia"], r["sigla_fuente"]) for r in csv.DictReader(
            open(ROOT / "datos/homologacion_siglas/homologacion_siglas_generales.csv", encoding="utf-8", newline=""))}
        man = json.loads((ROOT / "datos/resultados/historico/MANIFEST.json").read_text(encoding="utf-8"))["territorios"]
        pares, faltan = 0, []
        for t, e in sorted(man.items()):
            for clave in ("201111", "201512", "201606", "201904", "201911", "202307"):
                ruta = ROOT / f"datos/resultados/historico/{clave}/{t}_partidos.csv"
                if not ruta.is_file():
                    continue
                with open(ruta, encoding="utf-8", newline="") as f:
                    for sigla in {r["partido"] for r in csv.DictReader(f)}:
                        pares += 1
                        if (clave, e["provincia"], sigla) not in hom:
                            faltan.append((clave, e["provincia"], sigla))
        self.assertEqual(len(man), 52)
        self.assertEqual(pares, 3501)
        self.assertEqual(faltan, [])


class MedicionConDatosVersionados(unittest.TestCase):
    """Justifica bajar el tope de la P75 del 5 % al 0,5 %: ningún territorio con votos en git lo supera (hoy, 0 % sin casar)."""

    def test_ningun_territorio_versionado_supera_el_tope(self):
        # foto: 2026-12-18 territorios con votos versionados al medir (52 nac y 18 aut, cobertura 0 % sin casar); si entra uno nuevo (p. ej. aut11), el conteo se actualiza a propósito
        medidos = {}
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            with open(ROOT / "motor/configuracion/calendario_autonomicas.csv", encoding="utf-8", newline="") as f:
                vigentes = [(r["comunidad"], r["mes"]) for r in csv.DictReader(f) if r.get("vigente") == "si"]
            for aut, mes in vigentes:
                src = ROOT / "datos/resultados/doble_vuelta_autonomicas" / aut / mes.replace("-", "") / f"{aut}_partidos.csv"
                if not src.is_file():
                    continue  # aut11 (D-183) y los que aún no tienen votos versionados
                dst = d / f"{aut}.csv"
                with open(src, encoding="utf-8", newline="") as fi, open(dst, "w", encoding="utf-8", newline="") as fo:
                    w = csv.writer(fo, lineterminator="\n")
                    w.writerow(["district_id", "party", "votes"])
                    w.writerows([r["distrito"], r["partido"], r["votos"]] for r in csv.DictReader(fi))
                c = p75._cobertura_aut(str(dst), str(ROOT / "motor/configuracion/bloques_partidos_autonomicas_2026-11-25.csv"), mes,
                                       str(ROOT / "motor/configuracion/alias_partidos_autonomicas.csv"), aut)
                medidos[aut] = c["pct_sin_casar"]
            por_nac: dict = {}
            with open(ROOT / "archivo/docs/ESTUDIOS/T476/votos/votos_partido_distrito.csv", encoding="utf-8", newline="") as f:
                for r in csv.DictReader(f):
                    if r["eleccion"] == "202307":
                        por_nac.setdefault(r["territorio"], []).append((r["distrito"], r["partido"], r["votos"]))
            for nac, filas in por_nac.items():
                dst = d / f"{nac}.csv"
                with open(dst, "w", encoding="utf-8", newline="") as fo:
                    w = csv.writer(fo, lineterminator="\n")
                    w.writerow(["district_id", "party", "votes"])
                    w.writerows(filas)
                medidos[nac] = cob.cobertura(dst, BLOQUES_REAL, "2023-07", ALIAS_REAL)["pct_sin_casar"]
        self.assertEqual(len([k for k in medidos if k.startswith("nac")]), 52)
        self.assertEqual(len([k for k in medidos if k.startswith("aut")]), 18)
        self.assertEqual({k: v for k, v in medidos.items() if v > dv.MAX_SIN_CASAR_PCT_DEFECTO}, {})
        self.assertEqual(max(medidos.values()), 0.0)


if __name__ == "__main__":
    unittest.main()
