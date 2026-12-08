#!/usr/bin/env python3
"""Alta de las provincias del Congreso como territorios del flujo 00, con Huesca como plantilla.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.2.7 · FECHA: 2026-12-01 · ESTADO: candidato
CAMBIOS: 1.2.7 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS 1.2.6 (T-591a-3a): `ejecucion-completa-proyecto.yml` y `preparacion-legislatura-vigente.yml` salen de WORKFLOWS: se retiran (T-591a-3) y la P00 nueva (`p00-campana.yml`) recibe códigos, sin selector de territorios.
ANTERIOR (1.2.5): archivo/legacy/herramientas/generar_provincias_congreso_v1.2.5_20261117.py
CAMBIOS 1.2.5 (T-377, D-139): `produccion-distritos.yml` sale de WORKFLOWS: P20 Distritos (`p20-distritos.yml`) no tiene selector de territorios (códigos).
ANTERIOR (1.2.4): archivo/legacy/herramientas/generar_provincias_congreso_v1.2.4_20261117.py
QUÉ HACE: para cada provincia del reparto N06 (K aprobado, 407 escaños) que aún no exista, añade la
  entrada en el catálogo maestro (pilot_territories, con número INE y letras de matrícula), la política,
  la matriz de legislatura, el registro electoral, las fuentes territoriales, el catálogo de preparación,
  el contrato Infoelectoral (totales calculados del ZIP oficial nacional) y el contrato bootstrap M01–M06.
  Es idempotente: una provincia ya dada de alta no se toca.
CAMBIOS 1.1.0: una provincia insular entra cuando su partición por islas está declarada en
  motor/configuracion/particiones_insulares_2025.json (reparto Hamilton por componentes).
NO HACE: provincias insulares sin partición declarada; ni lanzar ejecuciones.
CAMBIOS 1.2.0: hereda de los contratos autonómicos los puentes topológicos gobernados de cada provincia
  (enclaves como Treviño, Llívia, Rincón de Ademuz o Petilla) y las componentes administrativas como
  puentes municipales; sólo si sus secciones existen en 2023. Palencia (run 41235453115) falló sin ellos.
CAMBIOS 1.2.1: matrículas en español (Baleares PM, Gerona GE, Orense OR), decisión del propietario.
CAMBIOS 1.2.2: T-102, la ordenación de los selectores ignora las opciones «Congreso 350 …» (gemelos de
  generar_provincias_congreso_350.py), que van detrás de las 52 provincias.
CAMBIOS 1.2.3 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
CAMBIOS 1.2.4: T-375 (D-136): deja de escribir la lista de territorios en P10 (preparacion-fuentes.yml y preparacion-resultados-electorales.yml ya no tienen selector).
ANTERIOR: archivo/legacy/herramientas/generar_provincias_congreso_v1.2.3_20261116.py
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
import tempfile
import unicodedata
import zipfile
from collections import defaultdict
from pathlib import Path
import sys as _sys
_RAIZ = str(Path(__file__).resolve().parents[1])
if _RAIZ not in _sys.path:
    _sys.path.insert(0, _RAIZ)
from ddd_core import territorio_ids  # noqa: E402  (T-220: ámbito e ids por el resolutor, nunca por prefijo)

import yaml
import sys as _sys_t220  # noqa: E402
from pathlib import Path as _Path_t220  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)
if str(_Path_t220(__file__).resolve().parents[1]) not in _sys_t220.path:
    _sys_t220.path.insert(0, str(_Path_t220(__file__).resolve().parents[1]))
from ddd_core.territorio_ids import mismo_territorio  # noqa: E402  (T-220: id viejo o nuevo)

ROOT = Path(__file__).resolve().parents[2]
REPARTO = Path("archivo/docs/ESTUDIOS/N06_DECISION_K_20261012/resultados/reparto_ddd_52.csv")
ELECTION_DATE = "2023-07-23"
ELECTION_PREFIX = "02202307"
INSULAR = {"07", "35", "38"}
PARTITIONS = Path("configuracion/particiones_insulares_2025.json")


def _partition(root: Path, territory_id: str) -> dict:
    data = json.loads((raiz_motor(root) / PARTITIONS).read_text(encoding="utf-8"))
    return (data.get("territories") or {}).get(territory_id) or {}
TEMPLATE = "nac22"

# Nombre en español y letras de la matrícula provincial (último sistema provincial).
PROVINCES = {
    "01": ("Álava", "VI"), "02": ("Albacete", "AB"), "03": ("Alicante", "A"), "04": ("Almería", "AL"),
    "05": ("Ávila", "AV"), "06": ("Badajoz", "BA"), "07": ("Baleares", "PM"), "08": ("Barcelona", "B"),
    "09": ("Burgos", "BU"), "10": ("Cáceres", "CC"), "11": ("Cádiz", "CA"), "12": ("Castellón", "CS"),
    "13": ("Ciudad Real", "CR"), "14": ("Córdoba", "CO"), "15": ("La Coruña", "C"), "16": ("Cuenca", "CU"),
    "17": ("Gerona", "GE"), "18": ("Granada", "GR"), "19": ("Guadalajara", "GU"), "20": ("Guipúzcoa", "SS"),
    "21": ("Huelva", "H"), "22": ("Huesca", "HU"), "23": ("Jaén", "J"), "24": ("León", "LE"),
    "25": ("Lérida", "L"), "26": ("La Rioja", "LO"), "27": ("Lugo", "LU"), "28": ("Madrid", "M"),
    "29": ("Málaga", "MA"), "30": ("Murcia", "MU"), "31": ("Navarra", "NA"), "32": ("Orense", "OR"),
    "33": ("Asturias", "O"), "34": ("Palencia", "P"), "35": ("Las Palmas", "GC"), "36": ("Pontevedra", "PO"),
    "37": ("Salamanca", "SA"), "38": ("Santa Cruz de Tenerife", "TF"), "39": ("Cantabria", "S"),
    "40": ("Segovia", "SG"), "41": ("Sevilla", "SE"), "42": ("Soria", "SO"), "43": ("Tarragona", "T"),
    "44": ("Teruel", "TE"), "45": ("Toledo", "TO"), "46": ("Valencia", "V"), "47": ("Valladolid", "VA"),
    "48": ("Vizcaya", "BI"), "49": ("Zamora", "ZA"), "50": ("Zaragoza", "Z"), "51": ("Ceuta", "CE"),
    "52": ("Melilla", "ML"),
}
WORKFLOWS = ("p30-resultados-electorales.yml",)  # T-591a-3a: la 00 y la Legislatura se retiran; la P00 nueva va por códigos


def slug(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", plain).strip("_")


def provinces(root: Path) -> list[dict]:
    rows = []
    with (root / REPARTO).open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            code = row["province_code"].zfill(2)
            name, plate = PROVINCES[code]
            rows.append({"code": code, "name": name, "plate": plate, "k": int(row["k_province"]),
                         "population_2025": int(row["population_2025"]),
                         "territory_id": f"nac{code}", "label": f"Congreso {name}",
                         "pilot_code": f"C{code}"})
    if len(rows) != 52 or sum(r["k"] for r in rows) != 407:
        raise ValueError("El reparto N06 debe tener 52 provincias y 407 escaños")
    return rows


def _rationale(p: dict) -> str:
    return (f"Congreso: K={p['k']} es la cuota de {p['name']} (CPRO {p['code']}) en N06-OWNER-20261012-K, con K_i "
            "igual al mayor entre 1 y la parte entera de (P_i + 60.000) entre 120.000, y K2025 = 407.")


def electoral_stats(zip_path: Path) -> dict[str, dict]:
    """Totales por provincia del ZIP oficial por mesa, sin CERA (municipio 999)."""
    stats: dict[str, dict] = defaultdict(lambda: {"sections": set(), "polling_stations": 0, "candidate_votes": 0,
                                                  "blank_votes": 0, "null_votes": 0, "parties": set(),
                                                  "cera_records": 0, "ccaa": set()})
    with zipfile.ZipFile(zip_path) as archive:
        with archive.open("09022307.DAT") as fh:
            for raw in fh:
                line = raw.decode("iso-8859-1").rstrip("\r\n")
                if not line.startswith(ELECTION_PREFIX):
                    continue
                s = stats[line[11:13]]
                if line[13:16] == "999":
                    s["cera_records"] += 1
                    continue
                s["polling_stations"] += 1
                s["sections"].add((line[13:16], line[16:18], line[18:22].strip()))
                s["ccaa"].add(line[9:11])
                s["blank_votes"] += int(line[65:72]); s["null_votes"] += int(line[72:79])
                s["candidate_votes"] += int(line[79:86])
        with archive.open("10022307.DAT") as fh:
            for raw in fh:
                line = raw.decode("iso-8859-1").rstrip("\r\n")
                if line.startswith(ELECTION_PREFIX) and line[13:16] != "999":
                    stats[line[11:13]]["parties"].add(line[23:29])
    result = {}
    for code, s in stats.items():
        if len(s["ccaa"]) != 1:
            continue
        result[code] = {"ccaa": s["ccaa"].pop(), "sections": len(s["sections"]),
                        "polling_stations": s["polling_stations"], "parties": len(s["parties"]),
                        "candidate_votes": s["candidate_votes"], "blank_votes": s["blank_votes"],
                        "null_votes": s["null_votes"],
                        "voters": s["candidate_votes"] + s["blank_votes"] + s["null_votes"],
                        "cera_records": s["cera_records"]}
    return result


def _append(path: Path, text: str) -> None:
    content = path.read_text(encoding="utf-8")
    path.write_text(content.rstrip("\n") + "\n" + text.rstrip("\n") + "\n", encoding="utf-8")


def _insert_before(path: Path, marker: str, text: str) -> None:
    content = path.read_text(encoding="utf-8")
    index = content.index(marker)
    path.write_text(content[:index] + text.rstrip("\n") + "\n" + content[index:], encoding="utf-8")


def _bootstrap_contract(root: Path, p: dict) -> None:
    """Contrato M01–M06 inicial con un paquete sintético, como el de Huesca; la 01 lo rematerializa."""
    sys.path.insert(0, str(root))
    from herramientas.materializar_contrato_generacion import materialize
    from tests.test_materializacion_contratos_nacionales import population_package
    work = Path(tempfile.mkdtemp())
    try:
        (work / "motor/configuracion").mkdir(parents=True)
        (work / "motor/inputs").mkdir()
        shutil.copy2(raiz_motor(root) / "configuracion/politica_generacion_territorial_2025.yaml", work / "motor/configuracion")
        shutil.copy2(raiz_motor(root) / "configuracion/particiones_insulares_2025.json", work / "motor/configuracion")
        (work / "motor/configuracion/catalogo_territorios_espana_2025.yaml").write_text(
            f"territories:\n  - {{territory_id: {p['territory_id']}, name: {p['label']}, province_codes: ['{p['code']}'], "
            "batch: piloto_congreso, status: bootstrap, contract_level: bootstrap_m01_m03}\n", encoding="utf-8")
        (work / "motor/inputs/MANIFEST.sha256").write_text(
            "0" * 64 + "  inputs/seccionado_2023.zip\n" + "1" * 64 + "  inputs/65034.csv.zip\n", encoding="utf-8")
        partition = _partition(root, p["territory_id"])
        if partition:
            # Una sección sintética por componente, con población proporcional a sus secciones acreditadas.
            counts = partition["inventories"][0]["component_sections"]
            first = {c: min(m for m, v in partition["municipality_to_partition"].items() if v == c) for c in counts}
            sections = [(f"{first[c]}01001", round(p["population_2025"] * n / sum(counts.values()))) for c, n in counts.items()]
        else:
            sections = [(f"{p['code']}12501001", p["population_2025"])]
        package = population_package(work, sections,
                                     population_year=2023, section_year=2023)
        result = materialize(work, p["territory_id"], "2025", package, population_year="2023", section_year="2023")
        target = root / result["contract_path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(work / result["contract_path"], target)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _code_of(text: str, codes: dict[str, str]) -> str:
    for key, code in codes.items():
        if key in text:
            return code
    raise ValueError(f"Provincia no identificada: {text[:80]}")


def _sort_lines(path: Path, is_item, codes: dict[str, str]) -> None:
    """Ordena por número INE las líneas consecutivas de provincias (una por provincia)."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    idx = [i for i, line in enumerate(lines) if is_item(line)]
    if idx and idx == list(range(idx[0], idx[-1] + 1)):
        lines[idx[0]:idx[-1] + 1] = sorted((lines[i] for i in idx), key=lambda l: _code_of(l, codes))
        path.write_text("".join(lines), encoding="utf-8")
    elif idx:
        raise ValueError(f"{path}: provincias no consecutivas")


def _sort_blocks(path: Path, start: str, codes: dict[str, str]) -> None:
    """Ordena los bloques finales que empiezan por `start` (lista YAML de provincias al final del fichero)."""
    text = path.read_text(encoding="utf-8")
    first = text.index(start)
    head, tail = text[:first], text[first:]
    blocks = [start + b for b in tail.split(start)[1:]]
    if any(not b.startswith(start) for b in blocks):
        raise ValueError(f"{path}: bloque inesperado")
    blocks = [b if b.endswith("\n") else b + "\n" for b in blocks]
    path.write_text(head + "".join(sorted(blocks, key=lambda b: _code_of(b.split("\n")[0] + "\n", codes))), encoding="utf-8")


def sort_by_province_code(root: Path) -> None:
    """Las provincias van siempre en orden de número INE, como las ordena el dashboard (pilot_code)."""
    rows = provinces(root)
    ids = {f"{p['territory_id']}:": p["code"] for p in rows}
    ids.update({f"{p['territory_id']}," : p["code"] for p in rows})
    ids.update({f"{p['territory_id']}\n": p["code"] for p in rows})
    labels = {f"{p['label']}\n": p["code"] for p in rows}
    _sort_lines(raiz_motor(root) / "configuracion/catalogo_territorios_espana_2025.yaml",
                lambda l: l.startswith("  - {territory_id: nac"), ids)
    _sort_lines(root / "datos/fuentes/territorios_espana.yaml", lambda l: l.startswith("  - {id: nac"), ids)
    _sort_lines(raiz_motor(root) / "configuracion/registro_electoral.yaml", lambda l: l.startswith("  nac"), ids)
    _sort_blocks(raiz_motor(root) / "configuracion/preparacion_legislatura_vigente.yaml", "  - territory_id: nac", ids)
    _sort_blocks(raiz_motor(root) / "configuracion/catalogo_preparacion.yaml", "- territory_id: nac", ids)
    for workflow in WORKFLOWS:
        path = root / ".github/workflows" / workflow
        _sort_lines(path, lambda l: l.startswith("          - Congreso ") and not l.startswith("          - Congreso 350 "),
                    labels)
        text = path.read_text(encoding="utf-8")
        for line in text.splitlines():
            if "'Congreso " in line and "options:" in line:
                prefix, _, rest = line.partition("'Congreso ")
                items = ["'Congreso " + x.strip().rstrip(",") for x in rest.rstrip("]").split(", 'Congreso ")]
                items = [i if i.endswith("'") else i + "'" for i in items]
                twins = [i for i in items if i.startswith("'Congreso 350 ")]
                ordered = sorted((i for i in items if i not in twins), key=lambda i: _code_of(i.strip("'") + "\n", labels))
                ordered += twins
                text = text.replace(line, prefix + ", ".join(ordered) + "]")
        path.write_text(text, encoding="utf-8")


def sections_2023(zip_path: Path) -> set[str]:
    """CUSEC de 2023 con mesa (sin CERA); coinciden con el seccionado INE 2023 acreditado."""
    out = set()
    with zipfile.ZipFile(zip_path) as archive, archive.open("09022307.DAT") as fh:
        for raw in fh:
            line = raw.decode("iso-8859-1")
            if line.startswith(ELECTION_PREFIX) and line[13:16] != "999":
                out.add(line[11:13] + line[13:16] + line[16:18] + line[18:22].strip().zfill(3))
    return out


def _scope_province(scope: str) -> str:
    kind, _, value = scope.partition(":")
    return value.zfill(2) if kind == "province" else value[:2]


def regional_bridges(root: Path, code: str) -> list[dict]:
    """Puentes gobernados en los contratos autonómicos cuyo ámbito cae en la provincia `code`."""
    master = yaml.safe_load((raiz_motor(root) / "configuracion/catalogo_territorios_espana_2025.yaml").read_text(encoding="utf-8"))
    found: list[dict] = []
    for row in master["territories"]:
        tid = row["territory_id"]
        path = raiz_motor(root) / f"territorios/{tid}/config/{tid}_2025.yaml"
        if code not in [str(c).zfill(2) for c in row.get("province_codes") or []] or not path.is_file():
            continue
        cfg = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for bridge in ((cfg.get("modulos") or {}).get("modulo_02_construir_adyacencias") or {}).get("topology_bridges") or []:
            if _scope_province(str(bridge.get("admin_scope") or "")) == code:
                found.append({**bridge, "source": f"{bridge.get('source')}; heredado de territorios/{tid}/config/{tid}_2025.yaml"})
        accreditation = ((cfg.get("validation") or {}).get("topology_accreditation") or {})
        for item in accreditation.get("administrative_components") or []:
            scope = str(item.get("admin_scope") or "")
            if _scope_province(scope) != code:
                continue
            contact = (item.get("evidence") or {}).get("point_contact") or {}
            comps = item.get("components") or []
            u, v = (contact.get("u"), contact.get("v")) if contact else (comps[0][0], comps[1][0])
            found.append({"u": str(u), "v": str(v), "admin_scope": scope, "edge_type": "administrative_component",
                          "reason": item.get("reason"),
                          "source": f"componente administrativa acreditada en territorios/{tid}/config/{tid}_2025.yaml"})
    return found


def inherit_bridges(root: Path, zip_path: Path) -> dict[str, list[str]]:
    """Copia los puentes autonómicos a cada contrato provincial sin puentes propios."""
    known = sections_2023(zip_path)
    report: dict[str, list[str]] = {}
    for p in provinces(root):
        path = raiz_motor(root) / f"territorios/{p['territory_id']}/config/{p['territory_id']}_2025.yaml"
        if p["code"] in INSULAR or not path.is_file():
            continue
        bridges = [b for b in regional_bridges(root, p["code"]) if b["u"] in known and b["v"] in known]
        skipped = [f"{b['u']}-{b['v']}" for b in regional_bridges(root, p["code"]) if b not in bridges]
        cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
        m02 = cfg["modulos"]["modulo_02_construir_adyacencias"]
        if not bridges or m02.get("topology_bridges"):
            continue
        m02["topology_bridges"] = bridges
        header = "".join(l for l in path.read_text(encoding="utf-8").splitlines(keepends=True) if l.startswith("#"))
        path.write_text(header + yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")
        report[p["territory_id"]] = [f"{b['admin_scope']} {b['u']}-{b['v']}" for b in bridges] + [f"OMITIDO {x}" for x in skipped]
    return report


def generate(root: Path, zip_path: Path) -> list[str]:
    master_path = raiz_motor(root) / "configuracion/catalogo_territorios_espana_2025.yaml"
    existing = {row["territory_id"] for row in yaml.safe_load(master_path.read_text(encoding="utf-8")).get("pilot_territories") or []}
    zip_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    template = (yaml.safe_load((raiz_motor(root) / "configuracion/contratos_infoelectoral.yaml").read_text(encoding="utf-8"))
                ["contracts"][f"{territorio_ids.id_legacy(TEMPLATE)}_{ELECTION_DATE}"])
    if zip_sha != template["source_sha256"]:
        raise ValueError("El ZIP no es el oficial declarado en el contrato de Huesca")
    stats = electoral_stats(zip_path)
    sources_template = (raiz_motor(root) / f"territorios/{TEMPLATE}/config/fuentes_oficiales.yaml").read_text(encoding="utf-8")
    added: list[str] = []
    for p in provinces(root):
        if p["territory_id"] in existing or (p["code"] in INSULAR and not _partition(root, p["territory_id"])):
            continue
        tid, label, code, k = p["territory_id"], p["label"], p["code"], p["k"]
        election_id = f"{territorio_ids.id_legacy(tid)}_{ELECTION_DATE}"  # T-220: los election_id no se renombran
        e = stats[code]
        _append(master_path,
                f"  - {{territory_id: {tid}, pilot_code: '{p['pilot_code']}', plate_code: '{p['plate']}', scope: congreso, "
                f"name: {label}, province_codes: ['{code}'], batch: congreso_provincias, status: generation_ready, "
                f"contract_level: production_m01_m06, production_authorization: AUTHORIZED, k_districts: {k}, "
                f"k_source: formula, k_rationale: \"{_rationale(p)}\"}}")
        _insert_before(raiz_motor(root) / "configuracion/politica_generacion_territorial_2025.yaml", "\narchipelago:", f"""
  {tid}:
    k: {k}
    k_source: formula
    partition_mode: {"physical_components_hamilton" if p["code"] in INSULAR else "province_hamilton"}
    rationale: "{_rationale(p)}"
    population_limits:
      population_floor_ratio: 0.85
      population_cap_ratio: 1.15
      target_tolerance_ratio: 0.15
      municipality_atomicity_limit_ratio: 1.15
      decided_at: "2026-10-31"
      evidence: "configuracion/politica_generacion_territorial_2025.yaml#territories.{TEMPLATE}.population_limits"
      rationale: "Reglas del Congreso del propietario, iguales que el piloto Huesca: suelo 85 %, techo 115 % y un municipio que cabe bajo el techo no se divide."
""")
        _append(raiz_motor(root) / "configuracion/preparacion_legislatura_vigente.yaml", f"""  - territory_id: {tid}
    pilot_code: {p['pilot_code']}
    name: {label}
    election_id: {election_id}
    election_date: '{ELECTION_DATE}'
    territorial: {{population_required_year: 2023, population_current_year: 2025, population_selected_year: 2023, population_lag_years: 0, population_reference_date: '2023-01-01', section_required_year: 2023, section_current_year: 2025, section_selected_year: 2023, section_lag_years: 0, section_reference_label: 'Secciones_2023', temporal_evidence: motor/configuracion/evidencia_disponibilidad_fuentes_territoriales_2026-09-30.json, action: ACQUIRE_WRONG_YEAR, reason: 'Congreso: elección general del 23-07-2023; población por sección y seccionado oficial 2023, contemporáneos de la elección.'}}
    electoral: {{source: 'Ministerio del Interior — Infoelectoral, resultados por mesa, Congreso 23-07-2023', granularity: section_party, action: ACQUIRE, definitive_gap_status: NOT_EVALUATED}}""")
        _append(raiz_motor(root) / "configuracion/registro_electoral.yaml",
                f"  {tid}: {{pilot_code: {p['pilot_code']}, name: {label}, election_id: {election_id}, "
                f"election_date: '{ELECTION_DATE}', title: Congreso de los Diputados 2023 — {p['name']}}}")
        _append(root / "datos/fuentes/territorios_espana.yaml", f"  - {{id: {tid}, name: {label}, province_codes: ['{code}']}}")
        _append(raiz_motor(root) / "configuracion/catalogo_preparacion.yaml", f"""- territory_id: {tid}
  name: {label}
  editions:
    '2025':
      territory_declared: true
      preparation_status: READY_INITIAL
      contract_path: territorios/{tid}/config/{tid}_2025.yaml
      territorial_source_declaration: territorios/{tid}/config/fuentes_oficiales.yaml
      electoral_source_declaration: null
      territorial_sources_prepared: false
      territorial_contract_complete: false
      territorial_product_available: false
      electoral_source_prepared: false
      electoral_product_available: false
      territorial_certification: NOT_CERTIFIED
      production_authorization: AUTHORIZED
      last_valid_checkpoint: null""")
        expected = "\n".join(f"      {key}: {repr(value) if key == 'ccaa' else value}" for key, value in e.items())
        _append(raiz_motor(root) / "configuracion/contratos_infoelectoral.yaml", f"""  {election_id}:
    territory_id: {tid}
    election_date: '{ELECTION_DATE}'
    publisher: {template['publisher']}
    license: '{template['license']}'
    source_url: {template['source_url']}
    source_sha256: {zip_sha}
    source_bytes: {template['source_bytes']}
    mirror: {{release_tag: {template['mirror']['release_tag']}, asset: {template['mirror']['asset']}}}
    election_prefix: '{ELECTION_PREFIX}'
    files:
      mesas: {template['files']['mesas']}
      candidaturas_mesa: {template['files']['candidaturas_mesa']}
      candidaturas: {template['files']['candidaturas']}
    province: '{code}'
    expected:
{expected}""")
        sources = sources_template.replace(TEMPLATE, tid).replace("Congreso Huesca", label).replace("'22'", f"'{code}'")
        target = raiz_motor(root) / f"territorios/{tid}/config/fuentes_oficiales.yaml"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(sources, encoding="utf-8")
        for workflow in WORKFLOWS:
            # Se añade tras la última provincia; sort_by_province_code la coloca en su sitio.
            path = root / ".github/workflows" / workflow
            lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
            listed = [i for i, line in enumerate(lines) if line.startswith("          - Congreso ")]
            inline = [i for i, line in enumerate(lines) if "options:" in line and "'Congreso " in line]
            if listed:
                lines.insert(listed[-1] + 1, f"          - {label}\n")
            elif inline:
                i = inline[0]
                lines[i] = lines[i].rstrip("\n").rstrip("]") + f", '{label}']\n"
            else:
                raise ValueError(f"{workflow}: no encuentro el selector de provincias")
            path.write_text("".join(lines), encoding="utf-8")
        added.append(tid)
    sort_by_province_code(root)
    for tid in added:
        _bootstrap_contract(root, next(p for p in provinces(root) if mismo_territorio(str(p["territory_id"] or ""), str(tid))))
    return added


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip", type=Path, required=True, help="02202307_MESA.zip oficial (release espejo)")
    parser.add_argument("--root-dir", type=Path, default=ROOT)
    args = parser.parse_args()
    added = generate(args.root_dir, args.zip)
    print(f"{len(added)} provincias dadas de alta: {', '.join(added)}")
    for tid, lines in inherit_bridges(args.root_dir, args.zip).items():
        print(tid, "·", "; ".join(lines))


if __name__ == "__main__":
    main()
