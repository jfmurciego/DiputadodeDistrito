#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de la procedencia registrada de los CSV de votos del paquete abierto (M-A6-18, H-A6-12, auditoría 18-12-2026)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: `empaquetar` ya no copia votos/*.csv de archivo/docs/ESTUDIOS/T476/votos: los genera con `datos_abiertos_votos.paquete_votos()` desde las entradas versionadas y los registra en el
  INDEX.json del paquete (ruta, sha256 y fuente_sha256 de cada uno, y votos/FUENTES.json con la lista ruta → sha256 de lo que lo determina). Comprueba (1) regeneración bit a bit: los bytes
  generados tienen los sha256 LITERALES que el MANIFEST de T-476 fijó al publicarlos (79b694a6… y 8b5761b6…) y son los del fichero histórico; (2) el INDEX.json del paquete lista cada CSV con
  sha256 y fuente y `validar` da cero errores; (3) `validar` FALLA si falta un CSV, si el INDEX.json no los lista o no trae el bloque, si cambia un byte o si `fuente_sha256` no sale de la lista;
  (4) la lista de fuentes dice la verdad (cada sha256 es el del fichero del repositorio; un valor literal del MANIFEST de T-476); (5) dos empaquetados dan los mismos bytes; (6) revisión R4: cada ruta de
  votos/FUENTES.json existe en el repositorio DESDE SU RAÍZ (`motor/datos/composicion/…`, no `datos/composicion/…`) y su sha256 es el del fichero (lo que comprobaría `sha256sum -c`); (7) revisión R4: un run del
  INDEX que no está en `partidos_runs` (o en MANIFEST_RUNS) da un error nombrado (VOTOS_RUN_SIN_PARTIDOS / VOTOS_RUN_SIN_COMPOSICION) con el run, el manifiesto y cómo se añade, no un KeyError.
  No lee red ni R2 ni motor/inputs/. No toca datos/abiertos/ (trabaja en un directorio temporal).
"""
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import datos_abiertos_votos as dav  # noqa: E402
import paquete_datos_abiertos as pq  # noqa: E402

# Literales del MANIFEST de T-476 (archivo/docs/ESTUDIOS/T476/votos/MANIFEST.json, fijado al publicar los CSV): no se recalculan con el código.
SHA_VOTOS = "79b694a640677b89ee1d1502fa1736d8bb7b307ace25e4c777fa8e8e61a47017"
SHA_COMPOSICION = "8b5761b6b91c973349cbe62b1cee940dcaa1955918a9f46c051e83e5ae4186a1"
SHA_COMPOSICION_NAC01 = "a4507f48ddc8d95674949f533d9675cb1bb136b7125aca5c7c0f1a89d968f195"  # motor/datos/composicion/runs/nac01_43756171657.csv
HISTORICO = ROOT / "archivo/docs/ESTUDIOS/T476/votos"


def cuadrado(i):
    x = float(i)
    return {"type": "Feature", "properties": {"distrito": i},
            "geometry": {"type": "Polygon", "coordinates": [[[x, 0], [x + 1, 0], [x + 1, 1], [x, 1], [x, 0]]]}}


def sha(b):
    return hashlib.sha256(b).hexdigest()


class VotosGenerados(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.votos = dav.paquete_votos()  # ~1 s: una sola vez

    def test_regeneracion_bit_a_bit(self):
        # foto: 2026-12-18 sha256 que el MANIFEST de T-476 fijó al publicar los CSV; si se regeneran con otros runs, cambian a propósito (M-A6-18)
        self.assertEqual(sha(self.votos["votos_partido_distrito.csv"]["datos"]), SHA_VOTOS)
        self.assertEqual(sha(self.votos["composicion_distrito.csv"]["datos"]), SHA_COMPOSICION)
        for nombre, v in self.votos.items():  # y son los bytes del fichero histórico del que antes se copiaba
            self.assertEqual(v["datos"], (HISTORICO / nombre).read_bytes(), nombre)
        self.assertEqual((self.votos["votos_partido_distrito.csv"]["filas"], self.votos["composicion_distrito.csv"]["filas"]), (5969, 407))

    def test_la_lista_de_fuentes_dice_la_verdad(self):
        # foto: 2026-12-18 52 runs de composición (uno por provincia) y el sha256 del de nac01 (run 43756171657) según el MANIFEST de T-476
        comp = self.votos["composicion_distrito.csv"]["fuentes"]
        self.assertEqual(len(comp), 52)  # un run de composición por provincia
        self.assertEqual(comp["motor/datos/composicion/runs/nac01_43756171657.csv"], SHA_COMPOSICION_NAC01)
        todas = {**self.votos["votos_partido_distrito.csv"]["fuentes"], **comp}
        self.assertGreater(len(todas), 100)
        for ruta, h in todas.items():  # cada ruta es la del fichero versionado desde la raíz del repositorio (sin probar otra base) y su sha256 es el suyo
            f = ROOT / ruta
            self.assertTrue(f.is_file(), ruta)
            self.assertEqual(sha(f.read_bytes()), h, ruta)
        for nombre, v in self.votos.items():  # la huella única es la de `sha256sum` sobre esa lista
            lista = "".join(f"{h}  {p}\n" for p, h in sorted(v["fuentes"].items()))
            self.assertEqual(v["fuente_sha256"], sha(lista.encode("utf-8")), nombre)

    def test_generar_escribe_los_mismos_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            dav.generar(Path(d))
            for nombre, v in self.votos.items():
                self.assertEqual((Path(d) / nombre).read_bytes(), v["datos"], nombre)


class PaqueteConVotosRegistrados(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.votos = dav.paquete_votos()

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        real = ROOT / "datos/abiertos"
        self.sha_index_real = sha((real / "INDEX.json").read_bytes())  # antes de empaquetar
        gj = json.dumps({"type": "FeatureCollection", "features": [cuadrado(1), cuadrado(2), cuadrado(3)]}).encode()
        (self.tmp / "nac01").mkdir()
        (self.tmp / "nac01" / "distritos.geojson").write_bytes(gj)
        shutil.copyfile(real / "nac01" / "resultados.csv", self.tmp / "nac01" / "resultados.csv")
        idx = json.loads((real / "INDEX.json").read_text(encoding="utf-8"))
        idx["territorios"] = {"nac01": idx["territorios"]["nac01"]}
        idx["territorios"]["nac01"]["geojson"]["sha256"] = sha(gj)
        (self.tmp / "INDEX.json").write_text(json.dumps(idx), encoding="utf-8")
        shutil.copyfile(real / "index.html", self.tmp / "index.html")
        self.desc = pq.empaquetar(self.tmp, votos=self.votos)

    def indice(self):
        return json.loads((self.tmp / "INDEX.json").read_text(encoding="utf-8"))

    def test_index_lista_cada_csv_con_sha256_y_fuente(self):
        v = self.indice()["votos"]
        self.assertEqual(sorted(v["ficheros"]), ["composicion_distrito.csv", "votos_partido_distrito.csv"])
        self.assertEqual(v["ficheros"]["votos_partido_distrito.csv"]["sha256"], SHA_VOTOS)
        self.assertEqual(v["ficheros"]["votos_partido_distrito.csv"]["ruta"], "votos/votos_partido_distrito.csv")
        self.assertEqual(v["ficheros"]["composicion_distrito.csv"]["sha256"], SHA_COMPOSICION)
        for nombre, e in v["ficheros"].items():
            self.assertRegex(e["fuente_sha256"], r"^[0-9a-f]{64}$", nombre)
            self.assertEqual(e["fuente_sha256"], self.votos[nombre]["fuente_sha256"])
            self.assertEqual(e["entradas"], len(json.loads((self.tmp / "votos/FUENTES.json").read_text(encoding="utf-8"))[nombre]))
        self.assertEqual(v["fuentes"]["sha256"], sha((self.tmp / "votos/FUENTES.json").read_bytes()))
        self.assertEqual(pq.validar(self.tmp), [])

    def test_fuentes_json_cada_ruta_existe_desde_la_raiz_y_su_sha256_cuadra(self):
        # lo que comprobaría `sha256sum -c` desde la raíz del repositorio con la lista de votos/FUENTES.json de lo empaquetado (sin red); nada literal: todo sale de los ficheros
        fuentes = json.loads((self.tmp / "votos/FUENTES.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(fuentes), ["composicion_distrito.csv", "votos_partido_distrito.csv"])
        for nombre, lista in fuentes.items():
            self.assertTrue(lista, nombre)
            for ruta, h in lista.items():
                self.assertFalse(Path(ruta).is_absolute() or ".." in Path(ruta).parts, ruta)
                f = ROOT / ruta
                self.assertTrue(f.is_file(), f"{nombre}: {ruta} no existe en el repositorio desde su raíz")
                self.assertEqual(sha(f.read_bytes()), h, f"{nombre}: {ruta}")
        self.assertTrue(all(r.startswith("motor/datos/composicion/runs/") for r in fuentes["composicion_distrito.csv"]))  # lo del motor, bajo motor/

    def test_los_csv_son_los_generados_no_una_copia_de_archivo(self):
        self.assertEqual((self.tmp / "votos/votos_partido_distrito.csv").read_bytes(), self.votos["votos_partido_distrito.csv"]["datos"])
        self.assertFalse(hasattr(pq, "VOTOS"), "el paquete ya no apunta a archivo/docs/ESTUDIOS/T476/votos")

    def test_dos_empaquetados_dan_los_mismos_bytes(self):
        otro = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, otro, True)
        for f in ("INDEX.json", "index.html"):
            shutil.copyfile(self.tmp / f, otro / f)
        shutil.copytree(self.tmp / "nac01", otro / "nac01")
        # el INDEX.json de partida es el ya registrado: empaquetar de nuevo debe dejarlo igual (idempotente)
        pq.empaquetar(otro, votos=self.votos)
        for f in ("INDEX.json", "datapackage.json", "votos/FUENTES.json", "votos/votos_partido_distrito.csv", "votos/composicion_distrito.csv"):
            self.assertEqual((otro / f).read_bytes(), (self.tmp / f).read_bytes(), f)

    def test_validar_falla_si_falta_un_csv_de_votos(self):
        (self.tmp / "votos/composicion_distrito.csv").unlink()
        err = pq.validar(self.tmp)
        self.assertTrue(any("votos/composicion_distrito.csv: falta en el paquete" in e for e in err), err)

    def test_validar_falla_si_el_index_no_los_lista(self):
        idx = self.indice()
        del idx["votos"]["ficheros"]["composicion_distrito.csv"]
        (self.tmp / "INDEX.json").write_text(json.dumps(idx), encoding="utf-8")
        self.assertTrue(any("INDEX.json no lista votos/composicion_distrito.csv" in e for e in pq.validar(self.tmp)))
        del idx["votos"]
        (self.tmp / "INDEX.json").write_text(json.dumps(idx), encoding="utf-8")
        self.assertTrue(any("INDEX.json sin «votos»" in e for e in pq.validar(self.tmp)))

    def test_validar_falla_con_un_byte_cambiado(self):
        f = self.tmp / "votos/votos_partido_distrito.csv"
        f.write_bytes(f.read_bytes().replace(b"nac01,202307,1,PSE-EE (PSOE),18146", b"nac01,202307,1,PSE-EE (PSOE),18147", 1))
        err = pq.validar(self.tmp)
        self.assertTrue(any("votos/votos_partido_distrito.csv: sha256 distinto del de INDEX.json" in e for e in err), err)

    def test_validar_falla_si_la_fuente_no_sale_de_la_lista(self):
        idx = self.indice()
        idx["votos"]["ficheros"]["votos_partido_distrito.csv"]["fuente_sha256"] = "0" * 64
        (self.tmp / "INDEX.json").write_text(json.dumps(idx), encoding="utf-8")
        self.assertTrue(any("fuente_sha256 de votos/votos_partido_distrito.csv no sale de la lista" in e for e in pq.validar(self.tmp)))
        del idx["votos"]["ficheros"]["votos_partido_distrito.csv"]["fuente_sha256"]
        (self.tmp / "INDEX.json").write_text(json.dumps(idx), encoding="utf-8")
        self.assertTrue(any("votos/votos_partido_distrito.csv sin fuente_sha256" in e for e in pq.validar(self.tmp)))

    def test_validar_falla_si_la_lista_de_fuentes_cambia(self):
        f = self.tmp / "votos/FUENTES.json"
        f.write_text(f.read_text(encoding="utf-8").replace(SHA_COMPOSICION_NAC01, "f" * 64, 1), encoding="utf-8")
        err = pq.validar(self.tmp)
        self.assertTrue(any("votos/FUENTES.json: sha256 distinto del de INDEX.json" in e for e in err), err)

    def test_el_index_real_no_cambia(self):
        # el paquete es una copia: empaquetar no toca datos/abiertos/INDEX.json del repositorio; el bloque `votos` entra en el INDEX publicado en la P40
        self.assertEqual(sha((ROOT / "datos/abiertos/INDEX.json").read_bytes()), self.sha_index_real)
        self.assertIn("votos", self.indice())


class RunDelIndexSinRegistrar(unittest.TestCase):
    """Revisión R4: un run del INDEX que no figura en `partidos_runs` (o en MANIFEST_RUNS) es un error nombrado y accionable, no un KeyError opaco (árbol falso en un directorio temporal)."""

    def arbol(self, runs, ficheros):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        for ruta, datos in (("datos/abiertos/INDEX.json", {"territorios": {"nac01": {"run_id": "43756171657"}, "nac02": {"run_id": "43759317191"}}}),
                            ("datos/resultados/MANIFEST.json", {"partidos_runs": runs}),
                            ("motor/datos/composicion/MANIFEST_RUNS.json", {"ficheros": ficheros})):
            (tmp / ruta).parent.mkdir(parents=True, exist_ok=True)
            (tmp / ruta).write_text(json.dumps(datos), encoding="utf-8")
        return tmp

    def test_run_del_index_sin_partidos_runs_da_un_error_explicito(self):
        tmp = self.arbol({}, {})
        with mock.patch.object(dav, "ROOT", tmp):
            with self.assertRaises(ValueError) as cm:  # antes: KeyError: 'nac01/43756171657'
                dav.paquete_votos()
        msg = str(cm.exception)
        self.assertIn("VOTOS_RUN_SIN_PARTIDOS", msg)
        self.assertIn("nac01/43756171657", msg)  # qué run falta (todos los que faltan, no solo el primero)
        self.assertIn("nac02/43759317191", msg)
        self.assertIn("partidos_runs", msg)  # dónde falta
        self.assertIn("datos/resultados/MANIFEST.json", msg)
        self.assertIn("archivo_origen.py partidos", msg)  # cómo se añade

    def test_empaquetar_sin_votos_falla_con_ese_error_y_no_escribe_nada(self):
        tmp = self.arbol({}, {})
        paquete = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, paquete, True)
        (paquete / "INDEX.json").write_text("{}", encoding="utf-8")
        with mock.patch.object(dav, "ROOT", tmp):
            with self.assertRaisesRegex(ValueError, r"VOTOS_RUN_SIN_PARTIDOS nac01/43756171657"):
                pq.empaquetar(paquete)
        self.assertEqual(sorted(p.name for p in paquete.iterdir()), ["INDEX.json"])
        self.assertEqual((paquete / "INDEX.json").read_text(encoding="utf-8"), "{}")

    def test_run_registrado_sin_composicion_en_manifest_runs_da_un_error_explicito(self):
        runs = {f"{n}/{r}": {"run_id": r, "run_territorial": "1", "ruta": f"datos/resultados/runs/{n}_{r}_partidos.csv", "sha256_csv": "0" * 64, "sha256_composicion": "0" * 64}
                for n, r in (("nac01", "43756171657"), ("nac02", "43759317191"))}
        tmp = self.arbol(runs, {})
        with mock.patch.object(dav, "ROOT", tmp):
            with self.assertRaises(ValueError) as cm:  # antes: KeyError: 'runs/nac01_43756171657.csv'
                dav.paquete_votos()
        msg = str(cm.exception)
        self.assertIn("VOTOS_RUN_SIN_COMPOSICION nac01/43756171657", msg)
        self.assertIn("runs/nac01_43756171657.csv", msg)
        self.assertIn("MANIFEST_RUNS.json", msg)
        self.assertIn("composicion_m06.py", msg)  # cómo se añade


if __name__ == "__main__":
    unittest.main()
