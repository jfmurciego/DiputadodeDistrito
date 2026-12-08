"""T-771 (C): fuentes_r2.json cita las rutas de data/autonomikoak del Observatorio que coinciden con el sha256 de los MANIFEST (215 entradas, clave en el
árbol D-188 sin sufijo sha: la que lee P77 por head-object y metadato). Ninguna de Andalucía 2026-05 (el sitio ya no coincide con su MANIFEST)."""
import glob
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDICE = ROOT / "motor/orchestracion/fuentes_r2.json"
PREFIJO = "nazioenbehatokia/data/autonomikoak/"
CLAVE = "fuentes/nazioenbehatokia/data/autonomikoak/"
URL = "https://nazioenbehatokia.eus/data/autonomikoak/"
ANDALUCIA_2026_05 = "01-202605"


def entradas(fuentes):
    return {k: v for k, v in fuentes.items() if k.startswith(PREFIJO)}


def manifiestos():
    """{ruta: {sha256 que fijan los MANIFEST}} de `fuentes.observatorio`."""
    out = {}
    for f in glob.glob(str(ROOT / "datos/**/MANIFEST.json"), recursive=True):
        o = (json.loads(Path(f).read_text(encoding="utf-8")).get("fuentes") or {}).get("observatorio")
        for ruta, sha in (o.items() if isinstance(o, dict) else ()):
            out.setdefault(ruta, set()).add(sha)
    return out


def defectos(fuentes, man):
    """Lista de incumplimientos de forma y de coherencia con los MANIFEST (vacía si todo cuadra)."""
    malos, claves = [], set()
    for k, v in entradas(fuentes).items():
        ruta = k[len(PREFIJO):]
        if v.get("clave") != CLAVE + ruta:
            malos.append(f"{k}: clave {v.get('clave')!r}")
        if v.get("clave") in claves:
            malos.append(f"{k}: clave repetida")
        claves.add(v.get("clave"))
        if not re.fullmatch(r"[0-9a-f]{64}", str(v.get("sha256", ""))):
            malos.append(f"{k}: sha256 no válido")
        if not (isinstance(v.get("bytes"), int) and v["bytes"] > 0):
            malos.append(f"{k}: bytes")
        if v.get("origen_url") != URL + ruta:
            malos.append(f"{k}: origen_url")
        if ANDALUCIA_2026_05 in ruta:
            malos.append(f"{k}: Andalucía 2026-05 no coincide con su MANIFEST y no entra")
        if v.get("sha256") not in man.get(ruta, set()):
            malos.append(f"{k}: el sha256 no es el de ningún MANIFEST que cita la ruta")
    return malos


class IndiceAutonomikoak(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fuentes = json.loads(INDICE.read_text(encoding="utf-8"))["fuentes"]
        cls.man = manifiestos()

    def test_215_entradas_y_ninguna_incoherente(self):
        self.assertEqual(len(entradas(self.fuentes)), 215)
        self.assertEqual(defectos(self.fuentes, self.man), [])

    def test_las_entradas_son_de_rutas_citadas_por_algun_manifest(self):
        self.assertLessEqual({k[len(PREFIJO):] for k in entradas(self.fuentes)}, set(self.man))

    def test_no_hay_entradas_de_la_eleccion_que_no_coincide(self):
        self.assertFalse([k for k in entradas(self.fuentes) if ANDALUCIA_2026_05 in k])

    def test_las_625_piezas_anteriores_siguen_con_su_esquema(self):
        previas = [v for k, v in self.fuentes.items() if k.startswith("nazioenbehatokia/") and k not in entradas(self.fuentes)]
        self.assertEqual(len(previas), 625)
        self.assertTrue(all(v["clave"].startswith("arc-e/fuentes/nazioenbehatokia/") for v in previas))

    # --- controles negativos: el comprobador detecta cada defecto ---
    def alterada(self, campo, valor):
        fuentes = {k: dict(v) for k, v in self.fuentes.items()}
        k = sorted(entradas(fuentes))[0]
        if campo == "nueva":
            fuentes[PREFIJO + "sekzioa/01-202605/04.json"] = dict(fuentes[k], clave=CLAVE + "sekzioa/01-202605/04.json",
                                                                  origen_url=URL + "sekzioa/01-202605/04.json")
        else:
            fuentes[k][campo] = valor
        return defectos(fuentes, self.man)

    def test_control_negativo_sha_ajeno_al_manifest(self):
        self.assertTrue(any("ningún MANIFEST" in m for m in self.alterada("sha256", "0" * 64)))

    def test_control_negativo_sha_mal_formado_bytes_url_y_clave(self):
        self.assertTrue(any("sha256 no válido" in m for m in self.alterada("sha256", "abc")))
        self.assertTrue(any("bytes" in m for m in self.alterada("bytes", 0)))
        self.assertTrue(any("origen_url" in m for m in self.alterada("origen_url", "https://otro.es/x.json")))
        self.assertTrue(any("clave" in m for m in self.alterada("clave", "arc-e/fuentes/x_abcdef123456.json")))

    def test_control_negativo_andalucia_2026_05_se_detecta(self):
        self.assertTrue(any("Andalucía 2026-05" in m for m in self.alterada("nueva", None)))

    def test_control_negativo_clave_repetida(self):
        fuentes = {k: dict(v) for k, v in self.fuentes.items()}
        a, b = sorted(entradas(fuentes))[:2]
        fuentes[b]["clave"] = fuentes[a]["clave"]
        self.assertTrue(any("repetida" in m for m in defectos(fuentes, self.man)))


if __name__ == "__main__":
    unittest.main()
