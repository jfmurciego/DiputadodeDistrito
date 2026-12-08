# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: test T-231, estado operativo con muchas ejecuciones a la vez
VERSIÓN: 1.0.0
FECHA: 2026-11-30
FUNCIÓN: con git real (remoto bare local), más ejecuciones simultáneas que intentos: todas terminan y ninguna pierde su producto.
ANTERIOR: ninguna (fichero nuevo)
"""
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from herramientas import persistir_estado_operativo_compartido as p


def git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, check=True, text=True, capture_output=True).stdout.strip()


def preparar(td):
    td = Path(td)
    git(td, "init", "-q", "--bare", "-b", "main", "remoto.git")
    sem = td / "sem"
    sem.mkdir()
    git(sem, "init", "-q", "-b", "main")
    git(sem, "config", "user.email", "t@t")
    git(sem, "config", "user.name", "t")
    (sem / "estado").mkdir()
    (sem / "estado" / "base.txt").write_text("base\n")
    git(sem, "add", ".")
    git(sem, "commit", "-qm", "base")
    git(sem, "push", "-q", str(td / "remoto.git"), "main")
    return td


def clonar(td, nombre):
    d = Path(td) / nombre
    git(td, "clone", "-q", str(Path(td) / "remoto.git"), nombre)
    return d


def aplicar(nombre):
    def _ap(root, _attempt):
        (root / "estado" / f"{nombre}.txt").write_text(f"{nombre}\n")
    return _ap


def persistir(root, nombre, **kw):
    return p.persist_rederived_tree(
        root_dir=root, target_branch="main", paths=["estado"], commit_message=f"estado {nombre}",
        apply=aplicar(nombre), backoff=lambda _a: 0.0, **kw)


def productos(td):
    ver = Path(td) / "ver"
    git(td, "clone", "-q", str(Path(td) / "remoto.git"), "ver")
    return sorted(f.stem for f in (ver / "estado").glob("*.txt") if f.stem != "base")


class CarreraEstado(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch("herramientas.registrar_en_main.anadir_catalogo_procedencia")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_rivales_adelantan_mas_veces_que_los_intentos(self):
        # 6 rivales empujan justo antes de cada push de la ejecución con solo 3 intentos: sin plazo, PUSH_RECHAZADO.
        with tempfile.TemporaryDirectory() as td:
            td = preparar(td)
            yo = clonar(td, "yo")
            rival = clonar(td, "rival")
            git(rival, "config", "user.email", "r@r")
            git(rival, "config", "user.name", "r")
            n = [0]
            tope = [6]

            def rivaliza(_attempt):
                if n[0] < tope[0]:
                    n[0] += 1
                    git(rival, "pull", "-q", "origin", "main")
                    (rival / "estado" / f"rival{n[0]}.txt").write_text("r\n")
                    git(rival, "add", "estado")
                    git(rival, "commit", "-qm", f"rival {n[0]}")
                    git(rival, "push", "-q", "origin", "HEAD:main")

            with self.assertRaises(RuntimeError) as err:
                persistir(clonar(td, "sin_plazo"), "sin_plazo", max_attempts=3, before_push=rivaliza)
            self.assertIn("PUSH_RECHAZADO_TRAS_3", str(err.exception))
            tope[0] = n[0] + 6
            res = persistir(yo, "yo", max_attempts=3, max_seconds=60, before_push=rivaliza)
            self.assertTrue(res.changed)
            self.assertGreater(res.attempt, 3)
            self.assertEqual(productos(td), sorted([f"rival{i}" for i in range(1, n[0] + 1)] + ["yo"]))

    def test_plazo_agotado_sigue_fallando_cerrado(self):
        with tempfile.TemporaryDirectory() as td:
            td = preparar(td)
            rival = clonar(td, "rival")
            git(rival, "config", "user.email", "r@r")
            git(rival, "config", "user.name", "r")
            k = [0]

            def rivaliza(_attempt):
                k[0] += 1
                git(rival, "pull", "-q", "origin", "main")
                (rival / "estado" / f"r{k[0]}.txt").write_text("r\n")
                git(rival, "add", "estado")
                git(rival, "commit", "-qm", "r")
                git(rival, "push", "-q", "origin", "HEAD:main")

            reloj = iter([0.0, 0.0, 1.0, 2.0, 100.0, 100.0, 100.0, 100.0])
            with mock.patch.object(p.time, "monotonic", side_effect=lambda: next(reloj)):
                with self.assertRaises(RuntimeError) as err:
                    persistir(clonar(td, "yo"), "yo", max_attempts=2, max_seconds=10, before_push=rivaliza)
            self.assertIn("PUSH_RECHAZADO_TRAS_2", str(err.exception))

    def test_ocho_ejecuciones_simultaneas_con_tres_intentos(self):
        with tempfile.TemporaryDirectory() as td:
            td = preparar(td)
            nombres = [f"t{i}" for i in range(8)]
            errores = []

            def run(nombre):
                try:
                    persistir(clonar(td, nombre), nombre, max_attempts=3, max_seconds=120)
                except Exception as exc:  # pragma: no cover
                    errores.append((nombre, repr(exc)))

            hilos = [threading.Thread(target=run, args=(n,)) for n in nombres]
            for h in hilos:
                h.start()
            for h in hilos:
                h.join()
            self.assertEqual(errores, [])
            self.assertEqual(productos(td), sorted(nombres))


if __name__ == "__main__":
    unittest.main()
