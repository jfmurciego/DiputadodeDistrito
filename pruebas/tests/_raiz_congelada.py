"""Raíz del repositorio congelada en aee8215e (main tras #311, 2026-10-28).

Las regresiones que fijan recuentos, receipts y linajes exactos de territorios reales se evalúan
sobre esta raíz. Código y fixtures se enlazan al repositorio vivo; las zonas de estado que
reescribe cada ejecución completa (configuracion/, orchestracion/, datos/publicado/dashboard/ y
config/ y evidencia/ de cada territorio) contienen sólo los ficheros que existían en aee8215e:
los idénticos se enlazan, los reescritos después se toman de
pruebas/tests/fixtures/raiz_congelada_aee8215e/overlay y los añadidos después no aparecen.

T-220: en aee8215e las carpetas llevaban el id viejo (`territorios/galicia`); la raíz congelada las conserva con ese
nombre y enlaza cada carpeta viva renombrada (`territorios/aut12`) bajo su id viejo. Un fichero de aee8215e se busca
en su ruta viva (id nuevo, `config/<nuevo>_AAAA.yaml`) y solo se enlaza si su sha256 coincide.
"""
from __future__ import annotations

import atexit
import hashlib
import json
import re
import shutil
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from ddd_core import territorio_ids  # noqa: E402

FIXTURE = ROOT / "pruebas/tests/fixtures/raiz_congelada_aee8215e"
FROZEN = re.compile(r"^(configuracion|orchestracion|datos/publicado/dashboard|territorios/[^/]+/(config|evidencia))$")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _nuevo(viejo: str) -> str | None:
    """Id nuevo de una carpeta de aee8215e, o None si no cambió de nombre."""
    try:
        nuevo = territorio_ids.resolver_id(viejo)
    except (territorio_ids.IdTerritorioDesconocido, territorio_ids.IdReservado):
        return None
    return nuevo if nuevo != viejo else None


def _ruta_viva(rel: str) -> Path:
    partes = rel.split("/")
    if len(partes) > 1 and partes[0] == "territorios" and (nuevo := _nuevo(partes[1])):
        viejo, partes[1] = partes[1], nuevo
        if len(partes) == 4 and partes[2] == "config" and re.fullmatch(re.escape(viejo) + r"_\d{4}\.yaml", partes[3]):
            partes[3] = nuevo + partes[3][len(viejo):]
    rel_vivo = "/".join(partes)
    return ROOT / "motor" / rel_vivo if (ROOT / "motor" / rel_vivo).exists() else ROOT / rel_vivo


def _materialize_frozen(relative: str, files: dict[str, str], root: Path) -> None:
    prefix = relative + "/"
    for rel, expected in files.items():
        if not rel.startswith(prefix):
            continue
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        live = _ruta_viva(rel)
        overlay = FIXTURE / "overlay" / rel
        if live.is_file() and _sha(live) == expected:
            target.symlink_to(live)
        elif overlay.is_file() and _sha(overlay) == expected:
            shutil.copyfile(overlay, target)
        else:
            raise RuntimeError(
                f"raíz congelada incompleta: {rel} cambió después de aee8215e y no está en overlay/; "
                "añade su versión de aee8215e (git show aee8215e:<ruta>) a pruebas/tests/fixtures/raiz_congelada_aee8215e/overlay"
            )


def _mirror(srcs: list[Path], dst: Path, files: dict[str, str], root: Path, rel_src: str = "") -> None:
    """Refleja en `dst` la unión de `srcs` (en la raíz: el repositorio sin motor/ y el contenido de motor/), plana como en aee8215e."""
    dst.mkdir(parents=True, exist_ok=True)
    viejos = {}
    if rel_src == "territorios":  # T-220: cada carpeta renombrada vuelve a su id viejo
        viejos = {t.id: t.id_legacy for t in territorio_ids.tabla().values()}
    entradas: dict[str, list[Path]] = {}
    for src in srcs:
        for entry in src.iterdir():
            if entry.name == ".git" or (src == ROOT and entry.name == "motor"):
                continue
            entradas.setdefault(entry.name, []).append(entry)
    for nombre_vivo, entries in sorted(entradas.items()):
        nombre = viejos.get(nombre_vivo, nombre_vivo)
        rel = f"{rel_src}/{nombre}" if rel_src else nombre
        if FROZEN.match(rel):
            (root / rel).mkdir(parents=True, exist_ok=True)
            _materialize_frozen(rel, files, root)
        elif all(e.is_dir() and not e.is_symlink() for e in entries) and (
                len(entries) > 1 or any(f.startswith(rel + "/") for f in files)):
            _mirror(entries, dst / nombre, files, root, rel)
        elif nombre == nombre_vivo:
            (dst / nombre).symlink_to(entries[0])
        # una carpeta renombrada sin ficheros de aee8215e no existía entonces: no aparece


# T-297 (Deslinde 1.1): la evidencia pre-M04 de aee8215e se acreditó con M02 7.3.3 y M03 7.5.0; desde M02 7.4.0 /
# M03 7.6.0 (shared_border_m) su binding ya no casa con el código vivo. La raíz congelada monta esas dos versiones
# archivadas (como herramientas/verificar_evidencia_n08_readonly con las suyas), salvo con codigo_vivo=True.
MODULOS_DE_LA_EPOCA = {"02_construir_adyacencias.py": "archivo/legacy/modulo02/02_construir_adyacencias_v7.3.3.py",
                       "03_construir_grafo.py": "archivo/legacy/modulo03/03_construir_grafo_v7.5.0.py"}


def _modulos_de_la_epoca(tmp: Path) -> None:
    destino = tmp / "modulos"
    if destino.is_symlink():
        destino.unlink()
    destino.mkdir(exist_ok=True)
    for item in sorted((ROOT / "motor" / "modulos").iterdir()):
        if (destino / item.name).exists() or (destino / item.name).is_symlink():
            continue
        archivado = MODULOS_DE_LA_EPOCA.get(item.name)
        (destino / item.name).symlink_to(ROOT / archivado if archivado else item, target_is_directory=item.is_dir())


def _unir_enlazando(destino: Path, origen: Path) -> None:
    """Enlaza cada hijo de `origen` en `destino`; si un hijo ya está (carpeta de otra procedencia) y ambos son carpetas, los une."""
    for item in sorted(origen.iterdir()):
        enlace = destino / item.name
        if not (enlace.exists() or enlace.is_symlink()):
            enlace.symlink_to(item, target_is_directory=item.is_dir())
        elif item.is_dir() and enlace.is_dir():
            if enlace.is_symlink():  # carpeta de otra procedencia, enlazada entera: se abre para unir sin escribir en el repositorio
                previo = enlace.resolve()
                enlace.unlink()
                enlace.mkdir()
                _unir_enlazando(enlace, previo)
            _unir_enlazando(enlace, item)


def _docs_de_la_epoca(tmp: Path) -> None:
    """T-750b2: en aee8215e los documentos vivían en docs/; hoy en documentacion/ y archivo/docs/ (y lo que se quedó en docs/).
    La raíz congelada conserva docs/ con las rutas de entonces (los contratos y catálogos de la época las citan)."""
    destino = tmp / "docs"
    if destino.is_symlink():  # `_mirror` enlazó la docs/ viva: se sustituye por una carpeta propia
        destino.unlink()
    destino.mkdir(exist_ok=True)
    for origen in (ROOT / "docs", ROOT / "motor" / "docs", ROOT / "documentacion", ROOT / "archivo" / "docs"):  # T-754: motor/docs era docs/
        if origen.is_dir():
            _unir_enlazando(destino, origen)


@lru_cache(maxsize=None)
def frozen_root(codigo_vivo: bool = False) -> Path:
    files = json.loads((FIXTURE / "MANIFEST.json").read_text(encoding="utf-8"))["files"]
    tmp = Path(tempfile.mkdtemp(prefix="ddd-raiz-congelada-"))
    atexit.register(shutil.rmtree, tmp, True)
    _mirror([ROOT, ROOT / "motor"], tmp, files, tmp)
    _docs_de_la_epoca(tmp)
    if not codigo_vivo:
        _modulos_de_la_epoca(tmp)
    return tmp
