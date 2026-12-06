#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-747a: `reagregar_votos_aut` regenera los votos de una autonómica sobre el run vigente con fuentes de R2 (simuladas) y falla cerrado.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-06 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)

R2 y la reagregación se simulan (funciones inyectadas): no hay red, ni llaves, ni INE. Controles negativos: cuadre no válido, run distinto del pedido,
fuente ausente en R2, siglas sin homologar y comunidad oficial sin vía; en todos el destino queda intacto. Los años de seccionado de aut02, aut07 y aut12
se contrastan con los de sus MANIFEST vigentes (historicos: 2024).
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "herramientas"))
import reagregar_votos_aut as rv  # noqa: E402

CAL = ("comunidad,cod_ine,mes,en_alcance,vigente\naut02,02,2026-02,si,si\naut07,07,2026-03,si,si\naut09,09,2024-04,si,si\n")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name) / "raiz"
        (self.raiz / "configuracion").mkdir(parents=True)
        (self.raiz / "configuracion/calendario_autonomicas.csv").write_text(CAL, encoding="utf-8")
        (self.raiz / "fuentes/observatorio_autonomicas").mkdir(parents=True)
        (self.raiz / "fuentes/observatorio_autonomicas/index.json").write_text(json.dumps({"sekzioak": {"02-202602": 2024, "07-202603": 2024, "09-202404": 2024}}), encoding="utf-8")
        self.dest = self.raiz / rv.SALIDA / "aut02" / "202602"
        self.dest.mkdir(parents=True)
        (self.dest / "MANIFEST.json").write_text(json.dumps({"run_m08": "1", "procedencia": "secundaria", "cuadre": {"ok": True}}), encoding="utf-8")
        self.dest7 = self.raiz / rv.SALIDA / "aut07" / "202603"
        self.dest7.mkdir(parents=True)
        (self.dest7 / "MANIFEST.json").write_text(json.dumps({"run_m08": "1", "procedencia": "secundaria", "cuadre": {"ok": True}}), encoding="utf-8")
        (self.dest / "viejo.csv").write_text("viejo\n", encoding="utf-8")
        self.bajadas, self.ordenes = [], []
        self.trabajo = Path(self.tmp.name) / "tr"

    def bajar(self, nombre, destino):
        self.bajadas.append(nombre)
        return 0

    def correr_con(self, run="2", ok=True, siglas=False, aut="aut02", mes="202602"):
        def correr(cmd):
            self.ordenes.append(cmd)
            salida = Path(cmd[cmd.index("--salida") + 1])
            d = salida / aut / mes
            d.mkdir(parents=True)
            (d / "MANIFEST.json").write_text(json.dumps({"run_m08": run, "procedencia": "secundaria", "cuadre": {"ok": ok}}), encoding="utf-8")
            (d / f"{aut}_partidos.csv").write_text("nuevo\n", encoding="utf-8")
            if siglas:
                (salida / "siglas_sin_homologar.json").write_text("[]", encoding="utf-8")
            return 0 if ok else 1
        return correr

    def intacto(self):
        self.assertEqual(json.loads((self.dest / "MANIFEST.json").read_text())["run_m08"], "1")
        self.assertFalse((self.dest / "aut02_partidos.csv").exists())
        self.assertTrue((self.dest / "viejo.csv").exists())


class Regenerar(Base):
    def test_regenera_baja_de_r2_y_copia_solo_si_cuadra(self):
        r = rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con())
        self.assertEqual(r, {"aut": "aut02", "run": "2", "eleccion": "202602", "procedencia": "secundaria"})
        self.assertEqual(sorted(self.bajadas), ["65034.csv.zip", "seccionado_2024.zip", "seccionado_2025.zip"])
        self.assertIn("--mapa-vigente", self.ordenes[0])
        self.assertEqual(json.loads((self.dest / "MANIFEST.json").read_text())["run_m08"], "2")
        self.assertEqual((self.dest / "aut02_partidos.csv").read_text(), "nuevo\n")
        self.assertFalse((self.dest / "viejo.csv").exists(), "un fichero del destino anterior no sobrevive")
        self.assertEqual(sorted(p.name for p in (self.raiz / rv.SALIDA).iterdir()), ["aut02", "aut07"], "sin directorios de paso")

    def test_cuadre_no_valido_no_copia_nada(self):
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(ok=False))
        self.assertIn("CUADRE_NO_OK", str(e.exception))
        self.intacto()

    def test_run_distinto_del_pedido_no_copia_nada(self):
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(run="9"))
        self.assertIn("RUN_NO_ES_EL_VIGENTE", str(e.exception))
        self.intacto()

    def test_fuente_ausente_en_r2_no_ejecuta_nada(self):
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, lambda n, d: 3, self.correr_con())
        self.assertIn("FUENTE_R2", str(e.exception))
        self.assertEqual(self.ordenes, [])
        self.intacto()

    def test_siglas_sin_homologar_no_copia_nada(self):
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(siglas=True))
        self.assertIn("SIGLAS_SIN_HOMOLOGAR", str(e.exception))
        self.intacto()

    def test_comunidad_oficial_sin_via_se_rechaza(self):
        d = self.raiz / rv.SALIDA / "aut09" / "202404"
        d.mkdir(parents=True)
        (d / "MANIFEST.json").write_text(json.dumps({"procedencia": "oficial"}), encoding="utf-8")
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut09", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(aut="aut09"))
        self.assertIn("VIA_NO_SOPORTADA", str(e.exception))
        self.assertEqual(self.bajadas, [])

    def test_aut12_usa_el_adaptador_oficial_sin_mapa_vigente(self):
        d = self.raiz / rv.SALIDA / "aut12" / "202402"
        d.mkdir(parents=True)
        (d / "MANIFEST.json").write_text(json.dumps({"procedencia": "oficial"}), encoding="utf-8")
        (self.raiz / "configuracion/calendario_autonomicas.csv").write_text(CAL + "aut12,12,2024-02,si,si\n", encoding="utf-8")
        (self.raiz / "fuentes/observatorio_autonomicas/index.json").write_text(json.dumps({"sekzioak": {"12-202402": 2024}}), encoding="utf-8")

        def correr(cmd):
            self.ordenes.append(cmd)
            s = Path(cmd[cmd.index("--salida") + 1]) / "aut12" / "202402"
            s.mkdir(parents=True)
            (s / "MANIFEST.json").write_text(json.dumps({"run_m08": "2", "procedencia": "oficial", "cuadre": {"ok": True}}), encoding="utf-8")
            return 0
        rv.regenerar("aut12", "2", self.trabajo, self.raiz, self.bajar, correr)
        self.assertTrue(self.ordenes[0][1].endswith("reagregacion_autonomicas_oficial.py"))
        self.assertNotIn("--mapa-vigente", self.ordenes[0])

    def test_excepcion_de_la_bajada_es_fallo_cerrado(self):
        def mala(nombre, destino):
            raise OSError("sin red")
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, mala, self.correr_con())
        self.assertIn("FUENTE_R2", str(e.exception))
        self.assertEqual(self.ordenes, [])
        self.intacto()

    def test_sha256_distinto_rc_53_es_fallo_cerrado(self):
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, lambda n, d: 53, self.correr_con())
        self.assertIn("sha256 distinto", str(e.exception))
        self.assertEqual(self.ordenes, [])
        self.intacto()

    def test_excepcion_de_la_reagregacion_es_fallo_cerrado(self):
        def mala(cmd):
            raise RuntimeError("boom")
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, mala)
        self.assertIn("CUADRE_NO_OK", str(e.exception))
        self.intacto()

    def test_copia_que_falla_no_deja_mezcla(self):
        origen = self.trabajo / "origen"
        origen.mkdir(parents=True)
        (origen / "MANIFEST.json").write_text("{}", encoding="utf-8")
        original = rv.shutil.copytree
        rv.shutil.copytree = lambda *a, **k: (_ for _ in ()).throw(OSError("disco lleno"))
        try:
            with self.assertRaises(OSError):
                rv.instalar("aut02", origen, self.raiz)
        finally:
            rv.shutil.copytree = original
        self.intacto()
        self.assertEqual(sorted(p.name for p in (self.raiz / rv.SALIDA).iterdir()), ["aut02", "aut07"])

    def test_varios_pares_cada_uno_su_resultado(self):
        """T-747b: aut02 cuadra y aut07 no: aut02 se instala, aut07 queda intacto y el fallo se informa (el rc de main será 1)."""
        def correr(cmd):
            aut = cmd[cmd.index("--comunidad") + 1]
            return self.correr_con(ok=aut == "aut02", aut=aut, mes="202602" if aut == "aut02" else "202603")(cmd)
        hechos, fallos = rv.procesar([("aut02", "2"), ("aut07", "2")], self.trabajo, self.raiz, self.bajar, correr)
        self.assertEqual([h["aut"] for h in hechos], ["aut02"])
        self.assertEqual(len(fallos), 1)
        self.assertIn("aut07", fallos[0])
        self.assertEqual(json.loads((self.dest / "MANIFEST.json").read_text())["run_m08"], "2")  # aut02 instalado
        self.assertFalse((self.dest / "viejo.csv").exists())
        self.assertEqual(json.loads((self.dest7 / "MANIFEST.json").read_text())["run_m08"], "1")  # aut07 intacto

    def test_varios_pares_en_regla_se_instalan_todos(self):
        def correr(cmd):
            aut = cmd[cmd.index("--comunidad") + 1]
            return self.correr_con(aut=aut, mes="202602" if aut == "aut02" else "202603")(cmd)
        hechos, fallos = rv.procesar([("aut02", "2"), ("aut07", "2")], self.trabajo, self.raiz, self.bajar, correr)
        self.assertEqual([h["aut"] for h in hechos], ["aut02", "aut07"])
        self.assertEqual(fallos, [])
        self.assertEqual(json.loads((self.dest7 / "MANIFEST.json").read_text())["run_m08"], "2")

    def test_restaura_el_viejo_si_el_proceso_murio_entre_los_dos_renames(self):
        viejo = self.raiz / rv.SALIDA / ".aut02.viejo"
        self.dest.parent.rename(viejo)  # estado tras morir entre `destino.rename(viejo)` y `paso.rename(destino)`: hay viejo y no destino
        origen = self.trabajo / "origen"
        origen.mkdir(parents=True)
        (origen / "MANIFEST.json").write_text(json.dumps({"run_m08": "2"}), encoding="utf-8")
        rv.shutil.copytree, original = (lambda *a, **k: (_ for _ in ()).throw(OSError("falla"))), rv.shutil.copytree
        try:
            with self.assertRaises(OSError):
                rv.instalar("aut02", origen, self.raiz)
        finally:
            rv.shutil.copytree = original
        self.assertTrue((self.raiz / rv.SALIDA / "aut02" / "202602" / "viejo.csv").exists(), "los datos viejos se restauraron, no se borraron")

    def test_falla_la_instalacion_de_un_par_y_los_demas_se_instalan(self):
        def correr(cmd):
            aut = cmd[cmd.index("--comunidad") + 1]
            return self.correr_con(aut=aut, mes="202602" if aut == "aut02" else "202603")(cmd)
        reales = rv.instalar

        def instalar(aut, origen, raiz=rv.ROOT):
            if aut == "aut02":
                raise OSError("rename falla")
            return reales(aut, origen, raiz)
        rv.instalar = instalar
        try:
            hechos, fallos = rv.procesar([("aut02", "2"), ("aut07", "2")], self.trabajo, self.raiz, self.bajar, correr)
        finally:
            rv.instalar = reales
        self.assertEqual([h["aut"] for h in hechos], ["aut07"])
        self.assertIn("INSTALACION_FALLIDA aut02", fallos[0])
        self.intacto()
        self.assertEqual(json.loads((self.dest7 / "MANIFEST.json").read_text())["run_m08"], "2")
        self.assertEqual(sorted(p.name for p in (self.raiz / rv.SALIDA).iterdir()), ["aut02", "aut07"], "sin directorios de paso")

    def test_main_sale_1_si_falla_algun_par_y_0_si_todos_cuadran(self):
        reales = rv.procesar
        try:
            rv.procesar = lambda *a, **k: ([{"aut": "aut02", "run": "2", "eleccion": "202602", "procedencia": "secundaria"}], ["CUADRE_NO_OK aut07: x"])
            self.assertEqual(rv.main(["--items", "aut02:2", "aut07:2", "--trabajo", "x"]), 1)
            rv.procesar = lambda *a, **k: ([{"aut": "aut02", "run": "2", "eleccion": "202602", "procedencia": "secundaria"}], [])
            self.assertEqual(rv.main(["--items", "aut02:2", "--trabajo", "x"]), 0)
        finally:
            rv.procesar = reales


class AniosReales(unittest.TestCase):
    def test_anios_de_aut02_aut07_y_aut12_son_los_de_sus_manifest_vigentes(self):
        for aut in ("aut02", "aut07", "aut12"):  # sus MANIFEST declaran historicos {"2024": …}
            self.assertEqual(rv._años(aut, ROOT), [2024], aut)

    def test_main_rechaza_un_elemento_mal_formado(self):
        for malo in ("nac01:5", "aut2:5", "aut02:", "aut02:5x", "aut02:٣٣", "aut０２:5", " aut02:5", "aut02:5\n"):  # incluye dígitos Unicode (isdigit() los aceptaba)
            with self.assertRaises(SystemExit, msg=malo):
                rv.main(["--items", malo, "--trabajo", "x"])


class ViasOficialesReales(unittest.TestCase):
    """T-747b: aut03 (SADEI) y aut18/aut19 (Interior) con los datos reales del repositorio. Los valores esperados son los de las fuentes oficiales
    (sus recortes/CSV con sha256 en los MANIFEST), no los que calcula este código."""
    RUN = {"aut03": "47542153579", "aut18": "47598808416", "aut19": "47598808416"}

    def preparar(self, aut, run=None, **parches):
        import adaptador_infoelectoral_asambleas_2023 as interior
        guardado = {k: getattr(rv if k.startswith("EXC") else interior, k) for k in parches}
        for k, v in parches.items():
            setattr(rv if k.startswith("EXC") else interior, k, v)
        try:
            with tempfile.TemporaryDirectory() as t:
                r = rv.preparar(aut, run or self.RUN[aut], Path(t))
                return r, json.loads(next((r["origen"] / "202305").glob("MANIFEST.json")).read_text(encoding="utf-8")), \
                    ((json.loads((r["origen"] / "MANIFEST.json").read_text(encoding="utf-8"))) if (r["origen"] / "MANIFEST.json").exists() else None)
        finally:
            for k, v in guardado.items():
                setattr(rv if k.startswith("EXC") else interior, k, v)

    def test_los_runs_vigentes_del_registro_son_los_de_la_orden(self):
        for aut, run in self.RUN.items():
            self.assertEqual(rv._run_vigente(aut, ROOT), run, aut)

    def test_aut03_sadei_con_total_oficial_excepcion_cera_y_procedencia(self):
        r, m, comunidad = self.preparar("aut03")
        self.assertEqual(r["procedencia"], "oficial")
        c = m["cuadre"]
        self.assertTrue(c["ok"])
        self.assertEqual((c["votos_entrada"], c["votos_salida"], c["total_oficial"], c["distritos"]), (520466, 520466, 527500, 45))  # SADEI 190426 (T-736)
        self.assertEqual(c["total_oficial_fuente"]["sha256"], "197045e10fe0d2ada7170054371673340690d36846d85cb5b8b047226f248f06")
        self.assertEqual(c["excepcion_cera"]["condiciones"], ["exclusion_documentada", "no_negativo", "participacion_menor_que_mesas"])
        self.assertEqual(m["run_m08"], "47542153579")
        self.assertIn("aut03", comunidad["comunidad"])
        self.assertEqual(comunidad["no_cuadran"], [])

    def test_aut03_sin_la_excepcion_del_cera_no_cuadra(self):
        sin = {"condiciones": ["no_negativo"], "referencia": "prueba: solo una condición de evidencia"}
        with self.assertRaises(rv.VotosError) as e:
            self.preparar("aut03", EXCEPCION_CERA_ASTURIAS=sin)
        self.assertIn("CUADRE_NO_OK", str(e.exception))

    def test_aut18_y_aut19_interior_con_cera_derivado_dentro_del_2_por_ciento(self):
        esperado = {"aut18": (33753, 33888, 0.003984), "aut19": (29148, 29359, 0.007187)}  # votos de mesas, total oficial y CERA derivado: FICHEROS 07/08/09/10 de Interior
        for aut, (votos, total, cera) in esperado.items():
            r, m, comunidad = self.preparar(aut)
            c = m["cuadre"]
            self.assertTrue(c["ok"], aut)
            self.assertEqual((c["votos_entrada"], c["votos_salida"], c["total_oficial"]), (votos, votos, total), aut)
            self.assertEqual(c["cera_derivado"]["sobre_total_oficial"], cera, aut)
            self.assertEqual(m["run_m08"], "47598808416")
            self.assertIsNone(comunidad)  # aut18/aut19 no llevan MANIFEST de comunidad

    def test_cera_derivado_por_encima_del_tope_falla_cerrado(self):
        for aut in ("aut18", "aut19"):
            with self.assertRaises(rv.VotosError) as e:
                self.preparar(aut, TOPE_CERA_DERIVADO=0.001)  # el CERA derivado real (0,40 % y 0,72 %) ya no cabe: no se fuerza
            self.assertIn("CUADRE_NO_OK", str(e.exception))

    def test_run_que_no_es_el_vigente_se_rechaza(self):
        for aut in self.RUN:
            with self.assertRaises(rv.VotosError) as e:
                self.preparar(aut, run="12345")
            self.assertIn("RUN_NO_ES_EL_VIGENTE", str(e.exception))


if __name__ == "__main__":
    unittest.main()
