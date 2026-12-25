#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Adaptador nacional de las elecciones generales (Congreso) de Infoelectoral por mesa, para cualquier convocatoria.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.1.0 (M-A1-04, auditoría 18-12): falla cerrado donde antes aceptaba en silencio, con un código `GEN_*` estable y `fichero:línea`: el sha256 del ZIP es
  OBLIGATORIO (`--sha256` o, si no, la línea del `SHA256SUMS` versionado; si ambos se dan y difieren, error); enteros estrictos (solo cifras, ancho exacto; un
  campo vacío ya no vale 0); entero negativo; provincia fuera de la lista INE 01-52 (también en `--provincia`; la 99 solo vale en filas de CERA, municipio 999, como en
  02202307_MESA.zip); código de candidatura repetido en el fichero 03
  (antes ganaba el último); línea que no empieza por el prefijo de la convocatoria o más corta que los campos que se leen (antes se ignoraba); decodificación
  estricta (bytes UTF-8 válidos en un fichero ISO-8859-1 daban mojibake). Los errores que ya existían llevan ahora código. Para un ZIP válido la salida (CSV y
  MANIFEST.json) es idéntica byte a byte; el CLI añade `--sumas` y sale con 2 y un mensaje (no una traza) ante un error de entrada.
  1.0.0: fichero nuevo.
ANTERIOR: archivo/legacy/herramientas/adaptador_infoelectoral_generales_v1.0.0_20261218.py
MOTIVO: H-A1-05 y H-A1-04 de la auditoría: con la batería de mutación, un voto negativo compensado en el 09, la provincia 99, siglas en mojibake, un código de candidatura
  repetido y una línea basura se aceptaban, y la huella del ZIP era opcional y viajaba por el chat. El adaptador sirve a las diez generales de 1977 a 2008 (aún sin descargar).
QUÉ HACE: lee un ZIP `02AAAAMM_MESA.zip`, verifica su sha256 (obligatorio), y por cada provincia escribe un CSV largo por mesa con las columnas de
  `fuente_infoelectoral_mesas.OUTPUT_FIELDS` y un `MANIFEST.json` con totales por provincia y sha256 de cada CSV. Excluye el voto exterior
  (CERA, municipio 999) y lo declara. Comprueba, sin datos de memoria: mesa duplicada, voto de una mesa ausente, candidatura sin siglas,
  candidatura repetida en una mesa, y que los votos del fichero 10 sumen los votos a candidaturas del 09 en cada mesa. Falla cerrado.
NO HACE: descargar, subir a R2, lanzar ni publicar; no contrasta con los totales oficiales de la Junta Electoral Central (eso va en el
  contrato de la convocatoria, con su fuente, cuando llegue el ZIP).
Uso: python motor/herramientas/adaptador_infoelectoral_generales.py --zip 02200807_MESA.zip --anio 2008 --mes 03 --salida DIR [--sha256 H] [--sumas SHA256SUMS] [--provincia 22]
  El sha256 sale de `datos/fuentes/infoelectoral_generales_historico/SHA256SUMS` (línea `<sha256>  <nombre del ZIP>`) salvo que se dé `--sha256`.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

CERA_MUNICIPIO = "999"
CAMPOS = ("codigo_ccaa", "codigo_provincia", "codigo_municipio", "codigo_distrito",
          "codigo_seccion", "codigo_mesa", "partido", "votos")
# Códigos de provincia del INE (CPRO): 01-52, con Ceuta 51 y Melilla 52. pruebas/tests/test_adaptadores_fallo_cerrado.py los contrasta con
# datos/fuentes/ine_codigos_territoriales_2026-11-10/cod_provincia.htm (su sha256 consta en el SHA256SUMS de esa carpeta).
PROVINCIAS_INE = frozenset(f"{i:02d}" for i in range(1, 53))
# Las filas de CERA (municipio 999) también traen totales con provincia 99 (02202307_MESA.zip: 20 líneas del 09 y 287 del 10, todas con municipio 999); se excluyen del CSV.
PROVINCIAS_CERA = PROVINCIAS_INE | {"99"}
SUMAS_VERSIONADAS = Path(__file__).resolve().parents[2] / "datos/fuentes/infoelectoral_generales_historico/SHA256SUMS"
_SHA = re.compile(r"[0-9a-fA-F]{64}")
_SUMA = re.compile(r"([0-9a-fA-F]{64}) [ *](\S+)")
# Última columna (1-based) que se lee de cada fichero: una línea más corta está truncada.
_LARGO_MINIMO = {"candidaturas": 64, "mesas": 86, "votos": 36}


class GeneralesError(ValueError):
    """Entrada rechazada: `codigo` (GEN_*, estable) y `donde` («fichero:línea» o el fichero) para localizar la causa."""

    def __init__(self, codigo: str, detalle: str, donde: str | None = None):
        super().__init__(f"{codigo}: {donde + ': ' if donde else ''}{detalle}")
        self.codigo, self.donde = codigo, donde


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for bloque in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def prefijo(anio: int, mes: str) -> str:
    """Prefijo de los registros: tipo 02 (Congreso) + año + mes, p. ej. 02202307."""
    return f"02{int(anio):04d}{int(mes):02d}"


def nombres_ficheros(anio: int, mes: str) -> dict[str, str]:
    sufijo = f"02{int(anio) % 100:02d}{int(mes):02d}"
    return {"candidaturas": f"03{sufijo}.DAT", "mesas": f"09{sufijo}.DAT", "votos": f"10{sufijo}.DAT"}


def leer_sumas(ruta: Path) -> dict[str, str]:
    """`SHA256SUMS` (formato de `sha256sum`: `<sha256>  <nombre>`): nombre → sha256 en minúsculas. Falla cerrado si una línea no encaja o un nombre se repite."""
    out: dict[str, str] = {}
    for n, linea in enumerate(Path(ruta).read_text(encoding="utf-8").splitlines(), 1):
        if not linea.strip():
            continue
        m = _SUMA.fullmatch(linea)
        if not m:
            raise GeneralesError("GEN_SUMAS_INVALIDAS", f"línea que no es «<sha256>  <nombre>»: {linea[:80]!r}", f"{Path(ruta).name}:{n}")
        if m.group(2) in out:
            raise GeneralesError("GEN_SUMAS_INVALIDAS", f"{m.group(2)} repetido", f"{Path(ruta).name}:{n}")
        out[m.group(2)] = m.group(1).lower()
    return out


def sha256_esperado_de(zip_path: Path, explicito: str | None = None, sumas: Path | None = SUMAS_VERSIONADAS) -> str:
    """El sha256 que debe tener el ZIP: el de `sumas` (versionado) y/o el explícito. Sin ninguno, error; si difieren, error."""
    en_sumas = leer_sumas(sumas).get(Path(zip_path).name) if sumas and Path(sumas).is_file() else None
    if explicito and en_sumas and explicito.lower() != en_sumas:
        raise GeneralesError("GEN_SHA256_DISCREPANTE", f"--sha256 {explicito.lower()} difiere del versionado {en_sumas} para {Path(zip_path).name}")
    esperado = en_sumas or explicito
    if not esperado:
        raise GeneralesError("GEN_SHA256_AUSENTE", f"no hay sha256 esperado para {Path(zip_path).name}: añade su línea a SHA256SUMS (primera bajada) o pasa --sha256")
    return esperado.lower()


def _decodificar(crudo: bytes, donde: str) -> str:
    """ISO-8859-1 estricto: unos bytes que además son UTF-8 válido son un fichero recodificado (mojibake), no latin-1 legítimo."""
    if any(b >= 0x80 for b in crudo):
        try:
            crudo.decode("utf-8")
        except UnicodeDecodeError:
            pass
        else:
            raise GeneralesError("GEN_CODIFICACION", "bytes UTF-8 válidos en un fichero que debe ser ISO-8859-1", donde)
    return crudo.decode("iso-8859-1")


def _registros(zf: zipfile.ZipFile, miembro: str, pre: str, tipo: str):
    """(línea física, registro) de cada línea no vacía; cualquiera que no sea de la convocatoria o esté truncada es un error."""
    with zf.open(miembro) as fh:
        for n, crudo in enumerate(fh, 1):
            donde = f"{miembro}:{n}"
            linea = _decodificar(crudo, donde).rstrip("\r\n")
            if not linea:
                continue
            if not linea.startswith(pre):
                raise GeneralesError("GEN_LINEA_AJENA", f"no empieza por el prefijo {pre} de la convocatoria: {linea[:40]!r}", donde)
            if len(linea) < _LARGO_MINIMO[tipo]:
                raise GeneralesError("GEN_LINEA_CORTA", f"{len(linea)} caracteres; se leen hasta el {_LARGO_MINIMO[tipo]}", donde)
            yield n, linea


def _entero(linea: str, desde: int, hasta: int, donde: str, campo: str) -> int:
    texto = linea[desde - 1:hasta]
    if re.fullmatch(r"-[0-9]+", texto):
        raise GeneralesError("GEN_ENTERO_NEGATIVO", f"{campo} = {texto!r} (columnas {desde}-{hasta})", donde)
    if len(texto) != hasta - desde + 1 or not re.fullmatch(r"[0-9]+", texto):
        raise GeneralesError("GEN_ENTERO_INVALIDO", f"{campo} = {texto!r} no son {hasta - desde + 1} cifras (columnas {desde}-{hasta})", donde)
    return int(texto)


def _comprobar_provincia(linea: str, donde: str) -> None:
    cera = linea[13:16] == CERA_MUNICIPIO
    if linea[11:13] not in (PROVINCIAS_CERA if cera else PROVINCIAS_INE):
        raise GeneralesError("GEN_PROVINCIA_INVALIDA", f"provincia {linea[11:13]!r} fuera de la lista INE 01-52{' (y 99 en CERA)' if cera else ''}", donde)


def _clave_mesa(linea: str, donde: str) -> tuple[str, str, str, str, str]:
    seccion = linea[18:22].strip()
    if not seccion.isdigit():
        raise GeneralesError("GEN_SECCION_NO_NUMERICA", f"sección no numérica en el registro: {linea[:30]!r}", donde)
    return (linea[11:13], linea[13:16], linea[16:18], f"{int(seccion):03d}", linea[22:23])


def convertir(zip_path: Path, anio: int, mes: str, salida: Path, *, sha256_esperado: str | None = None,
              provincias: set[str] | None = None) -> dict:
    """Convierte el ZIP en un CSV por provincia y devuelve el manifiesto (también escrito en `salida/MANIFEST.json`).
    `sha256_esperado` es obligatorio (en el CLI sale de SHA256SUMS o de --sha256)."""
    zip_path, salida = Path(zip_path), Path(salida)
    if not sha256_esperado:
        raise GeneralesError("GEN_SHA256_AUSENTE", "sha256_esperado es obligatorio: lee el del SHA256SUMS versionado (sha256_esperado_de) o pásalo con --sha256")
    if not _SHA.fullmatch(sha256_esperado):
        raise GeneralesError("GEN_SHA256_INVALIDO", f"{sha256_esperado!r} no son 64 cifras hexadecimales")
    huella = sha256(zip_path)
    if huella != sha256_esperado.lower():
        raise GeneralesError("GEN_SHA256_DISTINTO", f"el ZIP Infoelectoral tiene sha256 {huella}, no el esperado {sha256_esperado.lower()}", zip_path.name)
    pre = prefijo(anio, mes)
    nombres = nombres_ficheros(anio, mes)
    if provincias:
        malas = sorted(p for p in provincias if p.zfill(2) not in PROVINCIAS_INE)
        if malas:
            raise GeneralesError("GEN_PROVINCIA_INVALIDA", f"--provincia {malas} fuera de la lista INE 01-52")
    filtro = {p.zfill(2) for p in provincias} if provincias else None

    siglas: dict[str, str] = {}
    donde_siglas: dict[str, str] = {}
    mesas: dict[tuple, dict[str, int]] = {}
    ccaa: dict[str, str] = {}
    cera: dict[str, dict[str, int]] = defaultdict(lambda: {"registros": 0, "blancos": 0, "nulos": 0, "votos_candidaturas": 0})
    votos: dict[tuple, dict[str, int]] = defaultdict(dict)

    with zipfile.ZipFile(zip_path) as zf:
        miembros = set(zf.namelist())
        faltan = [n for n in nombres.values() if n not in miembros]
        if faltan:
            raise GeneralesError("GEN_FICHEROS_AUSENTES", f"faltan ficheros en el ZIP: {faltan}", zip_path.name)
        for n, linea in _registros(zf, nombres["candidaturas"], pre, "candidaturas"):
            donde = f"{nombres['candidaturas']}:{n}"
            codigo = linea[8:14]
            if codigo in siglas:
                raise GeneralesError("GEN_CANDIDATURA_REPETIDA", f"el código {codigo!r} ya está en la línea {donde_siglas[codigo].rsplit(':', 1)[1]} del mismo fichero", donde)
            siglas[codigo] = linea[14:64].strip()
            donde_siglas[codigo] = donde
        for n, linea in _registros(zf, nombres["mesas"], pre, "mesas"):
            donde = f"{nombres['mesas']}:{n}"
            _comprobar_provincia(linea, donde)
            if filtro and linea[11:13] not in filtro:
                continue
            blancos = _entero(linea, 66, 72, donde, "blancos")
            nulos = _entero(linea, 73, 79, donde, "nulos")
            cand = _entero(linea, 80, 86, donde, "votos a candidaturas")
            if linea[13:16] == CERA_MUNICIPIO:
                c = cera[linea[11:13]]
                c["registros"] += 1
                c["blancos"] += blancos
                c["nulos"] += nulos
                c["votos_candidaturas"] += cand
                continue
            clave = _clave_mesa(linea, donde)
            if clave in mesas:
                raise GeneralesError("GEN_MESA_DUPLICADA", f"mesa {clave} ya declarada en el fichero 09", donde)
            ccaa[clave[0]] = linea[9:11]
            mesas[clave] = {"censo": _entero(linea, 24, 30, donde, "censo"), "blancos": blancos, "nulos": nulos, "votos_candidaturas": cand}
        for n, linea in _registros(zf, nombres["votos"], pre, "votos"):
            donde = f"{nombres['votos']}:{n}"
            _comprobar_provincia(linea, donde)
            if (filtro and linea[11:13] not in filtro) or linea[13:16] == CERA_MUNICIPIO:
                continue
            clave = _clave_mesa(linea, donde)
            if clave not in mesas:
                raise GeneralesError("GEN_VOTO_SIN_MESA", f"votos de la mesa {clave}, ausente del fichero 09", donde)
            codigo = linea[23:29]
            if codigo not in siglas:
                raise GeneralesError("GEN_CANDIDATURA_SIN_SIGLAS", f"candidatura {codigo!r} sin siglas en el fichero 03", donde)
            if codigo in votos[clave]:
                raise GeneralesError("GEN_CANDIDATURA_REPETIDA_EN_MESA", f"candidatura {codigo!r} repetida en la mesa {clave}", donde)
            votos[clave][codigo] = _entero(linea, 30, 36, donde, "votos")

    mal = [k for k, f in mesas.items() if sum(votos.get(k, {}).values()) != f["votos_candidaturas"]]
    if mal:
        raise GeneralesError("GEN_SUMA_NO_CUADRA", f"{len(mal)} mesas con votos del fichero 10 distintos de los del 09; p. ej. {mal[0]}")
    if not mesas:
        raise GeneralesError("GEN_SIN_MESAS", "el ZIP no trae ninguna mesa de esa convocatoria")

    por_prov: dict[str, list[tuple]] = defaultdict(list)
    for k in mesas:
        por_prov[k[0]].append(k)
    salida.mkdir(parents=True, exist_ok=True)
    fecha = f"{int(anio):04d}-{int(mes):02d}"
    provincias_out = {}
    for prov in sorted(por_prov):
        claves = sorted(por_prov[prov])
        csv_path = salida / f"generales_{fecha}_{prov}.csv"
        with csv_path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=CAMPOS)
            w.writeheader()
            for k in claves:
                for codigo in sorted(votos[k]):
                    w.writerow({"codigo_ccaa": ccaa[prov], "codigo_provincia": prov, "codigo_municipio": k[1],
                                "codigo_distrito": k[2], "codigo_seccion": k[3], "codigo_mesa": k[4],
                                "partido": siglas[codigo], "votos": votos[k][codigo]})
        v = sum(mesas[k]["votos_candidaturas"] for k in claves)
        b = sum(mesas[k]["blancos"] for k in claves)
        n = sum(mesas[k]["nulos"] for k in claves)
        provincias_out[prov] = {
            "ccaa": ccaa[prov], "mesas": len(claves), "secciones": len({k[:4] for k in claves}),
            "partidos": len({c for k in claves for c in votos[k]}), "censo": sum(mesas[k]["censo"] for k in claves),
            "votos_candidaturas": v, "blancos": b, "nulos": n, "votantes": v + b + n,
            "cera_excluido": dict(cera.get(prov, {"registros": 0, "blancos": 0, "nulos": 0, "votos_candidaturas": 0})),
            "csv": csv_path.name, "csv_sha256": sha256(csv_path),
        }
    manifiesto = {"schema": "ddd.infoelectoral-generales/1.0", "eleccion": fecha, "zip": zip_path.name,
                  "zip_sha256": huella, "provincias": provincias_out}
    (salida / "MANIFEST.json").write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifiesto


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--zip", required=True, type=Path)
    ap.add_argument("--anio", required=True, type=int)
    ap.add_argument("--mes", required=True)
    ap.add_argument("--salida", required=True, type=Path)
    ap.add_argument("--sha256", help="sha256 esperado del ZIP; obligatorio si SHA256SUMS no trae la línea del ZIP (si ambos se dan, deben coincidir)")
    ap.add_argument("--sumas", type=Path, default=SUMAS_VERSIONADAS, help="SHA256SUMS versionado (por defecto, el de datos/fuentes/infoelectoral_generales_historico/)")
    ap.add_argument("--provincia", action="append", help="código INE de 2 cifras; repetible (por defecto, todas)")
    a = ap.parse_args(argv)
    try:
        m = convertir(a.zip, a.anio, a.mes, a.salida, sha256_esperado=sha256_esperado_de(a.zip, a.sha256, a.sumas),
                      provincias=set(a.provincia or []) or None)
    except GeneralesError as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 2
    print(f"{m['eleccion']}: {len(m['provincias'])} provincias, "
          f"{sum(p['mesas'] for p in m['provincias'].values())} mesas, zip sha256 {m['zip_sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
