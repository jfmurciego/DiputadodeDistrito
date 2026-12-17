#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-747a: `reagregar_votos_aut` regenera los votos de una autonómica sobre el run vigente con fuentes de R2 (simuladas) y falla cerrado.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.3 · FECHA: 2026-12-12 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_t747a_reagregar_votos_aut_v1.0.2_20261212.py
CAMBIOS: 1.0.3 (T-785): aut09 usa su adaptador de la Generalitat; aut01 usa el snapshot SIEL por secciones con el año de su seccionado.
CAMBIOS: 1.0.2 (T-747i): dos casos de la vía oficial por secciones (con release, y sin release con MANIFEST oficial no al día).
CAMBIOS: 1.0.1 (T-785): la raíz de prueba lleva la tabla de homologación (preparar estampa su sha256 en el MANIFEST); sin otro cambio.

R2 y la reagregación se simulan (funciones inyectadas): no hay red, ni llaves, ni INE. Controles negativos: cuadre no válido, run distinto del pedido,
fuente ausente en R2, siglas sin homologar y comunidad oficial sin vía; en todos el destino queda intacto. Los años de seccionado de aut02, aut07 y aut12
se contrastan con los de sus MANIFEST vigentes (historicos: 2024).
"""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import reagregar_votos_aut as rv  # noqa: E402

PUBLICADO_PARTIDOS = "distrito,partido,votos,porcentaje\n0,PP,100,50\n0,PSOE,60,30\n0,SALF,40,20\n"
NUEVO_PARTIDOS = "distrito,partido,votos\n0,PP,100\n0,PSOE,60\n0,SALF,40\n"
CAL = ("comunidad,cod_ine,mes,en_alcance,vigente\naut02,02,2026-02,si,si\naut07,07,2026-03,si,si\naut09,09,2024-04,si,si\n")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name) / "raiz"
        (self.raiz / "motor/configuracion").mkdir(parents=True)
        (self.raiz / "motor/configuracion/calendario_autonomicas.csv").write_text(CAL, encoding="utf-8")
        (self.raiz / "datos/homologacion_siglas").mkdir(parents=True)
        (self.raiz / "datos/homologacion_siglas/homologacion_siglas_autonomicas.csv").write_text("comunidad,eleccion,sigla_fuente,partido_homologado\n", encoding="utf-8")
        (self.raiz / "datos/fuentes/observatorio_autonomicas").mkdir(parents=True)
        (self.raiz / "datos/fuentes/observatorio_autonomicas/index.json").write_text(json.dumps({"sekzioak": {"02-202602": 2024, "07-202603": 2024, "09-202404": 2024}}), encoding="utf-8")
        # copia FIJADA del Observatorio (D-198): bytes literales; el MANIFEST vigente lista su sha256 y R2 (simulado) los tiene
        self.obs = {"hauteskundea/02-202602.json": b"fijado-h", "sekzioa/02-202602/22.json": b"fijado-s22", "hauteskundea/07-202603.json": b"fijado-h7", "sekzioa/07-202603/05.json": b"fijado-s05"}
        sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
        huellas = lambda e: {k: sha(v) for k, v in self.obs.items() if f"-{e}" in k or f"/{e[:2]}-" in k}  # noqa: E731
        self.dest = self.raiz / rv.SALIDA / "aut02" / "202602"
        self.dest.mkdir(parents=True)
        (self.dest / "MANIFEST.json").write_text(json.dumps({"run_m08": "1", "procedencia": "secundaria", "cuadre": {"ok": True},
                                                             "fuentes": {"observatorio": {k: sha(v) for k, v in self.obs.items() if "02-202602" in k}}}), encoding="utf-8")
        self.dest7 = self.raiz / rv.SALIDA / "aut07" / "202603"
        self.dest7.mkdir(parents=True)
        (self.dest7 / "MANIFEST.json").write_text(json.dumps({"run_m08": "1", "procedencia": "secundaria", "cuadre": {"ok": True},
                                                              "fuentes": {"observatorio": {k: sha(v) for k, v in self.obs.items() if "07-202603" in k}}}), encoding="utf-8")
        self.bajadas_obs, self.entorno_en_correr, self.sin_r2, self.vivas, self.subidas = [], [], set(), [], []
        real = rv._bajar_obs_r2
        rv._bajar_obs_r2 = self.bajar_obs
        self.addCleanup(lambda: setattr(rv, "_bajar_obs_r2", real))
        (self.dest / "viejo.csv").write_text("viejo\n", encoding="utf-8")
        for aut, d in (("aut02", self.dest), ("aut07", self.dest7)):  # lo publicado: un distrito, PP 100, PSOE 60, SALF 40 (ganador PP)
            (d / f"{aut}_partidos.csv").write_text(PUBLICADO_PARTIDOS, encoding="utf-8")
            (d / f"{aut}.csv").write_text("distrito,ganador\n0,PP\n", encoding="utf-8")
        self.bajadas, self.ordenes = [], []
        self.trabajo = Path(self.tmp.name) / "tr"

    def bajar(self, nombre, destino):
        self.bajadas.append(nombre)
        return 0

    def bajar_obs(self, ruta, destino):
        self.bajadas_obs.append(ruta)
        if ruta in self.sin_r2:
            return rv.RC_AUSENTE_R2
        if ruta not in self.obs:
            return 3
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(self.obs[ruta])
        return 0

    def correr_con(self, run="2", ok=True, siglas=False, aut="aut02", mes="202602", partidos=NUEVO_PARTIDOS):
        def correr(cmd):
            self.ordenes.append(cmd)
            self.entorno_en_correr.append(os.environ.get("DDD_OBS_SOLO_CACHE"))
            salida = Path(cmd[cmd.index("--salida") + 1])
            d = salida / aut / mes
            d.mkdir(parents=True)
            (d / "MANIFEST.json").write_text(json.dumps({"run_m08": run, "procedencia": "secundaria", "cuadre": {"ok": ok}}), encoding="utf-8")
            (d / f"{aut}_partidos.csv").write_text(partidos, encoding="utf-8")
            (d / f"{aut}.csv").write_text("distrito,ganador\n0,PP\n", encoding="utf-8")
            if siglas:
                (salida / "siglas_sin_homologar.json").write_text(json.dumps([[aut, mes, "PP"], [aut, mes, "NUEVA-SIGLA"]]), encoding="utf-8")
            return 0 if ok else 1
        return correr

    def intacto(self):
        self.assertEqual(json.loads((self.dest / "MANIFEST.json").read_text())["run_m08"], "1")
        self.assertEqual((self.dest / "aut02_partidos.csv").read_text(), PUBLICADO_PARTIDOS)
        self.assertTrue((self.dest / "viejo.csv").exists())


class Regenerar(Base):
    def test_regenera_baja_de_r2_y_copia_solo_si_cuadra(self):
        r = rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con())
        self.assertEqual(r, {"aut": "aut02", "run": "2", "eleccion": "202602", "procedencia": "secundaria"})
        self.assertEqual(sorted(self.bajadas), ["65034.csv.zip", "seccionado_2024.zip", "seccionado_2025.zip"])
        self.assertIn("--mapa-vigente", self.ordenes[0])
        self.assertEqual(json.loads((self.dest / "MANIFEST.json").read_text())["run_m08"], "2")
        self.assertEqual((self.dest / "aut02_partidos.csv").read_text(), NUEVO_PARTIDOS)
        self.assertFalse((self.dest / "viejo.csv").exists(), "un fichero del destino anterior no sobrevive")
        self.assertEqual(sorted(p.name for p in (self.raiz / rv.SALIDA).iterdir()), ["aut02", "aut07"], "sin directorios de paso")

    def test_observatorio_solo_la_copia_fijada_de_r2_en_modo_solo_cache(self):
        """D-198: se bajan de R2 TODOS los ficheros que fija el MANIFEST y la reagregación corre sin poder descargar del sitio vivo."""
        rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con())
        self.assertEqual(sorted(self.bajadas_obs), ["hauteskundea/02-202602.json", "sekzioa/02-202602/22.json"])
        self.assertEqual((self.trabajo / "aut02/obs/sekzioa/02-202602/22.json").read_bytes(), b"fijado-s22")
        self.assertEqual(self.entorno_en_correr, ["1"])
        self.assertIsNone(os.environ.get("DDD_OBS_SOLO_CACHE"), "el entorno se restaura")

    def vivo_obs(self, ruta, destino):
        self.vivas.append(ruta)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(self.obs[ruta] + b"-version-actual")  # la versión actual del sitio (otra que la del MANIFEST)
        return 0

    def subir_obs(self, ruta, origen):
        self.subidas.append((ruta, origen.read_bytes()))
        return 0

    def regenerar_primera_vez(self, partidos, **kw):
        self.sin_r2 = {"sekzioa/02-202602/22.json"}
        return rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(partidos=partidos), None, self.vivo_obs, self.subir_obs, **kw)

    def test_primera_vez_se_toma_la_version_actual_se_fija_en_r2_tras_el_control_y_se_anotan_las_diferencias(self):
        """D-291: la copia no está en R2 (rc 4): se toma la versión actual, se informa de huellas y votos y SOLO tras superar el control se guarda en R2 con su contenido."""
        self.regenerar_primera_vez("distrito,partido,votos\n0,PP,100\n0,PSOE,60\n0,SALF,44\n")
        self.assertEqual(self.vivas, ["sekzioa/02-202602/22.json"])
        self.assertEqual(self.subidas, [("sekzioa/02-202602/22.json", b"fijado-s22-version-actual")])
        informe = (self.dest.parent / "DIFERENCIAS_OBSERVATORIO_202602.md").read_text(encoding="utf-8")
        self.assertIn("sekzioa/02-202602/22.json", informe)
        self.assertIn("SALF: 40 → 44", informe)
        self.assertIn("Distritos sensibles a los votos nuevos (ganador u orden de los cuatro primeros): 0", informe)

    def test_control_de_sensibilidad_para_sin_instalar_y_sin_escribir_en_r2(self):
        """PSOE 60 y SALF 40 pasan a 60 y 55 (Δ = 15 en SALF): distancia PSOE−SALF (5) ≤ Δ → posible cambio de escaño: fallo cerrado y NADA se guarda en R2."""
        with self.assertRaises(rv.VotosError) as e:
            self.regenerar_primera_vez("distrito,partido,votos\n0,PP,100\n0,PSOE,60\n0,SALF,55\n")
        self.assertIn("CAMBIO_DE_RESULTADO_POSIBLE", str(e.exception))
        self.assertIn("informe_sha256=", str(e.exception))
        self.assertEqual(self.subidas, [], "un rechazo no deja objetos nuevos en R2")
        self.intacto()

    def test_reintento_tras_el_control_no_queda_bloqueado(self):
        """El bloqueante del revisor: tras CAMBIO_DE_RESULTADO_POSIBLE, R2 sigue sin objetos nuevos y el reintento vuelve a ver el mismo caso (no OBSERVATORIO_COPIA_NO_FIJADA)."""
        for _ in range(2):
            with self.assertRaises(rv.VotosError) as e:
                self.regenerar_primera_vez("distrito,partido,votos\n0,PP,100\n0,PSOE,60\n0,SALF,55\n")
            self.assertIn("CAMBIO_DE_RESULTADO_POSIBLE", str(e.exception))
        self.assertEqual(self.subidas, [])

    def test_decision_registrada_acepta_el_informe_sensible_y_entonces_se_fija_e_instala(self):
        csv_nuevo = "distrito,partido,votos\n0,PP,100\n0,PSOE,60\n0,SALF,55\n"
        with self.assertRaises(rv.VotosError) as e:
            self.regenerar_primera_vez(csv_nuevo)
        sha = str(e.exception).split("informe_sha256=")[1].split(";")[0].split(",")[0].strip()
        (self.raiz / "motor/configuracion").mkdir(parents=True, exist_ok=True)
        (self.raiz / "motor" / rv.ACEPTADOS).write_text(json.dumps({"aceptados": [{"aut": "aut02", "eleccion": "202602", "informe_sha256": sha, "decision": "aceptado por el Planificador (prueba)"}]}), encoding="utf-8")
        self.regenerar_primera_vez(csv_nuevo)
        self.assertEqual([r for r, _ in self.subidas], ["sekzioa/02-202602/22.json"])
        self.assertEqual((self.dest / "aut02_partidos.csv").read_text(), csv_nuevo)

    def test_decision_registrada_de_otro_informe_no_vale(self):
        (self.raiz / "motor/configuracion").mkdir(parents=True, exist_ok=True)
        (self.raiz / "motor" / rv.ACEPTADOS).write_text(json.dumps({"aceptados": [{"aut": "aut02", "eleccion": "202602", "informe_sha256": "0" * 64, "decision": "x"}]}), encoding="utf-8")
        with self.assertRaises(rv.VotosError):
            self.regenerar_primera_vez("distrito,partido,votos\n0,PP,100\n0,PSOE,60\n0,SALF,55\n")
        self.assertEqual(self.subidas, [])

    def test_objeto_de_r2_distinto_del_manifest_solo_se_acepta_si_es_la_version_actual(self):
        """Un intento anterior fijó el objeto y no llegó a instalar: R2 tiene otro sha que el MANIFEST pero igual a la versión actual del sitio → se acepta sin volver a subir."""
        self.obs["sekzioa/02-202602/22.json"] = b"fijado-s22-version-actual"  # lo que hay en R2
        # el MANIFEST fija el sha de b"fijado-s22" (otra versión)
        (self.dest / "MANIFEST.json").write_text(json.dumps({"run_m08": "1", "procedencia": "secundaria", "cuadre": {"ok": True}, "fuentes": {"observatorio": {
            "hauteskundea/02-202602.json": hashlib.sha256(self.obs["hauteskundea/02-202602.json"]).hexdigest(), "sekzioa/02-202602/22.json": hashlib.sha256(b"fijado-s22").hexdigest()}}}), encoding="utf-8")

        def vivo(ruta, destino):  # el sitio sirve hoy exactamente lo que hay en R2
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(self.obs[ruta])
            return 0
        rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(), None, vivo, self.subir_obs)
        self.assertEqual(self.subidas, [])

    def test_objeto_de_r2_distinto_del_manifest_y_de_la_version_actual_falla_cerrado(self):
        self.obs["sekzioa/02-202602/22.json"] = b"otra-version-en-r2"
        (self.dest / "MANIFEST.json").write_text(json.dumps({"run_m08": "1", "procedencia": "secundaria", "cuadre": {"ok": True}, "fuentes": {"observatorio": {
            "sekzioa/02-202602/22.json": hashlib.sha256(b"fijado-s22").hexdigest()}}}), encoding="utf-8")
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(), None, self.vivo_obs, self.subir_obs)
        self.assertIn("OBSERVATORIO_COPIA_NO_FIJADA", str(e.exception))
        self.assertEqual((self.subidas, self.ordenes), ([], []))

    def test_si_falla_guardar_en_r2_no_se_instala(self):
        self.sin_r2 = {"sekzioa/02-202602/22.json"}
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(), None, self.vivo_obs, lambda ruta, origen: 3)
        self.assertIn("OBSERVATORIO_COPIA_NO_FIJADA", str(e.exception))
        self.intacto()

    def test_sin_lo_publicado_para_comparar_falla_cerrado(self):
        (self.dest / "aut02.csv").unlink()
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con())
        self.assertIn("SIN_PUBLICADO_PARA_COMPARAR", str(e.exception))
        self.assertTrue((self.dest / "aut02_partidos.csv").exists())
        self.assertEqual(json.loads((self.dest / "MANIFEST.json").read_text())["run_m08"], "1")

    def test_sin_distritos_sensibles_se_instala(self):
        rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(partidos="distrito,partido,votos\n0,PP,100\n0,PSOE,60\n0,SALF,41\n"))  # Δ = 1; distancias 40 y 19
        self.assertEqual((self.dest / "aut02_partidos.csv").read_text(), "distrito,partido,votos\n0,PP,100\n0,PSOE,60\n0,SALF,41\n")

    def test_error_de_r2_que_no_es_ausencia_no_permite_fijar(self):
        rv._bajar_obs_r2 = lambda ruta, destino: 3  # 403, red o sin credenciales: no se sabe si existe → nunca «primera vez»
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(), None, self.vivo_obs, self.subir_obs)
        self.assertIn("OBSERVATORIO_COPIA_NO_FIJADA", str(e.exception))
        self.assertEqual((self.vivas, self.subidas, self.ordenes), ([], [], []))

    def test_copia_fijada_ausente_en_r2_falla_cerrado_sin_usar_la_viva(self):
        del self.obs["sekzioa/02-202602/22.json"]  # R2 no la tiene (el sitio vivo ha cambiado: 18177→18189)
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con())
        self.assertIn("OBSERVATORIO_COPIA_NO_FIJADA", str(e.exception))
        self.assertEqual(self.ordenes, [])
        self.intacto()

    def test_copia_fijada_con_otro_sha256_falla_cerrado(self):
        self.obs["hauteskundea/02-202602.json"] = b"otro-contenido"  # R2 tiene bytes distintos de los que fija el MANIFEST
        (self.dest / "MANIFEST.json").write_text(json.dumps({"run_m08": "1", "procedencia": "secundaria", "cuadre": {"ok": True},
                                                             "fuentes": {"observatorio": {"hauteskundea/02-202602.json": hashlib.sha256(b"fijado-h").hexdigest()}}}), encoding="utf-8")
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con())
        self.assertIn("OBSERVATORIO_COPIA_NO_FIJADA", str(e.exception))
        self.assertEqual(self.ordenes, [])
        self.intacto()

    def test_manifiesto_sin_huellas_del_observatorio_falla_cerrado(self):
        (self.dest / "MANIFEST.json").write_text(json.dumps({"run_m08": "1", "procedencia": "secundaria", "cuadre": {"ok": True}}), encoding="utf-8")
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con())
        self.assertIn("OBSERVATORIO_COPIA_NO_FIJADA", str(e.exception))
        self.assertEqual((self.ordenes, self.bajadas_obs), ([], []))

    def test_sin_credenciales_la_bajada_real_falla_cerrado(self):
        rv._bajar_obs_r2 = lambda ruta, destino: 3  # lo que devuelve la real sin R2_BUCKET/R2_ACCOUNT_ID
        with self.assertRaises(rv.VotosError):
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con())
        self.assertEqual(self.ordenes, [])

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

    def test_siglas_sin_homologar_no_copia_nada_y_se_imprimen_antes_de_fallar(self):
        import contextlib
        import io
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida), self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(siglas=True, partidos="distrito,partido,votos\n0,PP,100\n0,NUEVA-SIGLA,7\n"))
        self.assertIn("SIGLAS_SIN_HOMOLOGAR", str(e.exception))
        self.assertIn("NUEVA-SIGLA (7)", str(e.exception))
        log = salida.getvalue()
        self.assertIn("SIGLA_SIN_HOMOLOGAR comunidad=aut02 eleccion=202602 sigla=NUEVA-SIGLA votos=7", log)
        self.assertIn("SIGLA_SIN_HOMOLOGAR comunidad=aut02 eleccion=202602 sigla=PP votos=100", log)
        self.intacto()

    def test_comunidad_oficial_sin_via_se_rechaza(self):
        d = self.raiz / rv.SALIDA / "aut11" / "202305"
        d.mkdir(parents=True)
        (d / "MANIFEST.json").write_text(json.dumps({"procedencia": "oficial"}), encoding="utf-8")
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut11", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(aut="aut11"))
        self.assertIn("VIA_NO_SOPORTADA", str(e.exception))
        self.assertEqual(self.bajadas, [])

    def test_aut12_usa_el_adaptador_oficial_sin_mapa_vigente(self):
        d = self.raiz / rv.SALIDA / "aut12" / "202402"
        d.mkdir(parents=True)
        (d / "MANIFEST.json").write_text(json.dumps({"procedencia": "oficial"}), encoding="utf-8")
        (self.raiz / "motor/configuracion/calendario_autonomicas.csv").write_text(CAL + "aut12,12,2024-02,si,si\n", encoding="utf-8")
        (self.raiz / "datos/fuentes/observatorio_autonomicas/index.json").write_text(json.dumps({"sekzioak": {"12-202402": 2024}}), encoding="utf-8")

        def correr(cmd):
            self.ordenes.append(cmd)
            s = Path(cmd[cmd.index("--salida") + 1]) / "aut12" / "202402"
            s.mkdir(parents=True)
            (s / "MANIFEST.json").write_text(json.dumps({"run_m08": "2", "procedencia": "oficial", "cuadre": {"ok": True}}), encoding="utf-8")
            return 0
        rv.regenerar("aut12", "2", self.trabajo, self.raiz, self.bajar, correr)
        self.assertTrue(self.ordenes[0][1].endswith("reagregacion_autonomicas_oficial.py"))
        self.assertNotIn("--mapa-vigente", self.ordenes[0])

    def test_t747i_aut16_con_release_usa_la_vía_oficial_por_secciones(self):
        d = self.raiz / rv.SALIDA / "aut16" / "202404"
        d.mkdir(parents=True)
        (d / "MANIFEST.json").write_text(json.dumps({"procedencia": "secundaria"}), encoding="utf-8")
        (self.raiz / "motor/configuracion/calendario_autonomicas.csv").write_text(CAL + "aut16,16,2024-04,si,si\n", encoding="utf-8")
        (self.raiz / "datos/fuentes/observatorio_autonomicas/index.json").write_text(json.dumps({"sekzioak": {"16-202404": 2024}}), encoding="utf-8")

        def correr(cmd):
            self.ordenes.append(cmd)
            s = Path(cmd[cmd.index("--salida") + 1]) / "aut16" / "202404"
            s.mkdir(parents=True)
            (s / "MANIFEST.json").write_text(json.dumps({"run_m08": "2", "procedencia": "oficial", "cuadre": {"ok": True}}), encoding="utf-8")
            return 0
        rv.regenerar("aut16", "2", self.trabajo, self.raiz, self.bajar, correr, fuente_oficial=lambda aut, d: Path("/f"))
        self.assertTrue(self.ordenes[0][1].endswith("reagregacion_autonomicas_secciones.py"))
        self.assertEqual(self.ordenes[0][self.ordenes[0].index("--fuente") + 1], "/f")
        self.assertNotIn("--mapa-vigente", self.ordenes[0])

    def test_t785_aut01_con_snapshot_siel_usa_la_vía_por_secciones_y_el_seccionado_de_su_época(self):
        d = self.raiz / rv.SALIDA / "aut01" / "202605"
        d.mkdir(parents=True)
        (d / "MANIFEST.json").write_text(json.dumps({"procedencia": "secundaria"}), encoding="utf-8")
        (self.raiz / "motor/configuracion/calendario_autonomicas.csv").write_text(CAL + "aut01,01,2026-05,si,si\n", encoding="utf-8")
        (self.raiz / "datos/fuentes/observatorio_autonomicas/index.json").write_text(json.dumps({"sekzioak": {"01-202605": 2024}}), encoding="utf-8")

        def correr(cmd):
            self.ordenes.append(cmd)
            s = Path(cmd[cmd.index("--salida") + 1]) / "aut01" / "202605"
            s.mkdir(parents=True)
            (s / "MANIFEST.json").write_text(json.dumps({"run_m08": "2", "procedencia": "oficial", "cuadre": {"ok": True}}), encoding="utf-8")
            return 0
        rv.regenerar("aut01", "2", self.trabajo, self.raiz, self.bajar, correr, fuente_oficial=lambda aut, d: Path("/f"))
        self.assertTrue(self.ordenes[0][1].endswith("reagregacion_autonomicas_secciones.py"))
        self.assertEqual(self.ordenes[0][self.ordenes[0].index("--fuente") + 1], "/f")
        self.assertEqual(self.ordenes[0][self.ordenes[0].index("--seccionado-historico") + 1], "2024")
        self.assertNotIn("--mapa-vigente", self.ordenes[0])

    def test_t747i_sin_release_oficial_y_manifest_oficial_no_al_dia_falla_cerrado(self):
        d = self.raiz / rv.SALIDA / "aut16" / "202404"
        d.mkdir(parents=True)
        (d / "MANIFEST.json").write_text(json.dumps({"procedencia": "oficial"}), encoding="utf-8")
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut16", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(aut="aut16"), fuente_oficial=lambda aut, d: None)
        self.assertIn("VIA_NO_SOPORTADA", str(e.exception))
        self.assertEqual(self.bajadas, [])

    def test_t785_aut09_usa_el_adaptador_de_la_generalitat_sin_mapa_vigente(self):
        d = self.raiz / rv.SALIDA / "aut09" / "202405"
        d.mkdir(parents=True)
        (d / "MANIFEST.json").write_text(json.dumps({"procedencia": "oficial"}), encoding="utf-8")
        (self.raiz / "motor/configuracion/calendario_autonomicas.csv").write_text(CAL + "aut09,09,2024-05,si,si\n", encoding="utf-8")
        (self.raiz / "datos/fuentes/observatorio_autonomicas/index.json").write_text(json.dumps({"sekzioak": {"09-202405": 2024}}), encoding="utf-8")

        def correr(cmd):
            self.ordenes.append(cmd)
            s = Path(cmd[cmd.index("--salida") + 1]) / "aut09" / "202405"
            s.mkdir(parents=True)
            (s / "MANIFEST.json").write_text(json.dumps({"run_m08": "2", "procedencia": "oficial", "cuadre": {"ok": True}}), encoding="utf-8")
            return 0
        rv.regenerar("aut09", "2", self.trabajo, self.raiz, self.bajar, correr)
        self.assertEqual(Path(self.ordenes[0][1]).name, "reagregacion_autonomicas_gencat.py")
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

    def test_excepcion_inesperada_en_un_par_no_bloquea_a_los_siguientes(self):
        """JSONDecodeError/KeyError al leer un MANIFEST o el calendario: ese par falla (ERROR_INESPERADO) y el siguiente, válido, se instala."""
        def correr(cmd):
            aut = cmd[cmd.index("--comunidad") + 1]
            if aut == "aut02":
                raise KeyError("run_m08")  # no es VotosError ni OSError
            return self.correr_con(aut=aut, mes="202603")(cmd)
        reales = rv.preparar

        def preparar(aut, run, trabajo, raiz=rv.ROOT, bajar=None, correr_=None, bajar_obs=None, vivo_obs=None, subir_obs=None):
            if aut == "aut02":
                json.loads("{no es json")  # JSONDecodeError inesperado
            return reales(aut, run, trabajo, raiz, bajar, correr_ or correr, bajar_obs, vivo_obs, subir_obs)
        rv.preparar = preparar
        try:
            hechos, fallos = rv.procesar([("aut02", "2"), ("aut07", "2")], self.trabajo, self.raiz, self.bajar, correr)
        finally:
            rv.preparar = reales
        self.assertEqual([h["aut"] for h in hechos], ["aut07"])
        self.assertEqual(len(fallos), 1)
        self.assertIn("ERROR_INESPERADO aut02: JSONDecodeError", fallos[0])
        self.intacto()
        self.assertEqual(json.loads((self.dest7 / "MANIFEST.json").read_text())["run_m08"], "2")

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


if __name__ == "__main__":
    unittest.main()
