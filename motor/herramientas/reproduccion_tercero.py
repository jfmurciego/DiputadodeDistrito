#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reproducción por un tercero: qué huella debe salir, si el paquete de fuentes es el bueno y si salió.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0
NOMBRE DE VERSIÓN: Comprobador de reproducción por un tercero con verificación del paquete de fuentes
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: 1.1.0 (auditoría M-A9GOB-05, parte mínima): subcomando `reproducir <territorio> --paquete <zip|carpeta>`, que verifica el paquete de
  fuentes local y comprueba que sus entradas están donde las busca el contrato, y diagnostica con causa concreta. `esperado` y `comprobar` no cambian.
ANTERIOR: archivo/legacy/herramientas/reproduccion_tercero_v1.0.0_20261218.py
MOTIVO: la guía exigía ≥6 pasos manuales y ninguno comprobaba que el paquete fuera el correcto: un tercero con el paquete público obtenía
  `REPRODUCCION_DISTINTA` sin saber por qué (hallazgos H-A9GOB-01, H-A9GOB-02 y H-A1-01 de la auditoría del 18-12-2026).
QUÉ HACE:
  esperado <territorio>   imprime (JSON) el run del M06 publicado, el commit con el que se generó, la identidad del
                          paquete de fuentes, la huella del P30 (`huella_resultado`, `motor2_fingerprint`) y el sha256 del
                          GeoJSON del M06 (`sha256_origen`) y del GeoJSON público de `datos/abiertos/INDEX.json`.
  reproducir <territorio> --paquete <asset.zip|carpeta> [--sha256sums F] [--solo-integridad]
                          sin red y sin lanzar el motor: (1) el zip contra `SHA256SUMS` (si lo hay), (2) el `manifest.json` contra el
                          contrato (territorio, edición, año de población y de seccionado), (3) `prepared_sources.zip` contra el
                          sha256 del manifiesto y el `package_sha256` del contrato, (4) las entradas de `materialized/` contra las
                          que el contrato declara, (5) esas entradas donde el contrato las busca (`project_root`), (6) que el
                          paquete sea el de la generación publicada (`fuentes_source_manifest_sha256` de `esperado`). Cada fallo sale
                          con su causa; si todo está en su sitio imprime los comandos del siguiente paso (M01-M06, P30, comprobar).
                          Sale 0 si todo coincide; 1 si hay alguna discrepancia; 2 si falta un dato. `--solo-integridad` no exige (6):
                          sirve para ensayar el motor con un paquete íntegro que no es el de la generación publicada.
  comprobar <territorio>  compara con lo obtenido en local: `--runs-dir` (lleva `p30_motor2/P30.json`) y `--m06`
                          (el ZIP M06 o su GeoJSON). Sale 0 solo si todas las huellas pedidas coinciden; 1 si alguna
                          difiere; 2 si falta un dato. Nunca da por buena una huella que no se ha podido medir.
NO HACE: ejecutar el motor, descargar nada (el paquete se baja a mano del release público) ni escribir en el repositorio.
  `reproducir` necesita PyYAML para leer el contrato (está en la imagen Docker y en `operacion/requirements.lock`).
USO: python motor/herramientas/reproduccion_tercero.py esperado nac22
     python motor/herramientas/reproduccion_tercero.py reproducir nac51 --paquete paquete_nac51_2025_eef35f4b8441.zip
     python motor/herramientas/reproduccion_tercero.py comprobar nac22 --runs-dir <run> --m06 <M06.zip>
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "datos/abiertos/INDEX.json"
TERRITORIOS = ROOT / "motor/territorios"
EDICION = "2025"
_SHA = re.compile(r"^[0-9a-f]{64}$")


class FaltaDato(Exception):
    """Falta un dato que el repositorio debería tener o que la ejecución local no produjo."""


def sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _json(ruta: Path) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8"))


def _run_m06(territorio: str, run_publicado: str, raiz: Path) -> str:
    """El run que generó el M06: el del INDEX, o el que acredita el manifiesto del run completo (M06 reutilizado)."""
    evid = raiz / territorio / "evidencia"
    if (evid / "generaciones_m06" / f"{run_publicado}.json").exists():
        return run_publicado
    completo = evid / "ejecuciones_completas" / f"{run_publicado}.json"
    if completo.exists():
        for fase in _json(completo).get("phases", []):
            if fase.get("name", "").startswith("02") and fase.get("run_id"):
                return str(fase["run_id"])
    raise FaltaDato(f"{territorio}: sin generaciones_m06/{run_publicado}.json ni run completo que lo remita")


def esperado(territorio: str, index: Path = INDEX, raiz: Path = TERRITORIOS) -> dict:
    ent = _json(index)["territorios"].get(territorio)
    if ent is None:
        raise FaltaDato(f"{territorio} no está en datos/abiertos/INDEX.json (solo las provincias del Congreso)")
    run_m06 = _run_m06(territorio, str(ent["run_id"]), raiz)
    gen = _json(raiz / territorio / "evidencia" / "generaciones_m06" / f"{run_m06}.json")
    p30 = (gen.get("execution") or {}).get("p30") or {}
    return {
        "territorio": territorio,
        "provincia": ent["provincia"],
        "distritos": ent["n_distritos"],
        "run_publicado": str(ent["run_id"]),
        "run_m06": run_m06,
        "commit": (gen.get("identity") or {}).get("checkout_sha"),
        "contrato_sha256": (gen.get("contract") or {}).get("sha256"),
        "fuentes_source_manifest_sha256": (gen.get("inputs") or {}).get("source_manifest_sha256"),
        "p30_huella_resultado": p30.get("huella_resultado"),
        "p30_motor2_fingerprint": p30.get("motor2_fingerprint"),
        "p30_ganador": p30.get("ganador"),
        "geojson_m06_sha256": ent["geojson"]["sha256_origen"],
        "geojson_publico_sha256": ent["geojson"]["sha256"],
    }


def geojson_de(ruta: Path) -> bytes:
    """El GeoJSON del M06, tanto si `ruta` es el ZIP (el zip cambia de hash en cada ejecución) como si es el GeoJSON."""
    datos = ruta.read_bytes()
    if zipfile.is_zipfile(io.BytesIO(datos)):
        z = zipfile.ZipFile(io.BytesIO(datos))
        miembros = sorted(n for n in z.namelist() if n.endswith(".geojson"))
        if not miembros:
            raise FaltaDato(f"{ruta}: el ZIP no contiene ningún .geojson")
        return z.read(miembros[0])
    return datos


def comprobar(territorio: str, runs_dir: Path | None, m06: Path | None,
              index: Path = INDEX, raiz: Path = TERRITORIOS) -> list[tuple[str, str, str, str]]:
    """Lista (huella, esperado, obtenido, 'OK'|'DISTINTA'). Lanza FaltaDato si no se pudo medir alguna pedida."""
    esp = esperado(territorio, index, raiz)
    filas: list[tuple[str, str, str, str]] = []
    if runs_dir is None and m06 is None:
        raise FaltaDato("indica --runs-dir y/o --m06: sin nada medido no hay nada que comprobar")
    if runs_dir is not None:
        p30_json = runs_dir / "p30_motor2" / "P30.json"
        if not p30_json.exists():
            raise FaltaDato(f"falta {p30_json}: el P30 no se ejecutó o --runs-dir no es el del run")
        p30 = _json(p30_json)
        for clave, nombre in (("huella_resultado", "p30_huella_resultado"), ("motor2", "p30_motor2_fingerprint")):
            obtenido = p30.get(clave)
            if isinstance(obtenido, dict):
                obtenido = obtenido.get("fingerprint") or obtenido.get("huella")
            if not obtenido:
                raise FaltaDato(f"P30.json no trae «{clave}»")
            filas.append((nombre, str(esp[nombre]), str(obtenido), "OK" if obtenido == esp[nombre] else "DISTINTA"))
    if m06 is not None:
        obtenido = sha256(geojson_de(m06))
        filas.append(("geojson_m06_sha256", esp["geojson_m06_sha256"], obtenido,
                      "OK" if obtenido == esp["geojson_m06_sha256"] else "DISTINTA"))
    return filas


def _sha256_fichero(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def _contrato(territorio: str, raiz: Path) -> tuple[dict, Path]:
    ruta = raiz / territorio / "config" / f"{territorio}_{EDICION}.yaml"
    if not ruta.is_file():
        raise FaltaDato(f"{territorio}: no existe el contrato {ruta}")
    try:
        import yaml  # noqa: PLC0415  (solo `reproducir` lo necesita; esperado y comprobar siguen sin dependencias)
    except ImportError as e:
        raise FaltaDato("reproducir lee el contrato YAML y falta PyYAML: `pip install pyyaml` o ejecútalo dentro de la imagen Docker") from e
    return yaml.safe_load(ruta.read_text(encoding="utf-8")), ruta


def _esperado_del_contrato(territorio: str, raiz: Path) -> dict:
    """Lo que el contrato vigente declara del paquete: identidad, año de población y seccionado, `package_sha256` y entradas."""
    c, ruta = _contrato(territorio, raiz)
    try:
        base = c["validation"]["source_baseline"]
        gen = c["generation_state"]
        entradas = [(str(i["path"]), str(i["sha256"])) for i in gen["source_inputs"]]
        return {"contrato": ruta, "edicion": str(base["edition"]), "anio_poblacion": int(base["population_year"]),
                "anio_seccionado": int(base["section_year"]), "package_sha256": str(base["package_sha256"]),
                "package_sha256_generacion": str(gen["package_sha256"]), "entradas": entradas,
                "raiz_proyecto": (ruta.parent / c["io"]["project_root"]["path"]).resolve()}
    except (KeyError, TypeError, ValueError) as e:
        raise FaltaDato(f"{territorio}: el contrato {ruta} no declara {e}: sin eso no hay nada contra qué comprobar") from e


def _sumas(ruta: Path) -> dict[str, str]:
    """`SHA256SUMS` (formato `sha256sum`: «<sha256>  <nombre>») como {nombre: sha256}."""
    out = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        partes = linea.strip().split(None, 1)
        if len(partes) == 2 and _SHA.match(partes[0]):
            out[partes[1].lstrip("*")] = partes[0]
    return out


def _corto(sha: str | None) -> str:
    return (sha or "—")[:12]


def reproducir(territorio: str, paquete: Path, sha256sums: Path | None = None, solo_integridad: bool = False,
               index: Path = INDEX, raiz: Path = TERRITORIOS) -> dict:
    """Verifica el paquete de fuentes local; devuelve {'hallazgos': [(nivel, codigo, detalle)], 'ok': bool, 'por_extraer': [ruta del contrato]}.

    Niveles: OK, AVISO (no cambia el resultado), FALLA. `por_extraer` son las entradas que faltan donde el contrato las busca.
    Lanza FaltaDato si no se puede ni empezar (sin paquete, contrato o evidencia).
    """
    esp = esperado(territorio, index, raiz)
    con = _esperado_del_contrato(territorio, raiz)
    if not paquete.exists():
        raise FaltaDato(f"no existe el paquete {paquete}: bájalo del release público (ver la guía) y pasa su ruta con --paquete")
    h: list[tuple[str, str, str]] = []
    por_extraer: list[str] = []

    def anota(nivel: str, codigo: str, detalle: str) -> None:
        h.append((nivel, codigo, detalle))

    with tempfile.TemporaryDirectory() as tmp:
        if paquete.is_dir():
            carpeta = paquete
        else:
            carpeta = Path(tmp)
            try:
                with zipfile.ZipFile(paquete) as z:
                    for nombre in ("manifest.json", "prepared_sources.zip"):
                        if nombre in z.namelist():
                            with z.open(nombre) as o, (carpeta / nombre).open("wb") as d:
                                for bloque in iter(lambda: o.read(1 << 20), b""):
                                    d.write(bloque)
            except zipfile.BadZipFile:
                anota("FALLA", "ZIP_ILEGIBLE", f"{paquete.name} no es un zip válido (descarga incompleta o corrupta): vuelve a bajarlo")
            sumas = sha256sums
            if sumas is None and (paquete.parent / "SHA256SUMS").is_file():
                sumas = paquete.parent / "SHA256SUMS"
            if sumas is None:
                anota("AVISO", "SIN_SHA256SUMS", "no hay SHA256SUMS junto al zip (ni --sha256sums): se salta esa comprobación de transporte")
            else:
                if not sumas.is_file():
                    raise FaltaDato(f"no existe {sumas}")
                declarado = _sumas(sumas).get(paquete.name)
                real = _sha256_fichero(paquete)
                if declarado is None:
                    anota("FALLA", "SHA256SUMS_SIN_ENTRADA", f"{sumas.name} no lista {paquete.name}: ¿es el zip del release?")
                elif declarado != real:
                    anota("FALLA", "SHA_DISTINTO", f"{paquete.name}: {sumas.name} declara {declarado} y el fichero tiene {real} (descarga corrupta o alterada)")
                else:
                    anota("OK", "SHA256SUMS", f"{paquete.name} {_corto(real)}…")

        manifiesto_ruta = carpeta / "manifest.json"
        preparado = carpeta / "prepared_sources.zip"
        manifiesto: dict = {}
        if not manifiesto_ruta.is_file():
            anota("FALLA", "FICHERO_AUSENTE", "manifest.json no está en el paquete")
        else:
            try:
                manifiesto = json.loads(manifiesto_ruta.read_text(encoding="utf-8"))
            except ValueError:
                anota("FALLA", "MANIFIESTO_ILEGIBLE", "manifest.json no es JSON válido")
        if manifiesto:
            esperado_id = (("territory_id", territorio), ("edition", con["edicion"]), ("population_year", con["anio_poblacion"]),
                           ("section_year", con["anio_seccionado"]))
            mal = [f"{k}: el manifiesto dice {manifiesto.get(k)!r} y el contrato {v!r}" for k, v in esperado_id
                   if str(manifiesto.get(k)) != str(v)]
            if mal:
                anota("FALLA", "IDENTIDAD_DISTINTA", "el paquete no es el de este territorio/edición: " + "; ".join(mal))
            else:
                anota("OK", "IDENTIDAD", f"manifiesto: {territorio}, edición {con['edicion']}, población {con['anio_poblacion']}, "
                                          f"seccionado {con['anio_seccionado']}")
        if not preparado.is_file():
            anota("FALLA", "FICHERO_AUSENTE", "prepared_sources.zip no está en el paquete")
        else:
            real = _sha256_fichero(preparado)
            declarado = str(manifiesto.get("sha256") or "")
            if declarado and real != declarado:
                anota("FALLA", "SHA_DISTINTO", f"prepared_sources.zip: el manifiesto declara {declarado} y el fichero tiene {real}")
            if real != con["package_sha256"]:
                anota("FALLA", "PAQUETE_DISTINTO_DEL_CONTRATO",
                      f"el contrato ({con['contrato'].name}) declara package_sha256 {con['package_sha256']} y este paquete es {real}")
            elif real == declarado or not declarado:
                anota("OK", "PAQUETE_SHA256", f"prepared_sources.zip {_corto(real)}… = contrato" + (" = manifiesto" if declarado else ""))
            if con["package_sha256"] != con["package_sha256_generacion"]:
                anota("FALLA", "CONTRATO_INCOHERENTE", "source_baseline.package_sha256 y generation_state.package_sha256 del contrato difieren")
            if zipfile.is_zipfile(preparado):
                with zipfile.ZipFile(preparado) as z:
                    nombres = set(z.namelist())
                    for ruta_rel, sha in con["entradas"]:
                        miembro = f"materialized/{ruta_rel}"
                        if miembro not in nombres:
                            anota("FALLA", "FICHERO_AUSENTE", f"{miembro} no está en prepared_sources.zip")
                            continue
                        obtenido = sha256(z.read(miembro))
                        if obtenido != sha:
                            anota("FALLA", "SHA_DISTINTO", f"{miembro}: el contrato espera {sha} y el paquete trae {obtenido}")
                        else:
                            anota("OK", "ENTRADA_EN_PAQUETE", f"{miembro} {_corto(sha)}…")
            else:
                anota("FALLA", "ZIP_ILEGIBLE", "prepared_sources.zip no es un zip válido")

        # Las entradas donde el contrato las busca (project_root del contrato; en el repositorio, `motor/`).
        for ruta_rel, sha in con["entradas"]:
            destino = con["raiz_proyecto"] / ruta_rel
            if not destino.is_file():
                anota("FALLA", "FICHERO_AUSENTE", f"{destino} (donde el contrato busca {ruta_rel})")
                por_extraer.append(ruta_rel)
                continue
            obtenido = _sha256_fichero(destino)
            if obtenido != sha:
                anota("FALLA", "SHA_DISTINTO", f"{destino}: el contrato espera {sha} y el fichero tiene {obtenido}")
            else:
                anota("OK", "ENTRADA_EN_SU_SITIO", f"{ruta_rel} {_corto(sha)}…")

        # ¿Es el paquete con el que se generó el mapa publicado? `fuentes_source_manifest_sha256` es el sha256 del manifest.json.
        if manifiesto_ruta.is_file():
            obtenido = sha256(manifiesto_ruta.read_bytes())
            if obtenido == esp["fuentes_source_manifest_sha256"]:
                anota("OK", "GENERACION", f"manifest.json {_corto(obtenido)}… = el de la generación publicada (commit {_corto(esp['commit'])})")
            else:
                anota("AVISO" if solo_integridad else "FALLA", "PAQUETE_NO_ES_EL_DE_LA_GENERACION",
                      f"el mapa publicado se generó (commit {_corto(esp['commit'])}) con el paquete cuyo manifest.json tiene sha256 "
                      f"{esp['fuentes_source_manifest_sha256']}; este tiene {obtenido}: con él el GeoJSON M06 no saldrá igual que el publicado "
                      f"(`comprobar` dará REPRODUCCION_DISTINTA)")
    return {"hallazgos": h, "ok": not any(n == "FALLA" for n, _, _ in h), "por_extraer": por_extraer,
            "raiz_proyecto": con["raiz_proyecto"]}


def siguiente_paso(territorio: str, raiz: Path = TERRITORIOS) -> list[str]:
    """Los comandos exactos que siguen a un paquete verificado (los de la guía), con el contrato del territorio."""
    params = f"motor/territorios/{territorio}/config/{territorio}_{EDICION}.yaml"
    run = f"repro-{territorio}"
    carpeta_run = f"motor/territorios/{territorio}/resultados/ejecuciones/{run}"
    m06 = f"motor/territorios/{territorio}/.cache/ddd/preparacion/{territorio}_{EDICION}/{territorio}_{EDICION}_m06_distritos.geojson.zip"
    return [
        "docker build -f operacion/Dockerfile -t ddd-local:1.0 .",
        f'docker run --rm -v "$PWD:/app" -w /app -e DDD_PARAMS={params} -e DDD_RUN_ID={run} -e DDD_FROM_STAGE=M01 -e DDD_TO_STAGE=M06 ddd-local:1.0',
        f'docker run --rm -v "$PWD:/app" -w /app -e PYTHONHASHSEED=0 -e DDD_RUN_ID={run} --entrypoint python ddd-local:1.0 '
        f"-m ddd_motor2.produccion competir --params {params} --runs-dir {carpeta_run}",
        f"python3 motor/herramientas/reproduccion_tercero.py comprobar {territorio} --runs-dir {carpeta_run} --m06 {m06}",
    ]


def _relativa(ruta: Path) -> str:
    try:
        return str(ruta.resolve().relative_to(ROOT))
    except ValueError:
        return str(ruta)


def comandos_extraer(r: dict, paquete: Path) -> list[str]:
    """Las órdenes que dejan las entradas que faltan donde las busca el contrato (agrupadas por carpeta)."""
    import shlex  # noqa: PLC0415
    carpeta = paquete if paquete.is_dir() else paquete.with_suffix("")
    ordenes = [] if paquete.is_dir() else [f"unzip -o {shlex.quote(str(paquete))} -d {shlex.quote(str(carpeta))}"]
    por_dir: dict[str, list[str]] = {}
    for ruta_rel in r["por_extraer"]:
        por_dir.setdefault(str(Path(ruta_rel).parent), []).append(f"materialized/{ruta_rel}")
    for d, miembros in por_dir.items():
        destino = _relativa(r["raiz_proyecto"] / d)
        ordenes.append(f"unzip -j -o {shlex.quote(str(carpeta / 'prepared_sources.zip'))} "
                       + " ".join(shlex.quote(m) for m in miembros) + f" -d {shlex.quote(destino)}")
    return ordenes


def _imprimir_reproducir(territorio: str, r: dict, paquete: Path) -> int:
    for nivel, codigo, detalle in r["hallazgos"]:
        print(f"{nivel:6} {codigo:32} {detalle}")
    fallos = [c for n, c, _ in r["hallazgos"] if n == "FALLA"]
    if r["ok"]:
        solo = any(n == "AVISO" and c == "PAQUETE_NO_ES_EL_DE_LA_GENERACION" for n, c, _ in r["hallazgos"])
        print(f"PAQUETE_OK {territorio}" + (" (solo integridad: NO es el paquete de la generación publicada)" if solo else ""))
        print("Siguiente paso (cada orden, desde la raíz del repositorio):")
    elif fallos and all(c == "PAQUETE_NO_ES_EL_DE_LA_GENERACION" for c in fallos):
        print(f"PAQUETE_DISCREPANTE {territorio}: íntegro y en su sitio, pero no es el de la generación publicada.\n"
              "Para ensayar el motor igualmente (no reproducirá el sha256 publicado), repite con --solo-integridad.")
        return 1
    else:
        print(f"PAQUETE_DISCREPANTE {territorio}: {len(fallos)} causa(s) arriba (nivel FALLA). Arréglalas y repite; hasta entonces no se lanza el motor.")
        if r["por_extraer"]:
            print("Para colocar las entradas donde las busca el contrato (desde la raíz del repositorio):")
            for orden in comandos_extraer(r, paquete):
                print("  " + orden)
        return 1
    for orden in siguiente_paso(territorio):
        print("  " + orden)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    sub.add_parser("esperado").add_argument("territorio")
    r = sub.add_parser("reproducir")
    r.add_argument("territorio")
    r.add_argument("--paquete", type=Path, required=True, help="el zip del release (paquete_<t>_<año>_<sha12>.zip) o la carpeta con manifest.json y prepared_sources.zip")
    r.add_argument("--sha256sums", type=Path, help="SHA256SUMS del release (por defecto, el que esté junto al zip)")
    r.add_argument("--solo-integridad", action="store_true", help="no exige que el paquete sea el de la generación publicada")
    c = sub.add_parser("comprobar")
    c.add_argument("territorio")
    c.add_argument("--runs-dir", type=Path)
    c.add_argument("--m06", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.orden == "esperado":
            print(json.dumps(esperado(a.territorio), ensure_ascii=False, indent=2))
            return 0
        if a.orden == "reproducir":
            r = reproducir(a.territorio, a.paquete, a.sha256sums, a.solo_integridad, index=INDEX, raiz=TERRITORIOS)
            return _imprimir_reproducir(a.territorio, r, a.paquete)
        filas = comprobar(a.territorio, a.runs_dir, a.m06)
    except FaltaDato as e:
        print(f"REPRODUCCION_FALTA_DATO {e}", file=sys.stderr)
        return 2
    for nombre, esp, obt, estado in filas:
        print(f"{estado:9} {nombre}\n          esperado {esp}\n          obtenido {obt}")
    ok = all(f[3] == "OK" for f in filas)
    print("REPRODUCCION_OK" if ok else "REPRODUCCION_DISTINTA")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
