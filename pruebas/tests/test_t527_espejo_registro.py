"""T-527 (E-1 de T-509): el espejo de los productos del registro del visor lista N de N objetos y falla si falta uno.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.3 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_t527_espejo_registro_v1.0.2_20261218.py
CAMBIOS 1.0.3 (M-A7-03, auditoría 18-12): `RegistroReal` (el registro VIVO de 497 productos, ~50 s; 2 de los 20 rojos de `main` en 14 días) pasa a `test_t527_espejo_registro_vivo` (solo con DDD_ESTADO_VIVO=1). Aquí lo sustituye `RegistroCongelado`: las mismas tres comprobaciones sobre un subconjunto REAL de 10 productos con sha256 en `fixtures/espejo_registro_congelado/MANIFEST.json`.

(1) Registro congelado (el vivo está en test_t527_espejo_registro_vivo): el espejo tiene exactamente las entradas del registro, contadas desde el propio fichero y sin número fijo (T-746d; antes 481→483→487 se rompía con cada P00/P40).
(2) Repositorio temporal con los N blobs: ensayo = 0, árbol y commit deterministas, sin referencia; cada objeto pasa `git cat-file -e`.
(3) Control negativo: con un blob ausente falla y nombra el objeto. (4) `--ref` crea solo una referencia local bajo refs/ddd/.
(5) `traer` repone el ausente desde un `gh` de prueba y rechaza un contenido con otro sha256.
Los blobs de la prueba son literales (contenido conocido), no recalculados con el código bajo prueba: sus sha git están fijados abajo.
"""
import collections
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import espejo_registro_productos as esp  # noqa: E402

# `printf 'uno\n' | git hash-object --stdin` y equivalentes (salida del git de la sesión, no calculada con el código bajo prueba).
CONTENIDOS = {b"uno\n": "e43848767ec2d4a55daa5e73115631ee1b651ef7", b"dos\n": "4723a1ba8df59360ed5f5cb86a34cc8ad08dca31",
              b"tres\n": "ce755dda333caeef57e3b0827320ff48adb8d8ce"}


def _git(repo, *a, **k):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, check=True, **k)


CONGELADO = Path(__file__).resolve().parent / "fixtures/espejo_registro_congelado"


def _registro_congelado() -> Path:
    """Registro de la fixture (subconjunto real de 10 productos), con su sha256 verificado contra el MANIFEST.json."""
    man = json.loads((CONGELADO / "MANIFEST.json").read_text(encoding="utf-8"))
    for nombre, sha256 in man["ficheros"].items():
        if hashlib.sha256((CONGELADO / nombre).read_bytes()).hexdigest() != sha256:
            raise RuntimeError(f"fixture congelada alterada: {nombre}")
    return CONGELADO / "publicaciones_visor.json"


def _productos_del_registro():
    """Los productos tal como están en el fichero del registro congelado (lectura directa, sin pasar por el espejo)."""
    return json.loads(_registro_congelado().read_text(encoding="utf-8"))["products"]


class RegistroCongelado(unittest.TestCase):
    """Invariante sin cifra fija (T-746d): el espejo tiene las mismas entradas que el registro del que deriva, contadas desde el propio fichero (congelado, M-A7-03)."""

    def test_espejo_lista_las_mismas_entradas_que_el_registro(self):
        productos = _productos_del_registro()
        objetos = esp.leer_objetos(_registro_congelado())
        self.assertGreater(len(productos), 0)
        self.assertEqual(len(objetos), len(productos))
        self.assertEqual(sorted((o["id"], o["blob_sha"]) for o in objetos), sorted((p["id"], p["blob_sha"]) for p in productos))
        self.assertEqual(collections.Counter(o["kind"] for o in objetos), collections.Counter(p["kind"] for p in productos))
        # suelo por tipo, sin cifra: ningún tipo esperado puede faltar a la vez en el registro y en el espejo
        for tipo in ("canonical_m06", "canonical_m08", "static"):
            self.assertGreaterEqual(sum(1 for p in productos if p["kind"] == tipo), 1, tipo)
            self.assertGreaterEqual(sum(1 for o in objetos if o["kind"] == tipo), 1, tipo)

    def test_arbol_del_registro_tiene_una_entrada_por_producto(self):
        """El árbol (git mktree --missing, sin los blobs) del registro: `comprobar_arbol` solo se queja de que los blobs no están en este repo."""
        objetos = esp.leer_objetos(_registro_congelado())
        with tempfile.TemporaryDirectory() as d:
            _git(d, "init", "-q")
            lineas = "".join(f"100644 blob {o['blob_sha']}\t{o['id']}\n" for o in sorted(objetos, key=lambda o: o["id"]))
            arbol = _git(d, "mktree", "--missing", input=lineas.encode()).stdout.decode().strip()
            commit = _git(d, "commit-tree", arbol, "-m", "t", env={**os.environ, **esp._ENTORNO_COMMIT}).stdout.decode().strip()
            errores = esp.comprobar_arbol(Path(d), commit, objetos)
            self.assertEqual(len(errores), len(objetos))  # uno por blob ausente del repositorio vacío, ninguno por id, blob_sha o recuento
            self.assertTrue(all("cat-file" in e for e in errores), errores[:2])

    def test_ensayo_sin_objetos_falla_y_los_nombra(self):
        productos = _productos_del_registro()
        with tempfile.TemporaryDirectory() as d:
            _git(d, "init", "-q")
            self.assertEqual(esp.ejecutar(_registro_congelado(), Path(d)), 1)
            faltan = esp.faltan(Path(d), esp.leer_objetos(_registro_congelado()))
            self.assertEqual(sorted(o["id"] for o in faltan), sorted(p["id"] for p in productos))


class Espejo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "r"
        self.repo.mkdir()
        _git(self.repo, "init", "-q")
        self.nombres = {}
        for i, (c, _sha) in enumerate(CONTENIDOS.items()):
            sha = _git(self.repo, "hash-object", "-w", "--stdin", input=c).stdout.decode().strip()
            self.assertEqual(sha, _sha)
            self.nombres[f"m06-t-{i}"] = (sha, c)
        self.registro = Path(self.tmp.name) / "reg.json"
        self._escribir(self.nombres)

    def _escribir(self, nombres):
        import hashlib
        prods = [{"id": i, "blob_sha": s, "sha256": hashlib.sha256(c).hexdigest(), "repository": "o/r", "kind": "canonical_m06"}
                 for i, (s, c) in nombres.items()]
        self.registro.write_text(json.dumps({"schema": "x", "products": prods, "ensembles": []}), encoding="utf-8")

    def test_ensayo_n_de_n_sin_referencia_y_determinista(self):
        self.assertEqual(esp.ejecutar(self.registro, self.repo), 0)
        objs = esp.leer_objetos(self.registro)
        a = esp.construir(self.repo, objs)
        b = esp.construir(self.repo, list(reversed(objs)))
        self.assertEqual(a, b)
        self.assertEqual(esp.comprobar_arbol(self.repo, a[1], objs), [])
        self.assertEqual(_git(self.repo, "for-each-ref").stdout, b"")
        self.assertEqual(_git(self.repo, "rev-list", "--parents", "-n1", a[1]).stdout.decode().split(), [a[1]])

    def test_falla_si_falta_un_objeto(self):
        ausente = "0" * 39 + "1"
        self.nombres["m08-falta"] = (ausente, b"x")
        self._escribir(self.nombres)
        objs = esp.leer_objetos(self.registro)
        self.assertEqual([o["blob_sha"] for o in esp.faltan(self.repo, objs)], [ausente])
        self.assertEqual(esp.ejecutar(self.registro, self.repo), 1)

    def test_arbol_con_un_objeto_de_mas_o_de_menos_falla(self):
        objs = esp.leer_objetos(self.registro)
        _, commit = esp.construir(self.repo, objs)
        self.assertEqual(esp.comprobar_arbol(self.repo, commit, objs), [])
        de_menos = esp.comprobar_arbol(self.repo, commit, objs[:-1])  # el árbol tiene uno que el registro ya no lista
        self.assertTrue(de_menos and "entradas" in de_menos[-1], de_menos)
        extra = {"id": "m08-extra", "blob_sha": "0" * 39 + "2", "kind": "canonical_m08"}
        de_mas = esp.comprobar_arbol(self.repo, commit, objs + [extra])  # el registro lista uno que el árbol no tiene
        self.assertTrue(any("m08-extra" in e for e in de_mas), de_mas)

    def test_ref_local_solo_bajo_refs_ddd(self):
        self.assertEqual(esp.ejecutar(self.registro, self.repo, ref="refs/ddd/productos"), 0)
        self.assertIn("refs/ddd/productos", _git(self.repo, "for-each-ref", "--format=%(refname)").stdout.decode())
        with self.assertRaises(esp.EspejoError):
            esp.construir(self.repo, esp.leer_objetos(self.registro), ref="refs/heads/main")

    def test_registro_con_ids_o_blobs_repetidos_se_rechaza(self):
        prods = json.loads(self.registro.read_text())["products"]
        for malo in ({**prods[0], "id": prods[1]["id"]}, {**prods[0], "id": "a/b"}):
            self.registro.write_text(json.dumps({"products": [prods[0], malo]}))
            with self.assertRaises(esp.EspejoError):
                esp.leer_objetos(self.registro)

    def test_traer_repone_el_ausente_y_rechaza_otro_contenido(self):
        sha, c = self.nombres["m06-t-0"]
        otro = Path(self.tmp.name) / "r2"
        otro.mkdir()
        _git(otro, "init", "-q")
        objs = [o for o in esp.leer_objetos(self.registro) if o["blob_sha"] == sha]
        for contenido, esperado in ((c, []), (b"otro\n", "sha256")):
            gh = Path(self.tmp.name) / "gh.py"
            gh.write_text(f"import sys\nsys.stdout.buffer.write({contenido!r})\n")
            errs = esp.traer(otro, objs, gh=(sys.executable, str(gh)))
            if esperado:
                self.assertTrue(errs and esperado in errs[0])
            else:
                self.assertEqual(errs, [])
                self.assertTrue(esp.existe(otro, sha))


if __name__ == "__main__":
    unittest.main()
