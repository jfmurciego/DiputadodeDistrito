# -*- coding: utf-8 -*-
"""T-573: el producto territorial completo de una 00 y su auditoría se conservan en R2 y el localizador los lee de ahí.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: criterio de PR-1 de T-573: con el artefacto de Actions borrado, el localizador encuentra la copia de R2, verifica
su SHA-256 y falla cerrado (45) si no coincide. R2 simulado en un directorio y API de Actions simulada: sin red ni claves.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import herramientas.localizar_artefacto_durable as localizador
from herramientas.almacen_m06_r2 import conservar
from herramientas.localizar_artefacto_durable import (
    R2NoExiste,
    EXIT_DIGEST,
    EXIT_NOT_FOUND,
    LocationError,
    fetch,
    locate,
    nombre_estado_de_auditoria,
    sha_auditoria_en_manifiesto,
)

REPO = "o/r"
RUN = 40999000111
ESTADO = f"ddd-state-{RUN}-M06"
AUDIT = f"ddd-audit-{RUN}"


def _zip(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for path, data in members.items():
            zf.writestr(path, data)
    return buf.getvalue()


ESTADO_ZIP = _zip({"run/CHAIN_STATE.json": b'{"completed_stage": 6}', "cache/m06.geojson": b"x", "sources/p.zip": b"s"})
AUDIT_ZIP = _zip({"production_status.json": b'{"status": "OK"}'})
# Valores esperados escritos a mano: la clave es la forma aprobada en el diseño (#1078), no la que calcula el código.
SHA_ESTADO = hashlib.sha256(ESTADO_ZIP).hexdigest()
SHA_AUDIT = hashlib.sha256(AUDIT_ZIP).hexdigest()
CLAVE_ESTADO = f"arc-p/m06/ddd-state-{RUN}-M06_{SHA_ESTADO[:12]}.zip"
CLAVE_AUDIT = f"arc-p/m06/ddd-audit-{RUN}_{SHA_AUDIT[:12]}.zip"
CLAVE_MANIFIESTO = f"arc-p/m06/ddd-state-{RUN}-M06_{SHA_ESTADO[:12]}.json"


class R2Dir:
    """R2 simulado en un directorio: objeto + su metadato sha256, como `r2_cliente` (head devuelve el metadato)."""

    def __init__(self, root: Path):
        self.root = root
        self.subidas: list[str] = []

    def _p(self, k: str) -> Path:
        return self.root / k

    def sha(self, k: str):
        m = self._p(k).with_name(self._p(k).name + ".sha256")
        return m.read_text() if m.is_file() else None

    def subir(self, k: str, ruta: Path, h: str, run=None, condicion=None) -> None:
        if condicion == "*" and self._p(k).exists():
            raise RuntimeError(f"R2_ESCRITURA_CONCURRENTE: {k}")
        self._p(k).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ruta, self._p(k))
        self._p(k).with_name(self._p(k).name + ".sha256").write_text(h)
        self.subidas.append(k)

    def download(self, k: str, target: Path) -> None:
        if not self._p(k).is_file():
            raise R2NoExiste(f"NoSuchKey {k}")
        shutil.copyfile(self._p(k), target)


def _actions(vivos: bool, digest_estado: str = SHA_ESTADO):
    arts = [{"id": 11, "name": ESTADO, "expired": not vivos, "digest": f"sha256:{digest_estado}"},
            {"id": 12, "name": AUDIT, "expired": not vivos, "digest": f"sha256:{SHA_AUDIT}"}]
    bytes_por_id = {11: ESTADO_ZIP, 12: AUDIT_ZIP}

    def api(path: str):
        if path.startswith(f"repos/{REPO}/actions/runs/{RUN}/artifacts"):
            return {"artifacts": arts if vivos else []}  # borrado: Actions ya no lo lista
        if path.startswith(f"repos/{REPO}/releases"):
            return []
        raise AssertionError(path)

    def download(path: str, target: Path, release_asset: bool) -> None:
        if not vivos:
            raise AssertionError("no debe bajar de Actions un artefacto borrado")
        target.write_bytes(bytes_por_id[int(path.split("/")[-2])])

    return api, download


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.r2 = R2Dir(self.tmp / "bucket")

    def _conservar(self, **kw):
        api, download = _actions(vivos=True, **kw)
        with redirect_stdout(io.StringIO()) as out:
            res = conservar(REPO, RUN, ESTADO, AUDIT, self.tmp / "out", api=api, download=download,
                            r2_sha=self.r2.sha, r2_subir=self.r2.subir, territorio="nac51", edicion="2025", commit="abc")
        return res, out.getvalue()


class ConservarTests(Base):
    def test_sube_estado_auditoria_y_manifiesto_con_el_digest_de_actions(self):
        (manifiesto, fallos), _ = self._conservar()
        self.assertEqual(0, fallos)
        self.assertEqual([CLAVE_ESTADO, CLAVE_AUDIT, CLAVE_MANIFIESTO], self.r2.subidas)
        self.assertEqual(ESTADO_ZIP, (self.r2.root / CLAVE_ESTADO).read_bytes())
        self.assertEqual(SHA_ESTADO, self.r2.sha(CLAVE_ESTADO))
        m = json.loads((self.r2.root / CLAVE_MANIFIESTO).read_text())
        self.assertEqual({"artifact_name": AUDIT, "artifact_id": 12, "sha256": SHA_AUDIT, "bytes": len(AUDIT_ZIP),
                          "r2_key": CLAVE_AUDIT}, m["auditoria"])
        self.assertEqual((RUN, "nac51", SHA_ESTADO), (m["run_id"], m["territorio"], m["estado"]["sha256"]))

    def test_segunda_vez_no_resube(self):
        self._conservar()
        self.r2.subidas.clear()
        (_, fallos), out = self._conservar()
        self.assertEqual((0, []), (fallos, self.r2.subidas))
        self.assertIn("ya estaba", out)

    def test_bytes_distintos_del_digest_de_actions_fallan_y_no_suben(self):
        (manifiesto, fallos), out = self._conservar(digest_estado="0" * 64)
        self.assertIsNone(manifiesto)
        self.assertEqual(1, fallos)
        self.assertIn("CONSERVAR_DIGEST_DISTINTO", out)
        self.assertNotIn(CLAVE_ESTADO, self.r2.subidas)
        self.assertNotIn(CLAVE_MANIFIESTO, self.r2.subidas)

    def test_clave_ocupada_con_otro_sha_falla_sin_pisar(self):
        (self.r2.root / CLAVE_ESTADO).parent.mkdir(parents=True)
        (self.r2.root / CLAVE_ESTADO).write_bytes(b"otro")
        (self.r2.root / (CLAVE_ESTADO + ".sha256")).write_text("1" * 64)
        (manifiesto, fallos), out = self._conservar()
        self.assertIsNone(manifiesto)
        self.assertIn("R2_CLAVE_OCUPADA", out)
        self.assertEqual(b"otro", (self.r2.root / CLAVE_ESTADO).read_bytes())

    def test_sin_artefacto_vivo_no_conserva(self):
        api, download = _actions(vivos=False)
        with redirect_stdout(io.StringIO()):
            manifiesto, fallos = conservar(REPO, RUN, ESTADO, AUDIT, self.tmp / "out", api=api, download=download,
                                           r2_sha=self.r2.sha, r2_subir=self.r2.subir)
        self.assertEqual((None, 2), (manifiesto, fallos))
        self.assertEqual([], self.r2.subidas)


class LocalizarConActionsBorradoTests(Base):
    def setUp(self):
        super().setUp()
        self._conservar()
        self.api, self.download = _actions(vivos=False)

    def _fetch(self, name, sha):
        loc = locate(REPO, RUN, name, sha, api=self.api, r2_head=self.r2.sha)
        return fetch(loc, self.tmp / "dl", extract=True, download=self.download, r2=self.r2.download)

    def test_el_localizador_sirve_el_estado_desde_r2_verificado(self):
        res = self._fetch(ESTADO, SHA_ESTADO)
        self.assertEqual(("r2", CLAVE_ESTADO, SHA_ESTADO), (res["source"], res["r2_key"], res["artifact_sha256"]))
        self.assertEqual({"completed_stage": 6}, json.loads((self.tmp / "dl/run/CHAIN_STATE.json").read_text()))

    def test_un_byte_alterado_en_r2_sale_con_45(self):
        obj = self.r2.root / CLAVE_ESTADO
        datos = bytearray(obj.read_bytes())
        datos[-1] ^= 1
        obj.write_bytes(bytes(datos))
        with self.assertRaises(LocationError) as ctx:
            self._fetch(ESTADO, SHA_ESTADO)
        self.assertEqual(EXIT_DIGEST, ctx.exception.code)
        self.assertFalse((self.tmp / "dl/run/CHAIN_STATE.json").exists())

    def test_sin_copia_en_r2_sale_con_44_como_hoy(self):
        with self.assertRaises(LocationError) as ctx:
            locate(REPO, RUN, ESTADO, "2" * 64, api=self.api, r2_head=self.r2.sha)
        self.assertEqual(EXIT_NOT_FOUND, ctx.exception.code)

    def test_la_auditoria_se_ata_al_sha_del_estado_por_el_manifiesto(self):
        self.assertEqual(ESTADO, nombre_estado_de_auditoria(AUDIT, RUN))
        sha = sha_auditoria_en_manifiesto(ESTADO, SHA_ESTADO, AUDIT, self.r2.download, self.tmp)
        self.assertEqual(SHA_AUDIT, sha)
        res = self._fetch(AUDIT, sha)
        self.assertEqual("r2", res["source"])
        self.assertTrue((self.tmp / "dl/production_status.json").is_file())

    def test_manifiesto_de_otro_estado_falla_cerrado(self):
        with self.assertRaises(LocationError) as ctx:
            sha_auditoria_en_manifiesto(ESTADO, SHA_ESTADO, f"ddd-audit-{RUN}-ns", self.r2.download, self.tmp)
        self.assertEqual(EXIT_DIGEST, ctx.exception.code)
        manifiesto = self.r2.root / CLAVE_MANIFIESTO
        m = json.loads(manifiesto.read_text())
        m["estado"]["sha256"] = "3" * 64
        manifiesto.write_text(json.dumps(m))
        with self.assertRaises(LocationError) as ctx:
            sha_auditoria_en_manifiesto(ESTADO, SHA_ESTADO, AUDIT, self.r2.download, self.tmp)
        self.assertEqual(EXIT_DIGEST, ctx.exception.code)

    def test_sin_manifiesto_se_adopta_el_digest_como_antes(self):
        (self.r2.root / CLAVE_MANIFIESTO).unlink()
        self.assertIsNone(sha_auditoria_en_manifiesto(ESTADO, SHA_ESTADO, AUDIT, self.r2.download, self.tmp))

    def _manifiesto_con(self, m) -> int:
        (self.r2.root / CLAVE_MANIFIESTO).write_text(json.dumps(m))
        with self.assertRaises(LocationError) as ctx:
            sha_auditoria_en_manifiesto(ESTADO, SHA_ESTADO, AUDIT, self.r2.download, self.tmp)
        return ctx.exception.code

    def test_manifiesto_incompleto_sale_con_45(self):
        bueno = json.loads((self.r2.root / CLAVE_MANIFIESTO).read_text())
        for sha in (None, "", "xyz", "A" * 63):
            m = json.loads(json.dumps(bueno))
            if sha is None:
                del m["auditoria"]["sha256"]
            else:
                m["auditoria"]["sha256"] = sha
            self.assertEqual(EXIT_DIGEST, self._manifiesto_con(m), sha)
        for m in ([], "texto", {"estado": "x", "auditoria": bueno["auditoria"]}, {"estado": bueno["estado"], "auditoria": [1]},
                  {"estado": bueno["estado"]}):
            self.assertEqual(EXIT_DIGEST, self._manifiesto_con(m), m)
        (self.r2.root / CLAVE_MANIFIESTO).write_text("{no json")
        with self.assertRaises(LocationError) as ctx:
            sha_auditoria_en_manifiesto(ESTADO, SHA_ESTADO, AUDIT, self.r2.download, self.tmp)
        self.assertEqual(EXIT_DIGEST, ctx.exception.code)

    def test_error_de_r2_distinto_de_404_falla_cerrado(self):
        def caido(k, target):
            raise subprocess.CalledProcessError(255, "aws s3 cp", stderr="InvalidAccessKeyId")
        with self.assertRaises(LocationError) as ctx:
            sha_auditoria_en_manifiesto(ESTADO, SHA_ESTADO, AUDIT, caido, self.tmp)
        self.assertEqual(EXIT_NOT_FOUND, ctx.exception.code)
        def red(k, target):
            raise TimeoutError("timeout")
        with self.assertRaises(LocationError):
            sha_auditoria_en_manifiesto(ESTADO, SHA_ESTADO, AUDIT, red, self.tmp)

    def test_objeto_de_r2_sin_metadato_sha256_no_se_sirve(self):
        (self.r2.root / (CLAVE_ESTADO + ".sha256")).unlink()
        with self.assertRaises(LocationError) as ctx:
            locate(REPO, RUN, ESTADO, SHA_ESTADO, api=self.api, r2_head=self.r2.sha)
        self.assertEqual(EXIT_NOT_FOUND, ctx.exception.code)

    def test_conservar_no_pisa_un_objeto_sin_metadato(self):
        (self.r2.root / (CLAVE_ESTADO + ".sha256")).unlink()
        self.r2.subidas.clear()
        (manifiesto, fallos), out = self._conservar()
        self.assertIsNone(manifiesto)
        self.assertIn("R2_ESCRITURA_CONCURRENTE", out)
        self.assertNotIn(CLAVE_ESTADO, self.r2.subidas)


class MainTests(Base):
    """Por la línea de órdenes, como la llamará la puerta: Actions borrado, R2 simulado."""

    def setUp(self):
        super().setUp()
        self._conservar()
        api, download = _actions(vivos=False)
        env = mock.patch.dict(os.environ, {"R2_BUCKET": "b", "R2_ACCOUNT_ID": "a"})
        for p in (env, mock.patch.object(localizador, "gh_api", api), mock.patch.object(localizador, "gh_download", download),
                  mock.patch.object(localizador, "r2_download", self.r2.download),
                  mock.patch("herramientas.archivar_artefactos_r2.r2_cliente", lambda b, a: (self.r2.sha, self.r2.subir)),
                  mock.patch.object(localizador, "cargar_indice", lambda: {})):
            p.start()
            self.addCleanup(p.stop)

    def _main(self, *extra):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = localizador.main(["--repo", REPO, "--run-id", str(RUN), "--name", AUDIT, *extra])
        return code, out.getvalue(), err.getvalue()

    def test_auditoria_con_estado_sha256_se_sirve_desde_r2(self):
        code, out, _ = self._main("--estado-sha256", SHA_ESTADO, "--out-dir", str(self.tmp / "dl"), "--extract")
        self.assertEqual(0, code)
        res = json.loads(out)
        self.assertEqual(("r2", SHA_AUDIT, CLAVE_AUDIT), (res["source"], res["artifact_sha256"], res["r2_key"]))
        self.assertTrue((self.tmp / "dl/production_status.json").is_file())

    def test_manifiesto_incompleto_por_main_sale_con_45(self):
        m = json.loads((self.r2.root / CLAVE_MANIFIESTO).read_text())
        m["auditoria"]["sha256"] = ""
        (self.r2.root / CLAVE_MANIFIESTO).write_text(json.dumps(m))
        code, _, err = self._main("--estado-sha256", SHA_ESTADO)
        self.assertEqual(EXIT_DIGEST, code)
        self.assertIn("SHA-256 válido", err)

    def test_sha256_que_contradice_el_manifiesto_sale_con_45(self):
        code, _, _ = self._main("--estado-sha256", SHA_ESTADO, "--sha256", "5" * 64)
        self.assertEqual(EXIT_DIGEST, code)

    def test_estado_sha256_sin_r2_configurado_falla_con_mensaje(self):
        with mock.patch.dict(os.environ, {"R2_BUCKET": "", "R2_ACCOUNT_ID": ""}):
            code, _, err = self._main("--estado-sha256", SHA_ESTADO)
        self.assertEqual(EXIT_NOT_FOUND, code)
        self.assertIn("exige R2 configurado", err)


class ArtefactoVivoTests(Base):
    def test_con_el_artefacto_vivo_se_usa_actions_como_hoy(self):
        self._conservar()
        api, _ = _actions(vivos=True)
        loc = locate(REPO, RUN, ESTADO, SHA_ESTADO, api=api, r2_head=self.r2.sha)
        self.assertEqual(("actions", f"repos/{REPO}/actions/artifacts/11/zip"), (loc["source"], loc["download_path"]))

    def test_artefacto_vivo_que_contradice_la_acreditacion_bloquea_aunque_r2_lo_tenga(self):
        self._conservar()
        api, _ = _actions(vivos=True, digest_estado="4" * 64)
        with self.assertRaises(LocationError) as ctx:
            locate(REPO, RUN, ESTADO, SHA_ESTADO, api=api, r2_head=self.r2.sha)
        self.assertEqual(EXIT_DIGEST, ctx.exception.code)


if __name__ == "__main__":
    unittest.main()
