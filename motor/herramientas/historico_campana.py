#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Histórico de generales en el Gestor 2.0: plan y ejecución del paso A por provincia y elección (T-113).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.7.1 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS 1.7.1 (M-A5-04): la puerta del paso A acepta también PASS_WITH_UNDECLARED_LOSS de M07 con el mismo tope (0,1 %; D-70) que PASS_WITH_DECLARED_EXCEPTIONS; solo cambia la etiqueta de M07.
CAMBIOS 1.7.0 (T-772, run 48144711177: nac01 cayó con CERTIFICATE_VERIFY_FAILED al bajar seccionado_2023.zip de www.ine.es): todas las descargas del Paso A con clave y sha256 en
  fuentes_r2.json (seccionado_2023 y los seccionados 2012-2024 del mapa 2025) usan R2 antes que el sitio (`_bajar_seccionado`, núcleo común `_bajar_r2_primero`, del que
  `_bajar_espejo` es ahora un caso). Mismo contrato que T-769: el sitio solo vale con el sha256 fijado y nunca se desactiva TLS; sin copia válida, ESPEJO_SIN_COPIA_VALIDA con fuente, URL y clave de R2. Ningún sha fijado cambia.
CAMBIOS 1.6.0 (T-769, run 48128077444: nac01 cayó con HUELLA_DISTINTA porque el Observatorio cambió 201911/sekzioa/01.json): el fichero del espejo se toma
  de R2 por su clave y su sha256 de motor/orchestracion/fuentes_r2.json ANTES que del sitio vivo (`_bajar_espejo`, vía fuente_r2.bajar). Sin objeto en R2 o sin
  credenciales, sigue el sitio vivo como hasta ahora, y solo vale si su sha256 es el fijado (política sin cambios). Objeto de R2 con otro sha256, o índice de R2 que no
  coincide con el manifiesto: falla cerrado sin probar el sitio (ESPEJO_R2_HUELLA_DISTINTA / ESPEJO_R2_INDICE_DISTINTO). Sitio con otro sha256 y sin espejo: falla con
  ESPEJO_SIN_COPIA_VALIDA (fuente, clave R2, sha esperado y obtenido). Ningún sha fijado cambia. Control de provincia (`_comprobar_provincia`): antes de usar el fichero (de R2 o del sitio) sus secciones deben ser de la provincia pedida; si no, FICHERO_DE_OTRA_PROVINCIA. `_bajar` añade bytes, content-type y primeros 80 bytes al HUELLA_DISTINTA. El resto, idéntico.
CAMBIOS: 1.5.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS 1.5.0 (T-343): el contraste con el BOE acepta el mapa espejo→sigla BOE acreditado con ficheros
  (motor/configuracion/alias_siglas_boe_espejo.csv, generado por motor/herramientas/alias_boe_espejo.py con sha256 del espejo, del documento y del CSV
  del BOE): una sigla del BOE sin sigla igual en el espejo se compara con la SUMA de las siglas del espejo del alias, solo si el sha256 del
  fichero de espejo usado coincide con el de la fila. Sin alias acreditado, la sigla queda en `sin_homologar` y la provincia FALLA;
  `contraste_boe.alias`, `no_acreditados` y `aviso` (coaliciones no comparables entre elecciones) van al JSON de la puerta.
CAMBIOS 1.4.0 (T-342): puerta del histórico por territorio y elección (ficha 2026-11-14_historico-paso-a-49x6): M07 PASS, o
  PASS_WITH_DECLARED_EXCEPTIONS con votos sin asignar ≤ 0,1 % (2011: Alicante, Lugo, León, Orense y Asturias heredan D-70: tope = sus votos perdidos medidos, por provincia),
  Y contraste por provincia y por partido con cobertura total (partido sin homologar → falla) (el CSV solo trae partidos con escaño estatal) con el CSV oficial del BOE (`motor/configuracion/resultados_oficiales_congreso_<año>.csv`) con la TOLERANCIA de
  cuadre_historico_espana.py (0,10; el espejo nunca supera a la oficial). Falla cerrado: sin CSV BOE, sin reconciliación o sin el espejo, sin la provincia
  en el CSV, la puerta NO pasa. `PUERTA_*.json` lleva m07, perdidos, perdidos_pct, contraste_boe e informativo_ganador (no bloquea).
CAMBIOS 1.3.0 (T-334): `_m06` busca el territorio en datos/abiertos/INDEX.json con `en_mapa` (el Gestor pasa ids nacNN y el INDEX conserva los viejos: KeyError antes);
  `registro_tabla` verifica el sha256 de la tabla contra el de motor/configuracion/equivalencia_seccionado_ine_<año>_a_2023.json (T-328)
  y falla cerrado (TABLA_SHA256_DISTINTO) si no coincide; la PUERTA vuelca `m07` (PASS o PASS_WITH_DECLARED_EXCEPTIONS, sin reducirlo a PASS) y
  `perdidos` (votos sin asignar) de la reconciliación de M07; pasa `--mapa` a historico_m07m08.py.
CAMBIOS 1.2.0 (T-329): `--mapa 2023` (por defecto, D-105): el paso A lleva los votos de cada sección histórica al mapa vigente 2023 con la
  tabla motor/configuracion/equivalencia_seccionado_ine_<año>_a_2023.csv (T-328) y la regla de M07 7.4.0 (la sección partida va ENTERA al
  distrito de mayor población, sin repartir votos); el paquete lleva los votos por sección histórica y el contrato declara
  section_reconciliation.equivalence_table (M07 la aplica); la participación se lleva con la misma regla. `--mapa 2025` conserva el
  camino anterior (reagregación de T-83 con reparto por población). Con 2023 no hay paso B: la puerta es M07 PASS.
CAMBIOS: 1.1.0 (T-123): soporta las cinco generales 2011-2023 (2011, 2015, 2016, 2019-04 y 2019-11) con el mismo paso A y
  la misma puerta; `plan` añade `prueba` (primer territorio, lote de prueba antes del resto).
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: D-10, D-12 y D-22 del propietario: la opción «histórico» del «0 Gestor de Campañas» ejecuta el paso A de T-83
  (reagregacion_historico.py --paquete + historico_m07m08.py) en las 52 provincias, una elección por campaña,
  empezando por 2019-11. Motor repetible: cada ejecución regenera desde fuentes con huella, nada se reutiliza.
CAMBIOS 1.1.1 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
ANTERIOR: archivo/legacy/herramientas/historico_campana_v1.7.0_20261218.py
ANTERIOR (1.7.0): archivo/legacy/herramientas/historico_campana_v1.6.0_20261208.py
QUÉ HACE: `plan(ids, eleccion)` comprueba por territorio lo que el paso A necesita (elección soportada, M06 publicado en
  datos/abiertos/INDEX.json, composición en motor/datos/composicion/, fichero del espejo T-89 en su manifiesto) y devuelve la
  matriz; lo pedido y no soportado falla con NoDisponible; con «todos» se omite y se informa.
  `ejecutar` (un territorio, en el runner): reconstruye seccionado 2025 y padrón 65034 desde motor/inputs/partes (sha256),
  baja el M06 del blob (sha256 contra INDEX), el fichero del espejo de la elección (sha256 del manifiesto) y los
  seccionados INE históricos (sha256 de T-83/T-85), ejecuta el paso A y deja el resultado en `--salida`.
  Puerta: código 0 solo si el cuadre del paso B es exacto, M07 da PASS y el ganador coincide con B en cada distrito.
NO HACE: publicar (la 04 del histórico no está adaptada: publicar = «sí» falla al planificar), ni escribir en
  datos/resultados/historico/ del repositorio (el resultado va al artefacto del run).
Uso: python motor/herramientas/historico_campana.py ejecutar --territorio nac22 --eleccion 201911 --salida DIR
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path
import sys as _sys_t220  # noqa: E402
from pathlib import Path as _Path_t220  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)
if str(_Path_t220(__file__).resolve().parents[1]) not in _sys_t220.path:
    _sys_t220.path.insert(0, str(_Path_t220(__file__).resolve().parents[1]))
from ddd_core.territorio_ids import mismo_territorio, fichero_por_id, en_mapa  # noqa: E402  (T-220: id viejo o nuevo)

ROOT = Path(__file__).resolve().parents[2]
SOPORTADAS = ("201111", "201512", "201606", "201904", "201911")
CLAVES = {"histórico: generales 2019-11": "201911", "histórico: generales 2019-04": "201904",
          "histórico: generales 2016": "201606", "histórico: generales 2015": "201512",
          "histórico: generales 2011": "201111"}
ESPEJO = "orchestracion/fuente_nazioenbehatokia.json"
INDEX = "datos/abiertos/INDEX.json"
INE = "https://www.ine.es/prodyser/cartografia/seccionado_{}.zip"
# Huellas de los seccionados INE históricos usados en T-85/T-83 (datos/resultados/historico/MANIFEST.json).
# clave de elección del espejo → año del seccionado INE de esa elección (T-306 §3); la tabla año→2023 es de T-328.
ANIO_SECCIONADO = {"201111": "2012", "201512": "2015", "201606": "2016", "201904": "2019", "201911": "2020"}
SHA_2023 = "7a15e700a4592d793230441cfcb4b72e40979998aef019ca644389271886bf1f"
MAPAS = ("2023", "2025")
HISTORICOS = {
    "2012": "772ad76b84e1b3bb9293a5595d2ccafa06f21a3a58ccc96a9ec5dadd99e46c4a",
    "2015": "50dda58ed4afb57c7f1f38e6b6b8150768efaa225bfc3a523b9c210a2a218c03",
    "2016": "3410af763bfe58d1b0f9c0d0038cbdd6417e0f3f6d0fce6a3e70bef64c84b3e1",
    "2019": "656119dadadb57ef3fa9d20a8ba33399fe606e553c9fef3fc338786e52fae967",
    "2020": "07544bb49256e9e9f290b6f459a0a833e69c97900eb840c3f5bbe863914ede6e",
    "2024": "df931fa0d372808eb81abb2f2645ed5ecccbd6ed397b85db656980748ddd6bf7",
}


class NoDisponible(ValueError):
    """Histórico pedido que todavía no se puede lanzar."""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _json(root: Path, rel: str) -> dict:
    return json.loads((root / rel).read_text(encoding="utf-8"))


def tabla_2023(clave: str, root: Path = ROOT) -> Path:
    return raiz_motor(root) / f"configuracion/equivalencia_seccionado_ine_{ANIO_SECCIONADO[clave]}_a_2023.csv"


def registro_tabla(tabla: Path, root: Path = ROOT) -> dict:
    """Registro `section_reconciliation.equivalence_table` del contrato (ruta relativa al repo, sha256 y columnas). El sha256 se
    comprueba contra el que fija el JSON de la tabla (T-328): no se acepta una tabla que solo coincide consigo misma."""
    real = sha256(tabla)
    ficha = tabla.with_suffix(".json")
    esperado = (json.loads(ficha.read_text(encoding="utf-8")).get("csv") or {}).get("sha256") if ficha.is_file() else None
    if real != esperado:
        raise SystemExit(f"TABLA_SHA256_DISTINTO {tabla.name}: {real} != {esperado} ({ficha.name})")
    with tabla.open(encoding="utf-8", newline="") as fh:
        cab = next(csv.reader(fh))
    return {"path": tabla.resolve().relative_to(root.resolve()).as_posix(), "sha256": real,
            "source_column": cab[0], "target_column": cab[1], "decision": "D-105"}


OFICIAL_BOE = {"201111": "2011_11", "201512": "2015_12", "201606": "2016_06", "201904": "2019_04", "201911": "2019_11", "202307": "2023"}
MAX_PERDIDOS = 0.001  # ficha 2026-11-14: votos sin asignar ≤ 0,1 %
# D-70 (PLAN.md:107): pérdida de 2011 aceptada en Alicante, Lugo, León, Orense y Asturias. Tope de cada una = sus votos perdidos medidos
# en datos/resultados/historico/MANIFEST.json (cuadre de 2011, campo votos_perdidos de cada una de las cinco; sha256 del fichero
# 978109f7a559ea113c90f757ff2c62e0fd6129758b9c7b8d0ad1fd3351171ea7); total 5.752 de 23.942.870.
D70 = {"201111": {"03": 1877, "24": 807, "27": 1128, "32": 399, "33": 1541}}


METODO_CONTRASTE = ("por partido: máximo defecto relativo entre los partidos del CSV BOE de la provincia, como fnb.contrastar_provincia "
                    "(cuadre_historico_espana.py); NO equivale al total provincial; exige cobertura total (todo partido homologado)")


def _tolerancia() -> float:
    sys.path.insert(0, str(ROOT / "motor/herramientas"))
    import cuadre_historico_espana as cu  # noqa: E402
    return cu.TOLERANCIA


AVISO_COALICIONES = "los resultados por coalición NO son comparables entre elecciones (las siglas de coalición cambian en cada convocatoria)"
ALIAS_CSV = "configuracion/alias_siglas_boe_espejo.csv"


def _alias_acreditados(root: Path) -> dict:
    """{(elección, provincia, sigla BOE): fila} de la tabla acreditada (T-343); sin fichero, vacío (fallo cerrado)."""
    ruta = raiz_motor(root) / ALIAS_CSV
    if not ruta.is_file():
        return {}
    with ruta.open(encoding="utf-8", newline="") as fh:
        return {(r["eleccion"], r["provincia"], r["sigla_boe"]): r for r in csv.DictReader(fh)}


def contraste_boe(clave: str, provincia: str | None, espejo: Path | None, root: Path = ROOT) -> dict:
    """Contraste, por partido, del total provincial del espejo (el fichero data/<elección>/sekzioa/<cpro>.json que usa el paso A)
    con el CSV oficial del BOE, con la regla de fnb.contrastar_provincia y la TOLERANCIA de cuadre_historico_espana. El CSV solo trae
    las candidaturas con escaño en el total estatal: se comparan las que están en ambos lados (`sin_homologar` se informa).
    Fallo cerrado: sin CSV, sin espejo, sin provincia en el CSV o sin ningún partido comparable → ok=False con `motivo`;
    el espejo no incluye CERA y nunca debe superar a la oficial. `diferencia` = mayor defecto relativo entre partidos."""
    tol = _tolerancia()
    r = {"provincia": provincia, "diferencia": None, "tolerancia": tol, "ok": False}
    rel = OFICIAL_BOE.get(clave)
    ruta = raiz_motor(root) / f"configuracion/resultados_oficiales_congreso_{rel}.csv" if rel else None
    if ruta is None or not ruta.is_file():
        return {**r, "motivo": "SIN_CSV_BOE"}
    if espejo is None or provincia is None or not Path(espejo).is_file():
        return {**r, "motivo": "SIN_DATOS_ESPEJO"}
    sys.path.insert(0, str(ROOT / "motor/herramientas"))
    import fuente_nazioenbehatokia as fnb  # noqa: E402
    with ruta.open(encoding="utf-8", newline="") as fh:
        oficial = {x["partido"]: int(x["votos"]) for x in csv.DictReader(fh) if x["codigo"] == provincia}
    if not oficial:
        return {**r, "motivo": "PROVINCIA_SIN_OFICIAL"}
    tot = fnb.totales_provincia(json.loads(Path(espejo).read_text(encoding="utf-8")))
    filas = _alias_acreditados(root)
    sha_espejo = hashlib.sha256(Path(espejo).read_bytes()).hexdigest()
    alias, no_acr, usadas = {}, {}, set()
    for b in sorted(oficial):
        if b in tot:
            continue
        f = filas.get((clave, provincia, b))
        if f is None:
            no_acr[b] = "SIN_ALIAS_ACREDITADO"
        elif f["sha256_espejo"] != sha_espejo:
            no_acr[b] = "SHA256_ESPEJO_DISTINTO"
        elif not all(x in tot and x not in oficial for x in f["siglas_espejo"].split("|")):
            no_acr[b] = "SIGLAS_DEL_ALIAS_AUSENTES_EN_EL_ESPEJO"
        elif usadas & set(f["siglas_espejo"].split("|")):
            no_acr[b] = "SIGLA_ESPEJO_REUTILIZADA"  # una sigla del espejo no acredita a dos del BOE
        else:
            ss = f["siglas_espejo"].split("|")
            usadas |= set(ss)
            tot[b] = sum(tot[x] for x in ss)  # suma de las siglas del espejo tal cual vienen en la fuente
            alias[b] = {"siglas_espejo": ss, "regla": f["regla"], "fuerza": f.get("fuerza"), "fuente_boe": f["fuente_boe"]}
    c = fnb.contrastar_provincia(tot, oficial, tol)
    if not c["comparaciones"]:
        return {**r, "metodo": METODO_CONTRASTE, "motivo": "SIN_PARTIDOS_COMPARABLES", "sin_homologar": c["sin_homologar"]}
    dif = max(x["defecto"] for x in c["comparaciones"].values())
    # cobertura (Coordinador, T-342): TODO partido del CSV BOE de la provincia debe estar homologado y comparado; si no, la puerta falla
    motivo = ("ESPEJO_SUPERA_BOE" if c["errores"] else "DEFECTO_SOBRE_TOLERANCIA" if c["avisos"]
              else "PARTIDOS_SIN_HOMOLOGAR" if c["sin_homologar"] else None)
    return {**r, "metodo": METODO_CONTRASTE, "diferencia": dif, "ok": motivo is None, "comparados": len(c["comparaciones"]),
            "sin_homologar": c["sin_homologar"], "errores": c["errores"], "avisos": c["avisos"], "aviso": AVISO_COALICIONES,
            **({"alias": alias} if alias else {}), **({"no_acreditados": no_acr} if no_acr else {}),
            **({"motivo": motivo} if motivo else {})}


def puerta_json(territorio: str, clave: str, mapa: str, ra: int, rb: int | None, salida: Path, extra: dict | None = None,
                provincia: str | None = None, root: Path = ROOT, espejo: Path | None = None) -> dict:
    """PUERTA del paso A. `m07` y `perdidos` salen de la reconciliación que deja historico_m07m08.py: el estado de M07 se
    vuelca tal cual (PASS_WITH_DECLARED_EXCEPTIONS no se reduce a PASS) y `perdidos` son los votos sin asignar."""
    ruta = salida / clave / territorio / "reconciliacion.json"
    rec = json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else {}
    ok = ra == 0 and (rb is None or rb == 0)
    perdidos, fuente = rec.get("ddd_unassigned_votes"), rec.get("source_votes")
    pct = (perdidos / fuente) if isinstance(perdidos, int) and isinstance(fuente, int) and fuente > 0 else None
    out = {"territorio": territorio, "clave": clave, "mapa": mapa, "paso_b_cuadre": None if rb is None else rb == 0,
           "paso_a_m07": ra == 0, "m07": rec.get("status"), "perdidos": perdidos, "perdidos_pct": pct,
           **(extra or {})}
    if mapa == "2023":  # D-105: sin paso B; la puerta de la ficha (M07 + pérdida + contraste BOE), fallo cerrado
        d70 = provincia in D70.get(clave, {})
        tope = D70[clave][provincia] if d70 else MAX_PERDIDOS  # votos (D-70) o fracción (0,1 %)
        # sin pct (falta source_votes) la puerta FALLA, también con M07 PASS
        m07_ok = rec.get("status") in ("PASS", "PASS_WITH_DECLARED_EXCEPTIONS", "PASS_WITH_UNDECLARED_LOSS") and pct is not None and (perdidos <= tope if d70 else pct <= tope)
        c = contraste_boe(clave, provincia, espejo, root)
        out.update({"aviso": AVISO_COALICIONES, "contraste_boe": c, "excepcion_d70": d70, "tope_perdidos": tope, "informativo_ganador": None})
        ok = ok and m07_ok and c["ok"]
    return {**out, "estado": "PASS" if ok else "FAIL"}


def leer_tabla(tabla: Path) -> dict:
    """{sección histórica: {"tipo", "pesos": [(sección 2023, peso_poblacion)]}} (sin_vigente, sin pesos)."""
    out: dict = {}
    with tabla.open(encoding="utf-8", newline="") as fh:
        r = csv.DictReader(fh)
        origen, destino = r.fieldnames[0], r.fieldnames[1]
        for f in r:
            e = out.setdefault(f[origen], {"tipo": f["tipo"], "pesos": []})
            if f["tipo"] != "sin_vigente":
                e["pesos"].append((f[destino], float(f["peso_poblacion"])))
    return out


def seccion_destino(entrada: dict, distrito_de: dict) -> str | None:
    """Regla de M07 7.4.0 (`apply_section_equivalence`): sin repartir votos; una partida va ENTERA al distrito con la mayor
    población y, dentro de él, a su sección de mayor peso. None = no se mueve (sin_vigente o destino fuera del mapa)."""
    if entrada["tipo"] == "sin_vigente":
        return None
    falta = "\x00MISSING_IN_MAP"
    por_distrito: dict = {}
    for t, w in entrada["pesos"]:
        k = distrito_de.get(t, falta)
        por_distrito[k] = por_distrito.get(k, 0.0) + w
    d = min(por_distrito, key=lambda x: (-por_distrito[x], x == falta, x))
    if d == falta:
        return None
    return min((tw for tw in entrada["pesos"] if distrito_de.get(tw[0]) == d), key=lambda tw: (-tw[1], tw[0]))[0]


def paquete_2023(carpeta: Path, territorio: str, clave: str, votos: dict, composicion: dict, ruta_espejo: str,
                 huella_espejo: str, oficial: dict | None = None, root: Path = ROOT) -> dict:
    """Paquete M07 de una elección sobre el mapa 2023 (D-105). `votos` = {sección histórica: {censo, votantes,
    votos_candidaturas, votos}} del espejo T-89, SIN reagregar: `secciones.csv` lleva los votos por sección histórica y M07
    los lleva al mapa con la tabla (contrato `section_reconciliation.equivalence_table`). `participacion.csv` se lleva con la
    misma regla (`composicion` = {sección 2023: (distrito, población)})."""
    sys.path.insert(0, str(raiz_motor(root) / "herramientas"))
    import reagregacion_historico as rh
    import fuente_nazioenbehatokia as fnb  # noqa: F401
    tabla = tabla_2023(clave, root)
    t = leer_tabla(tabla)
    distrito_de = {s: d for s, (d, _) in composicion.items()}
    part: dict = {}
    for s, r in votos.items():
        dest = seccion_destino(t[s], distrito_de) if s in t else s
        k = dest if dest is not None else s
        acc = part.setdefault(k, {c: 0 for c in rh.CAMPOS})
        for c in rh.CAMPOS:
            acc[c] += int(r[c])
    sec = {s: {"votos": r["votos"], **{c: int(r[c]) for c in rh.CAMPOS}} for s, r in votos.items()}
    huellas = rh.escribir_paquete(carpeta, territorio, clave, sec, oficial,
                                  {"path": ruta_espejo, "sha256": huella_espejo, "manifest": ESPEJO})
    # participación ya sobre el mapa 2023 (M07 solo mueve votos por partido); contrato con la tabla declarada
    with open(carpeta / "participacion.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["section_id", *rh.CAMPOS])
        for k in sorted(part):
            w.writerow([k, *(part[k][c] for c in rh.CAMPOS)])
    con = carpeta / "contrato.json"
    c = json.loads(con.read_text(encoding="utf-8"))
    c["section_reconciliation"] = {"equivalence_table": registro_tabla(tabla, root)}
    c["title"] = c["title"].replace("histórico reagregado (T-83)", "histórico sobre el mapa 2023 (T-329)")
    con.write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    huellas["participacion.csv"], huellas["contrato.json"] = sha256(carpeta / "participacion.csv"), sha256(con)
    return huellas


def requisitos(territorio: str, provincia: str, clave: str, root: Path = ROOT) -> list[str]:
    """Lo que falta para el paso A de un territorio (vacío si se puede ejecutar)."""
    falta = []
    if en_mapa(_json(root, INDEX)["territorios"], territorio) is None:
        falta.append("sin M06 publicado (datos/abiertos/INDEX.json)")
    if not fichero_por_id(raiz_motor(root) / "datos/composicion", "{}.csv", territorio).is_file():
        falta.append("sin composición (motor/datos/composicion/)")
    if f"data/{clave}/sekzioa/{provincia}.json" not in _json(raiz_motor(root), ESPEJO)["ficheros"]:
        falta.append(f"sin fichero del espejo T-89 para {clave}")
    return falta


def plan(eleccion: str, filas: list[dict], explicito: bool, root: Path = ROOT) -> dict:
    """filas = [{territory_id, codigo}] de la legislatura vigente (nacional). Devuelve la matriz del paso A."""
    clave = CLAVES[eleccion]
    if clave not in SOPORTADAS:
        raise NoDisponible(f"«{eleccion}» aún no está soportado en el Gestor (soportadas: "
                           f"{', '.join(SOPORTADAS)}).")
    ok, omitidos = [], {}
    for f in filas:
        falta = requisitos(f["territory_id"], f["codigo"], clave, root)
        if falta:
            omitidos[f["territory_id"]] = "; ".join(falta)
        else:
            ok.append({"territorio": f["territory_id"], "provincia": f["codigo"]})
    if omitidos and explicito:
        raise NoDisponible("Histórico no disponible para: " + " · ".join(f"{t}: {m}" for t, m in omitidos.items()))
    if not ok:
        raise NoDisponible("Ningún territorio de la selección tiene lo necesario para el histórico.")
    return {"clave": clave, "eleccion": eleccion, "prueba": ok[0], "include": ok, "omitidos": omitidos}


def plan_markdown(p: dict) -> str:
    lines = [f"Histórico {p['eleccion']} (clave {p['clave']}), paso A por territorio: reagregación a la sección "
             "vigente → M07/M08 sobre el M06 publicado. Puerta: cuadre exacto, M07 PASS y mismo ganador que el paso B. "
             "Resultado en el artefacto del run; no publica.",
             f"Lote de prueba: {p['prueba']['territorio']} (el resto solo corre si pasa la puerta).", "",
             "| Territorio | Provincia |", "|---|---|"]
    lines += [f"| {r['territorio']} | {r['provincia']} |" for r in p["include"]]
    if p["omitidos"]:
        lines += ["", "Omitidos (no soportados todavía):", ""]
        lines += [f"- {t}: {m}" for t, m in p["omitidos"].items()]
    return "\n".join(lines) + "\n"


# --- ejecución en el runner ---------------------------------------------------------------------------------------
def _bajar(url: str, destino: Path, esperado: str, headers: dict | None = None) -> Path:
    if destino.exists() and sha256(destino) == esperado:
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    tipo = "(sin cabecera)"
    for i in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ddd-historico", **(headers or {})})
            with urllib.request.urlopen(req, timeout=300) as r, open(destino, "wb") as f:
                tipo = r.headers.get("Content-Type") or tipo
                for b in iter(lambda: r.read(1 << 20), b""):
                    f.write(b)
            break
        except OSError as exc:
            if i == 4:
                raise SystemExit(f"DESCARGA_FALLIDA {url}: {exc}")
            import time
            time.sleep(2 ** (i + 1))
    if sha256(destino) != esperado:
        cuerpo = destino.read_bytes()  # T-769: cuerpo medido para distinguir «fuente cambiada» de «HTML de error o truncado»
        raise SystemExit(f"HUELLA_DISTINTA {url}: {sha256(destino)} != {esperado} [bytes={len(cuerpo)} content-type={tipo} "
                         f"primeros80={cuerpo[:80]!r}]")
    return destino


def _comprobar_provincia(fichero: Path, ruta: str) -> Path:
    """T-769: el fichero data/<elección>/sekzioa/<cpro>.json debe traer secciones de ESA provincia (las dos primeras cifras del id de
    sección de 10 dígitos son el código INE de provincia). Un fichero válido de otra provincia (el sitio vivo renumeró 01 y sirvió otra)
    falla cerrado antes de usarse, venga de R2 o del sitio."""
    cpro = Path(ruta).stem
    try:
        secciones = list(json.loads(fichero.read_text(encoding="utf-8"))["r"])
    except (ValueError, KeyError, TypeError, OSError) as exc:
        raise SystemExit(f"FICHERO_ESPEJO_ILEGIBLE {ruta}: no es un fichero del Observatorio ({exc.__class__.__name__}: {exc})")
    prefijos = sorted({s[:2] for s in secciones})
    if not secciones or prefijos != [cpro]:
        raise SystemExit(f"FICHERO_DE_OTRA_PROVINCIA {ruta}: provincia pedida {cpro}; prefijos de sección encontrados "
                         f"{prefijos[:5] or '(ninguno)'}{' …' if len(prefijos) > 5 else ''} en {len(secciones)} secciones "
                         f"(sha256 {sha256(fichero)}); no se usa")
    return fichero


def _bajar_r2_primero(nombre: str, url: str, destino: Path, esperado: str, cp=None, indice: Path | None = None, validar=None) -> Path:
    """T-772 (núcleo de T-769): fuente con clave y sha256 en fuentes_r2.json. Primero R2, después el sitio vivo.

    Falla cerrado: el índice de R2 debe coincidir con el sha fijado; un objeto de R2 con otro sha256 no se sustituye por el sitio; el sitio
    solo vale con el sha256 fijado. Sin objeto o sin credenciales sigue el sitio (política anterior). Si el sitio también falla (TLS roto,
    HTML de error, otro sha), ESPEJO_SIN_COPIA_VALIDA lleva fuente, URL, clave de R2 y el motivo. `validar(fichero)` se aplica al usarlo."""
    from herramientas import fuente_r2
    validar = validar or (lambda f: f)
    kw = {k: v for k, v in (("cp", cp), ("indice", indice)) if v is not None}
    try:
        ficha = fuente_r2.ficha(nombre, **({"indice": indice} if indice is not None else {}))
    except KeyError:
        ficha = {}
    if ficha.get("sha256") and ficha["sha256"] != esperado:
        raise SystemExit(f"ESPEJO_R2_INDICE_DISTINTO {nombre}: fuentes_r2.json {ficha['sha256']} != esperado {esperado}")
    clave = ficha.get("clave", "(sin entrada en fuentes_r2.json)")
    if destino.exists() and sha256(destino) == esperado:
        return validar(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    rc = fuente_r2.bajar(nombre, destino, **kw) if ficha else 3
    if rc == 0 and sha256(destino) == esperado:
        return validar(destino)
    if rc not in (0, 3):  # 53: el objeto de R2 existe con otra huella; no se sustituye por el sitio
        raise SystemExit(f"ESPEJO_R2_HUELLA_DISTINTA {nombre} (R2 {clave}): sha256 esperado {esperado}")
    destino.unlink(missing_ok=True)
    try:
        return validar(_bajar(url, destino, esperado))
    except SystemExit as exc:
        raise SystemExit(f"ESPEJO_SIN_COPIA_VALIDA {nombre}: R2 {clave} no disponible (sin objeto o sin credenciales) y el sitio vivo {url} no cuadra "
                         f"con el sha256 esperado {esperado} ({exc})")


def _bajar_espejo(ruta: str, destino: Path, esperado: str, cp=None, indice: Path | None = None) -> Path:
    """T-769: fichero del espejo del Observatorio (R2 primero, sitio solo con el sha fijado), con control de provincia."""
    espejo = _json(raiz_motor(ROOT), ESPEJO)
    return _bajar_r2_primero(f"{espejo['id']}/{ruta}", espejo["url"] + ruta, destino, esperado, cp, indice,
                             lambda f: _comprobar_provincia(f, ruta))


def _bajar_seccionado(año: str, destino: Path, esperado: str, cp=None, indice: Path | None = None) -> Path:
    """T-772: seccionado INE `seccionado_<año>.zip` del espejo de R2 (clave y sha256 de fuentes_r2.json) antes que de www.ine.es
    (cuya cadena TLS desde runners y nube no trae el intermedio FNMT: nunca se desactiva la verificación)."""
    return _bajar_r2_primero(f"seccionado_{año}.zip", INE.format(año), destino, esperado, cp, indice)


def _m06(territorio: str, destino: Path) -> Path:
    e = en_mapa(_json(ROOT, INDEX)["territorios"], territorio)  # INDEX sigue con ids viejos; el Gestor pasa nacNN
    if e is None:
        raise SystemExit(f"SIN_M06_PUBLICADO {territorio}")
    repo = os.environ.get("GITHUB_REPOSITORY", "jfmurciego/diputadodedistrito")
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    h = {"Accept": "application/vnd.github.raw"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return _bajar(f"https://api.github.com/repos/{repo}/git/blobs/{e['blob_sha']}", destino, e["sha256_origen"], h)


def _correr(args: list[str]) -> int:
    print("+", " ".join(args), flush=True)
    return subprocess.run([sys.executable, *args], cwd=ROOT).returncode


def ejecutar(territorio: str, provincia: str, clave: str, trabajo: Path, salida: Path, mapa: str = "2023") -> int:
    if mapa not in MAPAS:
        raise SystemExit(f"MAPA_NO_SOPORTADO {mapa}: {', '.join(MAPAS)}")
    falta = requisitos(territorio, provincia, clave)
    if mapa == "2023" and clave in SOPORTADAS and not tabla_2023(clave).is_file():
        falta.append(f"sin tabla año→2023 ({tabla_2023(clave).name})")
    if clave not in SOPORTADAS or falta:
        raise SystemExit(f"NO_SOPORTADO {territorio} {clave}: {'; '.join(falta) or 'elección no soportada'}")
    subprocess.run(["bash", str(ROOT / "motor/inputs/partes/reconstruir_fuentes.sh")], check=True)
    seccionado, padron = ROOT / "motor/inputs/seccionado_2025.zip", ROOT / "motor/inputs/65034.csv.zip"
    espejo = _json(raiz_motor(ROOT), ESPEJO)
    ruta = f"data/{clave}/sekzioa/{provincia}.json"
    _bajar_espejo(ruta, trabajo / "espejo" / ruta, espejo["ficheros"][ruta]["sha256"])  # T-769: R2 antes que el sitio
    hist = trabajo / "historicos"
    for año, h in (HISTORICOS if mapa == "2025" else {}).items():  # con 2023 basta la tabla versionada (T-328)
        _bajar_seccionado(año, hist / f"seccionado_{año}.zip", h)
    m06 = _m06(territorio, trabajo / f"{territorio}_m06.zip")
    paquete = trabajo / "paquete"
    if mapa == "2023":
        return _paso_a_2023(territorio, provincia, clave, trabajo, salida, m06, padron, trabajo / "espejo" / ruta,
                            espejo["ficheros"][ruta]["sha256"], ruta)
    rb = _correr(["motor/herramientas/reagregacion_historico.py", "--espejo", str(trabajo / "espejo"), "--historicos",
                  str(hist), "--seccionado", str(seccionado), "--padron", str(padron), "--territorio", territorio,
                  "--provincia", provincia, "--distritos", str(m06), "--salida", str(salida), "--paquete",
                  str(paquete), "--elecciones", clave])
    ra = _correr(["motor/herramientas/historico_m07m08.py", "--paquete", str(paquete), "--territorio", territorio,
                  "--seccionado", str(seccionado), "--distritos", str(m06), "--padron", str(padron),
                  "--trabajo", str(trabajo / "m07"), "--salida", str(salida)])
    puerta = puerta_json(territorio, clave, "2025", ra, rb, salida)
    (salida / f"PUERTA_{territorio}_{clave}.json").write_text(json.dumps(puerta, ensure_ascii=False, indent=1) + "\n",
                                                             encoding="utf-8")
    print(json.dumps(puerta, ensure_ascii=False), flush=True)
    return 0 if puerta["estado"] == "PASS" else 1


def _paso_a_2023(territorio, provincia, clave, trabajo, salida, m06, padron, fichero_espejo, huella, ruta) -> int:
    """D-105: sin paso B (el reparto por población de la reagregación a 2025 no se usa); la puerta es M07 PASS."""
    sys.path.insert(0, str(ROOT / "motor/herramientas"))
    import fuente_nazioenbehatokia as fnb
    import historico_m07m08 as hm
    s2023 = _bajar_seccionado("2023", trabajo / "historicos" / "seccionado_2023.zip", SHA_2023)
    comp = hm.leer_composicion(fichero_por_id(ROOT / "motor/datos/composicion", "{}.csv", territorio))
    votos = fnb.leer_provincia(json.loads(fichero_espejo.read_text(encoding="utf-8")))
    import reagregacion_historico as rh
    paquete = trabajo / "paquete"
    paquete_2023(paquete / clave / territorio, territorio, clave, votos, comp, ruta, huella, rh.leer_oficial(clave, provincia))
    ra = _correr(["motor/herramientas/historico_m07m08.py", "--paquete", str(paquete), "--territorio", territorio,
                  "--seccionado", str(s2023), "--distritos", str(m06), "--padron", str(padron),
                  "--trabajo", str(trabajo / "m07"), "--salida", str(salida),
                  "--mapa", "2023"])
    puerta = puerta_json(territorio, clave, "2023", ra, None, salida, {"tabla": registro_tabla(tabla_2023(clave))["sha256"]},
                         provincia, espejo=fichero_espejo)
    (salida / f"PUERTA_{territorio}_{clave}.json").write_text(json.dumps(puerta, ensure_ascii=False, indent=1) + "\n",
                                                             encoding="utf-8")
    print(json.dumps(puerta, ensure_ascii=False), flush=True)
    return 0 if puerta["estado"] == "PASS" else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("accion", choices=["ejecutar"])
    ap.add_argument("--territorio", required=True)
    ap.add_argument("--provincia", help="código INE de dos cifras (por defecto, el de la legislatura vigente)")
    ap.add_argument("--eleccion", required=True, help="clave del espejo, p. ej. 201911")
    ap.add_argument("--mapa", choices=MAPAS, default="2023", help="mapa destino (D-105: 2023; 2025 = reagregación de T-83)")
    ap.add_argument("--trabajo", type=Path, default=ROOT / ".cache/ddd/historico_campana")
    ap.add_argument("--salida", type=Path, default=ROOT / "salida_historico")
    a = ap.parse_args(argv)
    prov = a.provincia
    if not prov:
        import yaml
        cfg = yaml.safe_load((ROOT / "motor/configuracion/legislatura_vigente.yaml").read_text(encoding="utf-8"))
        prov = next(r["codigo"] for r in cfg["territorios"] if mismo_territorio(str(r["territory_id"] or ""), str(a.territorio)))
    a.salida.mkdir(parents=True, exist_ok=True)
    return ejecutar(a.territorio, prov, a.eleccion, a.trabajo / a.territorio, a.salida, a.mapa)


if __name__ == "__main__":
    sys.exit(main())
