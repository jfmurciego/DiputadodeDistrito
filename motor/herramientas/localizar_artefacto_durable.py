#!/usr/bin/env python3
"""Localiza un artefacto acreditado en GitHub Actions o, si caducó, en su release draft.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.4.1
CAMBIOS: 1.4.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Localización durable de artefactos acreditados (R2 primero)
FECHA: 2026-12-07
ESTADO: candidato
QUÉ HACE: dado run, nombre y SHA-256 acreditados, devuelve el artefacto vivo de Actions o su
copia en la release draft `almacen-m06-<territorio>-<run>` (asset `<nombre>-<id>.zip`), y
opcionalmente lo descarga y lo extrae. Solo acepta bytes cuyo SHA-256 coincide.
CAMBIOS: 1.4.0 (T-598b, D-256): con SHA-256 acreditado, R2 configurado y `--out-dir`, prueba antes el producto de R2 con esa
identidad (motor/herramientas/producto_r2.py: `ci-productos/territorial/<run>/<nombre>.tar.gz` y, si caducó, la copia de `conservar`
`arc-p/m06/<nombre>_<id12>.tar.gz`); identidad distinta = 45; ausente = lo de siempre (Actions, copia .zip, release). El manifiesto
de estado del esquema 2.0 lleva las mismas claves que el 1.0, así que `--estado-sha256` sirve para los dos.
CAMBIOS: 1.3.3 (T-721): `gh_download` de un artefacto de Actions pasa por `descargar_artefacto.descargar_zip` (cuota reintentada con tope; sin respaldo propio: aquí R2 ya se probó antes). Las releases, igual.
CAMBIOS: 1.3.2 (T-717): `r2_download` usa `aws_r2.ejecutar` (timeouts y reintentos acotados; un aws colgado ya no agota el job). El resto, idéntico.
CAMBIOS: 1.3.1 (T-695): `_locate` pide el artefacto con `?name=` (exacto) y no las 100 primeras del run: con más de 100 artefactos
no lo veía y caía a R2/release como si hubiera caducado. Sin cambio de contrato (varios vivos = 44 como antes).
CAMBIOS: 1.3.0 (T-573, PR-1): con SHA-256 acreditado y R2 configurado, si el artefacto de Actions no está vivo se prueba la clave
determinista `arc-p/m06/<nombre>_<sha12>.zip` (la que deja `almacen_m06_r2.py conservar`) antes de la release; sin índice. Con el
artefacto vivo, Actions como antes. `--estado-sha256` ata la auditoría al manifiesto del estado en R2: manifiesto que no casa,
incompleto o ilegible = 45; error de R2 distinto de «no existe» = 44; sin R2 configurado = error.
CAMBIOS: 1.2.0 (T-443, D-188): una entrada del índice con `clave_anterior` (ruta vieja, transición al árbol nuevo de R2) añade esa clave
como primer respaldo (fuente `r2`) antes de Actions y la release; mismas comprobaciones de SHA-256. Sin `clave_anterior`, como 1.1.0.
CAMBIOS: 1.1.0 (T-302): lee PRIMERO de R2 (arc-p/m06/, índice motor/orchestracion/almacen_m06_r2.json, sha256 verificado)
y, si la entrada no existe, R2 no está configurado o sus bytes no valen, cae a Actions y a la release draft como
antes («R2 primero» vale dentro de esta herramienta; la puerta solo la invoca con el artefacto de Actions
caducado o ausente). Un objeto de R2 alterado nunca se acepta. 1.0.0: herramienta nueva.
MOTIVO: los artefactos de Actions caducan a los 14–30 días y los M06 certificados dejaban de
ser reutilizables aunque sus bytes estuvieran conservados en releases.
ANTERIOR: archivo/legacy/herramientas/localizar_artefacto_durable_v1.3.3_20261204.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import quote
from typing import Callable
_RAIZ_T717 = str(__import__("pathlib").Path(__file__).resolve().parents[1])
if _RAIZ_T717 not in __import__("sys").path:
    __import__("sys").path.insert(0, _RAIZ_T717)
try:  # T-717: aws con timeouts; copiada sin el paquete (tests, runners), el módulo vecino
    from herramientas import aws_r2  # noqa: E402
except ImportError:
    import aws_r2  # noqa: E402

SCHEMA = "ddd.durable-artifact-location/1.0"
RELEASE_PREFIX = "almacen-m06-"
EXIT_NOT_FOUND = 44
EXIT_DIGEST = 45
PREFIJO_M06 = "arc-p/m06/"

INDICE_R2 = Path(__file__).resolve().parents[2] / "motor/orchestracion" / "almacen_m06_r2.json"

Api = Callable[[str], object]
Download = Callable[[str, Path, bool], None]
R2Download = Callable[[str, Path], None]


class LocationError(RuntimeError):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code


class R2NoExiste(OSError):
    """La clave no existe en R2 (404/NoSuchKey). Cualquier otro error de R2 se propaga como tal."""


class DigestContradicho(LocationError):
    """El artefacto vivo de Actions contradice la acreditación: bloquea, sin buscar copias."""


def clave_determinista(name: str, sha256: str) -> str:
    """Clave R2 del ZIP de un artefacto conservado (T-573): se deduce de (nombre, sha256), sin índice."""
    return f"{PREFIJO_M06}{name}_{sha256[:12]}.zip"


def clave_manifiesto(estado_name: str, estado_sha256: str) -> str:
    """Clave R2 del manifiesto que ata el estado M06 con su auditoría (T-573)."""
    return f"{PREFIJO_M06}{estado_name}_{estado_sha256[:12]}.json"


def nombre_estado_de_auditoria(audit_name: str, run_id: int) -> str:
    """``ddd-audit-<run>[-ns]`` → ``ddd-state-<run>-M06[-ns]`` (mismo sufijo, como los sube P20)."""
    base = f"ddd-audit-{run_id}"
    if not audit_name.startswith(base):
        raise LocationError(EXIT_NOT_FOUND, f"Nombre de auditoría inesperado: {audit_name}")
    return f"ddd-state-{run_id}-M06{audit_name[len(base):]}"


def sha_auditoria_en_manifiesto(estado_name: str, estado_sha256: str, audit_name: str, r2: "R2Download",
                                tmp: Path) -> str | None:
    """SHA-256 de la auditoría según el manifiesto del estado en R2. None solo si R2 dice que el manifiesto no existe
    (copias anteriores a T-573: se adopta el digest observado, como antes). Otro error de R2: 44. Manifiesto ilegible,
    incompleto, que no casa con el estado o sin un sha256 válido de la auditoría: 45."""
    estado_sha256 = _sha(estado_sha256)
    if estado_sha256 is None:
        raise LocationError(EXIT_DIGEST, "--estado-sha256 vacío")
    clave = clave_manifiesto(estado_name, estado_sha256)
    destino = tmp / "manifiesto_estado.json"
    try:
        destino.unlink(missing_ok=True)
        r2(clave, destino)
    except R2NoExiste:
        return None
    except (subprocess.CalledProcessError, OSError) as exc:
        raise LocationError(EXIT_NOT_FOUND, f"R2 no disponible al leer el manifiesto {clave}: {exc}") from exc
    try:
        m = json.loads(destino.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise LocationError(EXIT_DIGEST, f"Manifiesto del estado ilegible: {exc}") from exc
    estado = m.get("estado") if isinstance(m, dict) else None
    audit = m.get("auditoria") if isinstance(m, dict) else None
    if not isinstance(estado, dict) or not isinstance(audit, dict):
        raise LocationError(EXIT_DIGEST, f"Manifiesto del estado incompleto: {clave}")
    if estado.get("artifact_name") != estado_name or str(estado.get("sha256")).lower() != estado_sha256:
        raise LocationError(EXIT_DIGEST, f"El manifiesto no corresponde al estado acreditado: {estado_name}")
    if audit.get("artifact_name") != audit_name:
        raise LocationError(EXIT_DIGEST, f"El manifiesto del estado no registra la auditoría {audit_name}")
    sha = str(audit.get("sha256") or "").lower()
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise LocationError(EXIT_DIGEST, f"El manifiesto no trae un SHA-256 válido de la auditoría {audit_name}")
    return sha


def _sha(value: str | None) -> str | None:
    if value in (None, ""):
        return None  # sin acreditación previa: se adopta el digest observado
    value = str(value).removeprefix("sha256:").lower()
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise LocationError(EXIT_DIGEST, f"SHA-256 acreditado inválido: {value!r}")
    return value


def gh_api(path: str) -> object:
    out = subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def gh_download(path: str, target: Path, release_asset: bool) -> None:
    m = re.fullmatch(r"repos/([^/]+/[^/]+)/actions/artifacts/(\d+)/zip", path)
    if m and not release_asset:  # T-721: Actions por el envoltorio único (cuota con reintentos acotados)
        try:
            from herramientas import descargar_artefacto as _d
        except ImportError:
            import descargar_artefacto as _d
        r = _d.descargar_zip(m.group(1), m.group(2), str(target))
        if r.rc:
            raise subprocess.CalledProcessError(r.rc, "gh api", stderr=r.mensaje)
        return
    headers = ["-H", "Accept: application/octet-stream"] if release_asset else []
    with target.open("wb") as stream:
        subprocess.run(["gh", "api", *headers, path], check=True, stdout=stream)


def r2_configurado() -> bool:
    return bool(os.environ.get("R2_BUCKET") and os.environ.get("R2_ACCOUNT_ID"))


def r2_download(clave: str, target: Path) -> None:
    ep = f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com"
    p = aws_r2.ejecutar(["s3", "cp", f"s3://{os.environ['R2_BUCKET']}/{clave}", str(target), "--only-show-errors"], ep,
                        capture_output=True, text=True)  # T-717: timeouts y reintentos acotados
    if p.returncode != 0:
        if re.search(r"\(404\)|Not Found|NoSuchKey|does not exist", p.stderr or ""):
            raise R2NoExiste(f"NoSuchKey {clave}")
        raise subprocess.CalledProcessError(p.returncode, "aws s3 cp", stderr=p.stderr)


def cargar_indice(path: Path = INDICE_R2) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("objetos") or {}
    except (OSError, ValueError):
        return {}


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def locate(repo: str, run_id: int, name: str, sha256: str | None, *, api: Api = gh_api,
           r2_index: dict | None = None, r2_head: Callable[[str], str | None] | None = None) -> dict:
    """Como ``_locate`` pero, si ``r2_index`` trae una entrada del artefacto con el SHA-256 acreditado, la devuelve
    primero (source ``r2``) con el resto de fuentes como ``fallback``. Sin índice o sin entrada: Actions y release."""
    expected = _sha(sha256)
    for clave, e in sorted((r2_index or {}).items()):
        if str(e.get("run_id")) != str(run_id) or e.get("artifact_name") != name:
            continue
        digest = str(e.get("sha256") or "").lower()
        if not re.fullmatch(r"[0-9a-f]{64}", digest) or (expected is not None and digest != expected):
            continue
        try:
            fallback = _locate(repo, run_id, name, digest, api=api)
        except LocationError:
            fallback = None
        base = {"schema": SCHEMA, "source": "r2", "run_id": run_id, "artifact_name": name,
                "artifact_id": e.get("artifact_id"), "artifact_sha256": digest}
        anterior = e.get("clave_anterior")
        if anterior and anterior != clave:  # T-443: la ruta vieja, antes de Actions y la release
            fallback = dict(base, r2_key=anterior, download_path=anterior, fallback=fallback)
        return dict(base, r2_key=clave, download_path=clave, fallback=fallback)
    if r2_head is None or expected is None:
        return _locate(repo, run_id, name, sha256, api=api)
    # T-573: copia conservada por la 00 con clave determinista. El artefacto vivo manda; si no lo hay, R2 antes que la release.
    error = None
    try:
        loc = _locate(repo, run_id, name, expected, api=api)
    except DigestContradicho:
        raise
    except LocationError as exc:
        loc, error = None, exc
    if loc and loc["source"] == "actions":
        return loc
    k = clave_determinista(name, expected)
    if r2_head(k) is None:
        if error:
            raise error
        return loc
    return {"schema": SCHEMA, "source": "r2", "run_id": run_id, "artifact_name": name,
            "artifact_id": (loc or {}).get("artifact_id"), "artifact_sha256": expected,
            "r2_key": k, "download_path": k, "fallback": loc}


def _locate(repo: str, run_id: int, name: str, sha256: str | None, *, api: Api = gh_api) -> dict:
    """Devuelve la ubicación verificada por metadatos; no descarga nada.

    Sin ``sha256`` (p. ej. la auditoría que acompaña a un M06) se adopta el digest que
    GitHub registró para el artefacto o, si caducó, el que conserva su copia en la release.
    """
    expected = _sha(sha256)
    artifacts = (api(f"repos/{repo}/actions/runs/{run_id}/artifacts?name={quote(name, safe='')}&per_page=100") or {}).get("artifacts") or []
    named = [a for a in artifacts if a.get("name") == name]
    live = [a for a in named if not a.get("expired")]
    if len(live) > 1:
        raise LocationError(EXIT_NOT_FOUND, f"Artefacto ambiguo en Actions: {name} (run {run_id})")
    if live:
        observed = str(live[0].get("digest") or "").removeprefix("sha256:").lower()
        if expected is None and re.fullmatch(r"[0-9a-f]{64}", observed):
            expected = observed
        if observed != expected:
            raise DigestContradicho(EXIT_DIGEST, f"Digest de Actions contradice la acreditación: {name}")
        return {"schema": SCHEMA, "source": "actions", "run_id": run_id, "artifact_name": name,
                "artifact_id": live[0]["id"], "artifact_sha256": expected,
                "download_path": f"repos/{repo}/actions/artifacts/{live[0]['id']}/zip"}

    # Caducado o eliminado: buscar la copia durable. El asset conserva el nombre y el id del
    # artefacto original. Se busca en todas las releases del almacén porque el paquete de
    # fuentes de otra ejecución se guarda junto al M06 que lo consume; el SHA-256 decide.
    pattern = re.compile(rf"^{re.escape(name)}-(\d+)\.zip$")
    candidates = []
    releases = sorted(api(f"repos/{repo}/releases?per_page=100") or [],
                      key=lambda r: not str(r.get("tag_name") or "").endswith(f"-{run_id}"))
    for release in releases:
        tag = str(release.get("tag_name") or "")
        if not tag.startswith(RELEASE_PREFIX):
            continue
        for asset in release.get("assets") or []:
            match = pattern.match(str(asset.get("name") or ""))
            if match:
                candidates.append((release, asset, int(match.group(1))))
    def _asset_sha(asset: dict) -> str:
        return str(asset.get("digest") or "").removeprefix("sha256:").lower()
    verified = [c for c in candidates
                if (expected is None and re.fullmatch(r"[0-9a-f]{64}", _asset_sha(c[1])))
                or _asset_sha(c[1]) == expected]
    if not verified:
        reason = "con digest distinto" if candidates else "ni en Actions ni en releases"
        raise LocationError(EXIT_NOT_FOUND if not candidates else EXIT_DIGEST,
                            f"Artefacto acreditado no disponible ({reason}): {name} (run {run_id})")
    release, asset, artifact_id = verified[0]
    expected = expected or _asset_sha(asset)
    return {"schema": SCHEMA, "source": "release", "run_id": run_id, "artifact_name": name,
            "artifact_id": artifact_id, "artifact_sha256": expected,
            "release_tag": release["tag_name"], "asset_id": asset["id"],
            "download_path": f"repos/{repo}/releases/assets/{asset['id']}"}


def _extract(archive: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zf:
        for member in zf.infolist():
            path = PurePosixPath(member.filename)
            if path.is_absolute() or ".." in path.parts:
                raise LocationError(EXIT_DIGEST, f"Ruta insegura en el zip: {member.filename}")
        zf.extractall(target)


def fetch(location: dict, out_dir: Path, *, extract: bool, download: Download = gh_download,
          r2: R2Download = r2_download) -> dict:
    """Descarga el zip ubicado, comprueba su SHA-256 y, si se pide, lo extrae.

    Un objeto de R2 ausente o alterado se descarta (se avisa) y se usa el respaldo (Actions o release), que se
    verifica igual; sin respaldo válido, error."""
    out_dir.mkdir(parents=True, exist_ok=True)
    archive = out_dir / f"{location['artifact_name']}.zip"
    if location["source"] == "r2":
        fallback = location.get("fallback")
        try:
            archive.unlink(missing_ok=True)
            r2(location["r2_key"], archive)
            observed = file_sha256(archive)
            if observed != location["artifact_sha256"]:
                raise LocationError(EXIT_DIGEST, f"Objeto de R2 con SHA-256 distinto: {observed}")
        except (LocationError, subprocess.CalledProcessError, OSError) as exc:
            archive.unlink(missing_ok=True)
            if not fallback:
                raise exc if isinstance(exc, LocationError) else LocationError(
                    EXIT_NOT_FOUND, f"Objeto de R2 no disponible: {location['r2_key']}") from exc
            print(f"::warning::R2 descartado ({exc}); se usa {fallback['source']}", file=sys.stderr)
            return fetch(fallback, out_dir, extract=extract, download=download, r2=r2)
    else:
        download(location["download_path"], archive, location["source"] == "release")
        observed = file_sha256(archive)
        if observed != location["artifact_sha256"]:
            archive.unlink(missing_ok=True)
            raise LocationError(EXIT_DIGEST, f"Bytes descargados con SHA-256 distinto: {observed}")
    result = dict(location, archive=str(archive))
    if extract:
        _extract(archive, out_dir)
        archive.unlink()
        result["archive"] = None
        result["extracted_to"] = str(out_dir)
    return result


def _desde_producto(run_id: int, name: str, identidad: str, out_dir: Path) -> dict | None:
    """T-598b: el producto de R2 (o su copia conservada) con esa identidad, extraído en ``out_dir``; None si no está (44)."""
    p = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "producto_r2.py"), "bajar", "--run", str(run_id),
                        "--nombre", name, "--identidad", identidad, "--destino", str(out_dir)],
                       capture_output=True, text=True, env={**os.environ, "GITHUB_OUTPUT": os.devnull})
    sys.stderr.write(p.stderr or "")
    if p.returncode in (EXIT_NOT_FOUND, 2):  # 2 = sin claves de R2 o sin la CLI aws: la ruta de siempre
        return None
    if p.returncode == EXIT_DIGEST:
        raise LocationError(EXIT_DIGEST, f"El producto de R2 {name} no tiene la identidad acreditada {identidad}")
    if p.returncode != 0:
        raise LocationError(EXIT_NOT_FOUND, f"R2 no disponible para {name} (rc {p.returncode})")
    origen = next((t.split("=", 1)[1] for t in (p.stdout or "").split() if t.startswith("origen=")), "r2")
    return {"schema": SCHEMA, "source": f"producto-{origen}", "run_id": run_id, "artifact_name": name,
            "artifact_sha256": identidad, "extracted_to": str(out_dir)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", required=True)
    ap.add_argument("--run-id", required=True, type=int)
    ap.add_argument("--name", required=True)
    ap.add_argument("--sha256", default="", help="SHA-256 acreditado; vacío = digest registrado")
    ap.add_argument("--out-dir", type=Path, help="descargar aquí; sin él solo se localiza")
    ap.add_argument("--extract", action="store_true", help="extraer el zip como gh run download")
    ap.add_argument("--estado-sha256", default="",
                    help="auditoría: SHA-256 acreditado del estado M06; su manifiesto en R2 fija el de la auditoría")
    ap.add_argument("--estado-nombre", default="", help="nombre del estado (por defecto, deducido de --name)")
    ns = ap.parse_args(argv)
    try:
        r2_head = None
        expected = ns.sha256
        if ns.estado_sha256 and not r2_configurado():
            raise LocationError(EXIT_NOT_FOUND, "--estado-sha256 exige R2 configurado (R2_BUCKET y R2_ACCOUNT_ID)")
        if r2_configurado():
            sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # ejecución directa
            from herramientas.archivar_artefactos_r2 import r2_cliente
            r2_head = r2_cliente(os.environ["R2_BUCKET"], os.environ["R2_ACCOUNT_ID"])[0]
            if ns.estado_sha256:
                estado = ns.estado_nombre or nombre_estado_de_auditoria(ns.name, ns.run_id)
                with tempfile.TemporaryDirectory() as tmp:
                    del_manifiesto = sha_auditoria_en_manifiesto(estado, ns.estado_sha256, ns.name, r2_download, Path(tmp))
                if del_manifiesto:
                    if _sha(expected) not in (None, del_manifiesto):
                        raise LocationError(EXIT_DIGEST, f"--sha256 contradice el manifiesto del estado: {ns.name}")
                    expected = del_manifiesto
        if ns.out_dir and r2_configurado() and _sha(expected):
            r = _desde_producto(ns.run_id, ns.name, _sha(expected), ns.out_dir)
            if r is not None:
                print(json.dumps(r, ensure_ascii=False, sort_keys=True))
                return 0
        result = locate(ns.repo, ns.run_id, ns.name, expected,
                        api=gh_api, r2_index=cargar_indice() if r2_configurado() else None, r2_head=r2_head)
        if ns.out_dir:
            result = fetch(result, ns.out_dir, extract=ns.extract, download=gh_download, r2=r2_download)
    except LocationError as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return exc.code
    result.pop("fallback", None)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
