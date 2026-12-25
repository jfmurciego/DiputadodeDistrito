#!/usr/bin/env python3
"""Tabla de tiempos del motor por territorio, alerta ×2 y ajuste de escala (M-A3-18, M-A3-10).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Tiempos del motor con alerta ×2
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo (solo biblioteca estándar; no ejecuta el motor).
MOTIVO: la auditoría del 18-12 (a3, M-A3-18 y M-A3-10) halló que no hay una tabla de cuánto tarda el motor por territorio ni una
  alarma si un cambio lo vuelve el doble de lento; solo había una cifra suelta (Álava: M04 14,3 s, M05 4,8 s, M06 1,9 s).
QUÉ HACE: lee los `RESULTADO.json` de la batería (`bateria_motor.py motor`, claves `tiempos` y `cpu`) y la `VALIDACION.json` contigua (nº de
  secciones); escribe la referencia versionada `documentacion/tiempos_motor_referencia.json` (generar), la imprime como tabla Markdown
  (tabla), compara una medición nueva con la referencia del MISMO territorio y sale 1 si algún tiempo la supera más de ×2 (comprobar), y
  ajusta la tendencia del tiempo de M04/M05 con el nº de secciones y K sin predecir fuera del rango medido (ajustar).
NO HACE: ejecutar el motor (la CI no mide tiempos: los mide `medir_escala_motor.py` en local), comparar equipos distintos (una referencia
  vale solo para el equipo anotado en ella) ni tocar nada fuera de `--salida`.
REGLA DE ALERTA: un tiempo nuevo alerta si supera `factor` × referencia (por defecto 2) Y la diferencia es mayor que `margen` segundos
  (por defecto 1): la batería redondea a 0,1 s y un módulo de 0,1 s que pasa a 0,3 s no es una regresión.

MÉTRICA: `pared` (reloj, `RESULTADO.json.tiempos`) o `cpu` (CPU de los procesos hijo, `RESULTADO.json.cpu`, que añade
  `medir_escala_motor.py`). En una máquina compartida el reloj de un mismo módulo se duplica con la carga y la CPU casi no; la referencia
  guarda la métrica con que se midió y `comprobar` compara en esa misma.

Uso: python motor/herramientas/tiempos_motor.py generar --resultados bateria/motor/7.4.4 --metrica cpu \\
         --equipo "..." --fecha AAAA-MM-DD --fuentes "..." [--sinteticas sinteticas.json] --salida documentacion/tiempos_motor_referencia.json
     python motor/herramientas/tiempos_motor.py tabla
     python motor/herramientas/tiempos_motor.py comprobar --resultados bateria/motor/7.4.4 [--factor 2] [--margen 1] [--exigir-referencia]
     python motor/herramientas/tiempos_motor.py ajustar [--modulo M04] [--solo reales|sinteticas] [--n-min N] [--predecir N K]
Salida: código 0 si no hay alerta, 1 si algún tiempo supera la referencia, 2 si falta un fichero o el dato es inválido.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REFERENCIA = ROOT / "documentacion" / "tiempos_motor_referencia.json"
ESQUEMA = "ddd.tiempos-motor/1.0"
FACTOR = 2.0
MARGEN_S = 1.0
# Pasos que mide la batería (`entradas_uno`: M01-M03; `motor_uno`: unidades, M04-M06 y validación). `adquisicion` no está: depende del disco.
PASOS = ("M01", "M02", "M03", "unidades", "M04", "M05", "M06", "validacion")
COLUMNAS_TABLA = ("M01", "M02", "M03", "M04", "M05", "M06")
MARCA_INICIO = "<!-- tabla-tiempos:inicio -->"
MARCA_FIN = "<!-- tabla-tiempos:fin -->"


class DatoInvalido(ValueError):
    """Un fichero de tiempos no cumple el esquema (se sale con 2, nunca con un respaldo silencioso)."""


# --------------------------------------------------------------------------- lectura de la batería
def _json(ruta: Path) -> dict:
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise DatoInvalido(f"{ruta}: no se puede leer ({exc})") from exc


def _numeros(d: dict | None) -> dict[str, float]:
    return {k: float(v) for k, v in (d or {}).items() if k in PASOS and isinstance(v, (int, float)) and not isinstance(v, bool)}


def leer_resultados(carpeta: Path, entradas: Path | None = None, metrica: str = "pared") -> dict[str, dict]:
    """`{territorio: {estado, validacion, secciones, K, tiempos}}` de todos los `RESULTADO.json` bajo ``carpeta``.

    El nº de secciones sale de la `VALIDACION.json` contigua (`sections`); los tiempos de M01-M03, de `entradas/<t>/ENTRADAS.json`.
    ``metrica`` = "pared" (clave `tiempos`: segundos de reloj, lo que da la batería) o "cpu" (clave `cpu` que añade `medir_escala_motor.py`:
    CPU de los procesos hijo, que una máquina compartida casi no altera).
    Un territorio repetido es un error (dos versiones de M05 en la misma carpeta darían una referencia ambigua)."""
    out: dict[str, dict] = {}
    for f in sorted(Path(carpeta).rglob("RESULTADO.json")):
        r = _json(f)
        t = r.get("territorio")
        if not t:
            raise DatoInvalido(f"{f}: sin `territorio`")
        if t in out:
            raise DatoInvalido(f"{t}: aparece dos veces bajo {carpeta} (usa la carpeta de una sola versión de M05)")
        vf = f.parent / "VALIDACION.json"
        val = _json(vf) if vf.is_file() else {}
        if metrica not in ("pared", "cpu"):
            raise DatoInvalido(f"métrica desconocida {metrica!r}")
        tiempos = _numeros(r.get("tiempos" if metrica == "pared" else "cpu"))
        if metrica == "cpu" and r.get("estado") == "OK" and not tiempos:
            raise DatoInvalido(f"{t}: sin clave `cpu` en {f} (se mide con medir_escala_motor.py)")
        if metrica == "pared" and entradas is not None and (Path(entradas) / t / "ENTRADAS.json").is_file():
            tiempos = {**_numeros(_json(Path(entradas) / t / "ENTRADAS.json").get("tiempos")), **tiempos}
        out[t] = {"estado": r.get("estado"), "validacion": r.get("validacion"),
                  "secciones": val.get("sections") or r.get("secciones"), "K": r.get("K"), "tiempos": tiempos}
    if not out:  # una carpeta equivocada o vacía no debe dar «sin alertas»
        raise DatoInvalido(f"sin ningún RESULTADO.json bajo {carpeta}")
    return out


def _nombre(t: str) -> str:
    """Nombre del territorio según su contrato (`meta.territory`), por expresión regular: sin PyYAML."""
    for sufijo in ("_2025", "_2026"):
        f = ROOT / "motor" / "territorios" / t / "config" / f"{t}{sufijo}.yaml"
        if f.is_file():
            m = re.search(r"(?m)^  territory:\s*(.+?)\s*$", f.read_text(encoding="utf-8"))
            if m:
                return m.group(1).strip("'\"")
    return ""


def generar(resultados: dict[str, dict], *, equipo: str, fecha: str, sinteticas: list[dict] | None = None, m05: str = "7.4.4",
            fuentes: str = "", metrica: str = "pared") -> dict:
    """Referencia: solo entran los territorios que la batería dio por buenos (estado OK y validación PASS) y con secciones y K."""
    terr: dict[str, dict] = {}
    for t, r in sorted(resultados.items()):
        if r.get("estado") != "OK" or r.get("validacion") != "PASS":
            continue
        if not r.get("secciones") or not r.get("K"):
            raise DatoInvalido(f"{t}: falta nº de secciones o K (¿falta VALIDACION.json junto a RESULTADO.json?)")
        terr[t] = {"nombre": _nombre(t), "secciones": int(r["secciones"]), "K": int(r["K"]), "tiempos": dict(sorted(r["tiempos"].items()))}
    sint = []
    for f in sinteticas or []:  # todas las rejillas, con su estado (una que no acabó consta, pero no es un punto de la tendencia)
        sint.append({**{k: v for k, v in f.items() if k not in ("tiempos", "cpu", "carga", "total_s")}, "tiempos": dict(f["cpu"] if metrica == "cpu" else f["tiempos"])})
    ref = {"esquema": ESQUEMA, "fecha": fecha, "equipo": equipo, "m05": m05, "fuentes": fuentes, "metrica": metrica,
           "factor_alerta": FACTOR, "margen_s": MARGEN_S, "territorios": terr, "sinteticas": sint}
    validar(ref)
    return ref


# --------------------------------------------------------------------------- esquema y tabla
def validar(ref: dict) -> None:
    """Coherencia interna de la referencia; lanza DatoInvalido con el primer fallo."""
    if ref.get("esquema") != ESQUEMA:
        raise DatoInvalido(f"esquema {ref.get('esquema')!r}, se esperaba {ESQUEMA!r}")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(ref.get("fecha", ""))):
        raise DatoInvalido("fecha no es AAAA-MM-DD")
    if not str(ref.get("equipo", "")).strip():
        raise DatoInvalido("falta el equipo en el que se midió")
    if ref.get("metrica") not in ("pared", "cpu"):
        raise DatoInvalido(f"metrica {ref.get('metrica')!r}: debe ser 'pared' o 'cpu'")
    for t, d in (ref.get("territorios") or {}).items():
        _validar_fila(t, d)
    for i, d in enumerate(ref.get("sinteticas") or []):
        _validar_fila(f"sintética {i}", d)


def _validar_fila(t: str, d: dict) -> None:
    for campo in ("secciones", "K"):
        if not isinstance(d.get(campo), int) or isinstance(d.get(campo), bool) or d[campo] < 1:
            raise DatoInvalido(f"{t}: {campo} debe ser un entero positivo")
    if d["K"] > d["secciones"]:
        raise DatoInvalido(f"{t}: K={d['K']} mayor que las {d['secciones']} secciones")
    tiempos = d.get("tiempos")
    if not isinstance(tiempos, dict) or not tiempos:
        raise DatoInvalido(f"{t}: sin tiempos")
    for k, v in tiempos.items():
        if k not in PASOS:
            raise DatoInvalido(f"{t}: paso desconocido {k!r}")
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v < 0:
            raise DatoInvalido(f"{t}: tiempo {k}={v!r} no es un número finito no negativo")


def _s(v: float | None) -> str:
    return "—" if v is None else f"{v:.1f}".replace(".", ",")


def tabla_md(ref: dict) -> str:
    """Tabla Markdown determinista (orden por nº de secciones y luego id); la usa el documento y la comprueba el test."""
    cab = "| Territorio | Secciones | K | " + " | ".join(f"{c} (s)" for c in COLUMNAS_TABLA) + " | M04+M05+M06 (s) |"
    lineas = [cab, "|" + "---|" * (len(COLUMNAS_TABLA) + 4)]
    for t, d in sorted(ref["territorios"].items(), key=lambda kv: (kv[1]["secciones"], kv[0])):
        tm = d["tiempos"]
        total = sum(tm[k] for k in ("M04", "M05", "M06")) if all(k in tm for k in ("M04", "M05", "M06")) else None
        nombre = f" {d['nombre']}" if d.get("nombre") else ""
        lineas.append(f"| {t}{nombre} | {d['secciones']} | {d['K']} | " + " | ".join(_s(tm.get(c)) for c in COLUMNAS_TABLA) + f" | {_s(total)} |")
    return "\n".join(lineas)


# --------------------------------------------------------------------------- alerta ×2
def comparar(ref: dict, medidas: dict[str, dict], *, factor: float = FACTOR, margen: float = MARGEN_S) -> list[dict]:
    """Una fila por (territorio, paso): `ESTADO` = OK | SUPERA | SIN_REFERENCIA | NO_MEDIDO.

    SUPERA exige nuevo > factor × referencia (estrictamente) Y nuevo − referencia > margen. Un territorio ausente de la referencia
    no se compara con otro (SIN_REFERENCIA); uno cuya batería no acabó en OK/PASS no aporta tiempos (NO_MEDIDO)."""
    filas: list[dict] = []
    for t, m in sorted(medidas.items()):
        base = (ref.get("territorios") or {}).get(t)
        if m.get("estado") != "OK" or m.get("validacion") != "PASS":
            filas.append({"territorio": t, "paso": "", "estado": "NO_MEDIDO", "detalle": f"estado={m.get('estado')} validacion={m.get('validacion')}"})
            continue
        if base is None:
            filas.append({"territorio": t, "paso": "", "estado": "SIN_REFERENCIA", "detalle": "no está en la referencia"})
            continue
        for paso, nuevo in sorted(m["tiempos"].items()):
            if paso not in base["tiempos"]:
                continue
            r = base["tiempos"][paso]
            sup = nuevo > factor * r and nuevo - r > margen
            filas.append({"territorio": t, "paso": paso, "estado": "SUPERA" if sup else "OK", "nuevo": nuevo, "referencia": r,
                          "veces": round(nuevo / r, 2) if r > 0 else None,
                          "detalle": f"{nuevo:.1f} s frente a {r:.1f} s (límite {max(factor * r, r + margen):.1f} s)"})
    return filas


# --------------------------------------------------------------------------- ajuste de tendencia (sin NumPy)
def _resolver(A: list[list[float]], b: list[float]) -> list[float]:
    n = len(b)
    M = [fila[:] + [b[i]] for i, fila in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-12:
            raise DatoInvalido("ajuste imposible: las columnas son colineales (¿todos los puntos con el mismo N o K?)")
        M[c], M[p] = M[p], M[c]
        for r in range(n):
            if r != c:
                f = M[r][c] / M[c][c]
                M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    return [M[i][n] / M[i][i] for i in range(n)]


def _mco(X: list[list[float]], y: list[float]) -> list[float]:
    p = len(X[0])
    return _resolver([[sum(f[i] * f[j] for f in X) for j in range(p)] for i in range(p)], [sum(f[i] * v for f, v in zip(X, y)) for i in range(p)])


MODELOS = {
    # nombre: (columnas de la regresión dado (N, K), transformación de t, descripción)
    "potencia_N": ("t = a·N^b", lambda N, K: [1.0, math.log(N)], "log"),
    "potencia_N_K": ("t = a·N^b·K^c", lambda N, K: [1.0, math.log(N), math.log(K)], "log"),
    "lineal_logN": ("t = a + b·ln N", lambda N, K: [1.0, math.log(N)], "lin"),
}


def _predice(modelo: str, coef: list[float], N: float, K: float) -> float:
    z = sum(c * x for c, x in zip(coef, MODELOS[modelo][1](N, K)))
    return math.exp(z) if MODELOS[modelo][2] == "log" else z


def puntos(ref: dict, paso: str, solo: str = "todos", n_min: int = 0) -> list[tuple[int, int, float]]:
    """(secciones, K, segundos) de los territorios reales y/o de las rejillas sintéticas con ese paso y al menos ``n_min`` secciones.
    ``solo``: "reales", "sinteticas" o "todos". Con N pequeño manda el arranque de Python (~1 s por módulo), no el algoritmo."""
    filas = []
    if solo in ("reales", "todos"):
        filas += list((ref.get("territorios") or {}).values())
    if solo in ("sinteticas", "todos"):
        filas += [d for d in (ref.get("sinteticas") or []) if d.get("estado", "OK") == "OK"]
    return [(d["secciones"], d["K"], d["tiempos"][paso]) for d in filas
            if paso in d["tiempos"] and d["tiempos"][paso] > 0 and d["secciones"] >= n_min]


def ajustar(ref: dict, paso: str = "M04", solo: str = "todos", n_min: int = 0) -> dict:
    """Ajusta los tres modelos a los puntos medidos; devuelve coeficientes, error relativo medio y máximo (en tiempo, no en logaritmo)
    y el rango medido: fuera de ese rango no se predice (`predecir` devuelve None)."""
    pts = puntos(ref, paso, solo, n_min)
    if len(pts) < 4:
        raise DatoInvalido(f"{paso}: hay {len(pts)} puntos medidos; se necesitan al menos 4 para ajustar")
    out: dict = {"paso": paso, "puntos": len(pts), "rango": {"secciones": [min(p[0] for p in pts), max(p[0] for p in pts)],
                                                              "K": [min(p[1] for p in pts), max(p[1] for p in pts)],
                                                              "segundos": [min(p[2] for p in pts), max(p[2] for p in pts)]}, "modelos": {}}
    for nombre, (forma, cols, tipo) in MODELOS.items():
        coef = _mco([cols(N, K) for N, K, _ in pts], [math.log(t) if tipo == "log" else t for _, _, t in pts])
        err = [abs(_predice(nombre, coef, N, K) / t - 1) for N, K, t in pts]
        out["modelos"][nombre] = {"forma": forma, "coef": coef, "error_relativo_medio": sum(err) / len(err), "error_relativo_max": max(err)}
    return out


def predecir(ajuste: dict, modelo: str, N: float, K: float) -> float | None:
    """Segundos previstos, o None si (N, K) cae fuera del rango medido: no se extrapola."""
    r = ajuste["rango"]
    if not (r["secciones"][0] <= N <= r["secciones"][1] and r["K"][0] <= K <= r["K"][1]):
        return None
    return _predice(modelo, ajuste["modelos"][modelo]["coef"], N, K)


# --------------------------------------------------------------------------- línea de órdenes
def _cargar_ref(ruta: str | None) -> dict:
    ref = _json(Path(ruta) if ruta else REFERENCIA)
    validar(ref)
    return ref


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generar", help="escribe la referencia desde los RESULTADO.json de la batería")
    g.add_argument("--resultados", required=True)
    g.add_argument("--entradas")
    g.add_argument("--equipo", required=True)
    g.add_argument("--fecha", required=True)
    g.add_argument("--m05", default="7.4.4")
    g.add_argument("--fuentes", default="")
    g.add_argument("--sinteticas", help="JSON con la lista de rejillas medidas por medir_escala_motor.py")
    g.add_argument("--metrica", choices=("pared", "cpu"), default="pared")
    g.add_argument("--salida", required=True)
    t = sub.add_parser("tabla", help="imprime la tabla Markdown de la referencia")
    t.add_argument("--referencia")
    c = sub.add_parser("comprobar", help="sale 1 si algún tiempo supera factor × la referencia del mismo territorio")
    c.add_argument("--resultados", required=True)
    c.add_argument("--entradas")
    c.add_argument("--referencia")
    c.add_argument("--factor", type=float, default=FACTOR)
    c.add_argument("--margen", type=float, default=MARGEN_S)
    c.add_argument("--exigir-referencia", action="store_true", help="un territorio sin referencia también falla")
    a = sub.add_parser("ajustar", help="tendencia del tiempo de M04/M05 con N y K; no extrapola")
    a.add_argument("--referencia")
    a.add_argument("--modulo", default="M04", choices=("M04", "M05", "M06"))
    a.add_argument("--solo", default="todos", choices=("todos", "reales", "sinteticas"))
    a.add_argument("--n-min", dest="n_min", type=int, default=0, help="descarta los puntos con menos secciones (dominados por el arranque)")
    a.add_argument("--predecir", nargs=2, type=float, metavar=("N", "K"))
    args = ap.parse_args(argv)
    try:
        if args.cmd == "generar":
            sint = json.loads(Path(args.sinteticas).read_text(encoding="utf-8")) if args.sinteticas else []
            ref = generar(leer_resultados(Path(args.resultados), Path(args.entradas) if args.entradas else None, args.metrica),
                          equipo=args.equipo, fecha=args.fecha, sinteticas=sint, m05=args.m05, fuentes=args.fuentes, metrica=args.metrica)
            Path(args.salida).write_text(json.dumps(ref, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"{len(ref['territorios'])} territorios y {len(ref['sinteticas'])} rejillas en {args.salida}")
            return 0
        if args.cmd == "tabla":
            print(tabla_md(_cargar_ref(args.referencia)))
            return 0
        if args.cmd == "comprobar":
            ref = _cargar_ref(args.referencia)  # se compara en la métrica en que se midió la referencia
            filas = comparar(ref, leer_resultados(Path(args.resultados), Path(args.entradas) if args.entradas else None, ref["metrica"]),
                             factor=args.factor, margen=args.margen)
            for f in filas:
                if f["estado"] != "OK":
                    print(f"{f['estado']}: {f['territorio']} {f['paso']} {f['detalle']}".replace("  ", " "))
            mal = [f for f in filas if f["estado"] == "SUPERA" or (args.exigir_referencia and f["estado"] == "SIN_REFERENCIA")]
            print(f"{len(filas)} comparaciones, {sum(f['estado'] == 'SUPERA' for f in filas)} por encima de ×{args.factor:g}")
            return 1 if mal else 0
        aj = ajustar(_cargar_ref(args.referencia), args.modulo, args.solo, args.n_min)
        print(json.dumps(aj, indent=1, ensure_ascii=False))
        if args.predecir:
            for nombre in aj["modelos"]:
                p = predecir(aj, nombre, *args.predecir)
                print(f"{nombre}: " + ("fuera de lo medido, sin predicción" if p is None else f"{p:.1f} s"))
        return 0
    except DatoInvalido as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
