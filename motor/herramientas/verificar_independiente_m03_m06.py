#!/usr/bin/env python3
"""C-06 independent verifier: stdlib only, no producer or validator imports.

1.1.0 (auditoría 18-12, M-A4CERT-07): el verificador deja de depender de una configuración escrita a mano para tres territorios.
`verify(root, spec)` acepta además (todo opcional; sin esas claves se comporta como la 1.0.0):
  - composición «ligera» (`seccion,distrito,poblacion` de motor/datos/composicion): `section_field`, `district_field`,
    `province_field`, `municipality_field` (si la columna falta, provincia = sección[:2] y municipio = sección[:5]);
  - `graph` ausente: no se comprueba contigüidad, universo de secciones ni población por sección, y se dice en `checks_not_run`;
  - `expected_sections` (nº de secciones del contrato), `expected_province_districts` ({partición: K}), `max_mixed` (1 por defecto);
  - exenciones LEÍDAS del contrato (este código no las decide): `floor_exempt_municipalities`, `floor_exempt_partitions`,
    `cap_exempt_partitions`, y la partición dura de cada sección (`partition_by_municipality`, `partition_by_section`;
    `municipality_with_partition`: en islas la unidad municipal es «municipio:partición», como en el contrato);
  - `skip_checks` ({comprobación: motivo}) para lo que el contrato no permite comprobar con esta composición;
  - `accepted_decisions`: con configuración generada, la tolerancia del contrato se MIDE y se documenta (`outside_target_tolerance`)
    pero no bloquea (criterio del propietario: medir y documentar); solo la bloquean los fallos técnicos.
La configuración por territorio la genera `verificar_independiente_territorios.py` (lee el contrato; este módulo no lee YAML).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict, deque
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)


VERSION = "1.1.0"


def connected(nodes, adjacency):
    nodes = set(nodes)
    if not nodes:
        return False
    seen = {next(iter(nodes))}
    queue = deque(seen)
    while queue:
        node = queue.popleft()
        for neighbour in adjacency[node]:
            if neighbour in nodes and neighbour not in seen:
                seen.add(neighbour)
                queue.append(neighbour)
    return seen == nodes


def verify(root, spec):
    skip = dict(spec.get("skip_checks") or {})
    section_field = spec.get("section_field", "CUSEC_KEY")
    district_field = spec.get("district_field", "district_id")
    province_field = spec.get("province_field", "CPRO")
    municipality_field = spec.get("municipality_field", "CUMUN")
    pop_field = spec["population_field"]
    with (root / spec["composition"]).open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        rows = list(reader)
    for needed in (section_field, district_field, pop_field):
        if needed not in header:
            raise KeyError(f"composición sin la columna {needed!r}")

    def province(row):
        return str(row[province_field]).zfill(2) if province_field in header else str(row[section_field]).zfill(10)[:2]

    def code5(row):
        return str(row[municipality_field]).split(":", 1)[0] if municipality_field in header else str(row[section_field]).zfill(10)[:5]

    by_municipality = spec.get("partition_by_municipality") or {}
    by_section = spec.get("partition_by_section") or {}

    def partition(row):  # partición dura: la de la sección si el contrato la fija, la de su municipio o la provincia
        return by_section.get(str(row[section_field])) or by_municipality.get(code5(row)) or province(row)

    def municipality(row):  # unidad de la disciplina municipal; en islas (DDD_MUNICIPALITY_PARTITION) el municipio va con su partición
        if municipality_field in header:
            return str(row[municipality_field])
        return f"{code5(row)}:{partition(row)}" if spec.get("municipality_with_partition") else code5(row)

    checks_run, not_run = [], {}
    section_ids = [str(row[section_field]) for row in rows]
    technical_failures = []
    if len(section_ids) != len(set(section_ids)):
        technical_failures.append("duplicate_sections")
    checks_run.append("sections_unique")
    csv_population = {str(row[section_field]): int(float(row[pop_field])) for row in rows}
    adjacency = None
    if spec.get("graph"):
        graph = json.loads((root / spec["graph"]).read_text(encoding="utf-8"))
        nodes = {str(row["id"]): int(row["pop"]) for row in graph["nodes"]}
        adjacency = {node: set() for node in nodes}
        for edge in graph["edges"]:
            left, right = str(edge["u"]), str(edge["v"])
            adjacency[left].add(right)
            adjacency[right].add(left)
        if set(section_ids) != set(nodes):
            technical_failures.append("section_universe_mismatch")
        if csv_population != nodes:
            technical_failures.append("section_population_mismatch")
        checks_run += ["section_universe_vs_graph", "section_population_vs_graph"]
    else:
        motive = "sin grafo M03 de este territorio: no se comprueban contigüidad, universo de secciones ni población por sección"
        not_run.update({"section_universe_vs_graph": motive, "section_population_vs_graph": motive, "contiguity": motive})
    if spec.get("expected_sections") is not None:
        if len(set(section_ids)) != int(spec["expected_sections"]):
            technical_failures.append("section_count_mismatch")
        checks_run.append("section_count_vs_contract")
    else:
        not_run["section_count_vs_contract"] = "la configuración no trae expected_sections"

    districts = defaultdict(list)
    for row in rows:
        districts[int(row[district_field])].append(row)
    if len(districts) != int(spec["expected_k"]):
        technical_failures.append("k_mismatch")
    total = sum(csv_population.values())
    if total != int(spec["expected_population"]):
        technical_failures.append("total_population_mismatch")
    checks_run += ["k", "total_population"]
    target = total / int(spec["expected_k"])
    floor, cap = target * spec["floor_ratio"], target * spec["cap_ratio"]
    tolerance = target * spec["tolerance_ratio"]
    floor_exempt_municipalities = {str(code) for code in spec.get("floor_exempt_municipalities") or []}
    floor_exempt_partitions = {str(code) for code in spec.get("floor_exempt_partitions") or []}
    cap_exempt_partitions = {str(code) for code in spec.get("cap_exempt_partitions") or []}
    disconnected, province_crossings, hard, outside, exempt_floor, exempt_cap = [], [], [], [], [], []
    district_municipalities, partition_count = {}, defaultdict(int)
    for district, district_rows in sorted(districts.items()):
        ids = {str(row[section_field]) for row in district_rows}
        population = sum(csv_population[node] for node in ids)
        partitions = {partition(row) for row in district_rows}
        district_municipalities[district] = {municipality(row) for row in district_rows}
        if adjacency is not None and not connected(ids, adjacency):
            disconnected.append(district)
        if len(partitions) != 1:
            province_crossings.append(district)
        else:
            partition_count[next(iter(partitions))] += 1
        # Exenciones tal como las declara el contrato (la regla es la del productor: municipio tocado o partición «primera»).
        floor_here, cap_here = floor, cap
        if any(code.split(":", 1)[0] in floor_exempt_municipalities for code in district_municipalities[district]) \
                or sorted(partitions)[0] in floor_exempt_partitions:
            floor_here = 0.0
            exempt_floor.append(district)
        if len(partitions) == 1 and next(iter(partitions)) in cap_exempt_partitions:
            cap_here = math.inf
            exempt_cap.append(district)
        if not floor_here <= population <= cap_here:
            hard.append(district)
        if abs(population - target) > tolerance + 1e-9:
            outside.append(district)
    checks_run += ["province_single", "hard_population_limits", "target_tolerance"]
    if adjacency is not None:
        checks_run.append("contiguity")
    if floor_exempt_municipalities or floor_exempt_partitions or cap_exempt_partitions:
        checks_run.append("exemptions_from_contract")
    expected_by_province = {str(k): int(v) for k, v in (spec.get("expected_province_districts") or {}).items()}
    province_count_mismatch = sorted(p for p, k in expected_by_province.items() if partition_count.get(p, 0) != k)
    if expected_by_province:
        checks_run.append("districts_per_province")
    else:
        not_run["districts_per_province"] = "la configuración no trae expected_province_districts"
    if "province_single" in skip:
        province_crossings = []
        checks_run.remove("province_single")
        not_run["province_single"] = skip["province_single"]

    atomicity_violations, mixed_violations = [], []
    if "municipal_discipline" in skip:
        not_run["municipal_discipline"] = skip["municipal_discipline"]
    else:
        municipality_rows = defaultdict(list)
        for row in rows:
            municipality_rows[municipality(row)].append(row)
        atomicity_limit = target * spec["atomicity_ratio"]
        max_mixed = int(spec.get("max_mixed") or 1)
        for code, items in municipality_rows.items():
            ids = {int(row[district_field]) for row in items}
            population = sum(int(float(row[pop_field])) for row in items)
            if population <= atomicity_limit + 1e-9 and len(ids) > 1:
                atomicity_violations.append(code)
            mixed = sum(len(district_municipalities[district]) > 1 for district in ids)
            if len(ids) > 1 and mixed > max_mixed:
                mixed_violations.append(code)
        checks_run.append("municipal_discipline")
    technical_failures += [
        name for name, values in (
            ("disconnected_districts", disconnected),
            ("province_crossings", province_crossings),
            ("province_district_count_mismatch", province_count_mismatch),
            ("hard_population_violations", hard),
            ("municipality_atomicity_violations", atomicity_violations),
            ("municipality_mixed_district_violations", mixed_violations),
        ) if values
    ]
    decision = "BLOCKED_INDEPENDENT_VALIDATION" if technical_failures else "BLOCKED_TARGET_TOLERANCE" if outside else "PASS"
    accepted = list(spec.get("accepted_decisions") or [spec["expected_decision"]])
    verification_errors = [] if decision in accepted else ["unexpected_decision"]
    return {"territory_id":spec["territory_id"],"decision":decision,"expected_decision":spec.get("expected_decision"),"accepted_decisions":accepted,"sections":len(rows),"population":total,"districts":len(districts),"disconnected":disconnected,"province_crossings":province_crossings,"province_district_count_mismatch":province_count_mismatch,"hard_population_violations":hard,"floor_exempt_districts":exempt_floor,"cap_exempt_districts":exempt_cap,"outside_target_tolerance":outside,"municipality_atomicity_violations":atomicity_violations,"municipality_mixed_district_violations":mixed_violations,"technical_failures":technical_failures,"checks_run":checks_run,"checks_not_run":not_run,"verification_errors":verification_errors}


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--config",type=Path,required=True);parser.add_argument("--output",type=Path,required=True);args=parser.parse_args()
    root=raiz_motor(Path(__file__).resolve().parents[2]);payload=json.loads(args.config.read_text(encoding="utf-8"));results=[verify(root,spec) for spec in payload["territories"]]
    report={"schema_version":"1.0.0","tool_version":VERSION,"audit_finding":"C-06","independence":"stdlib_only_no_imports_from_modulos_ddd_core_or_existing_validator","territories":results,"decision":"PASS" if all(not row["verification_errors"] for row in results) else "FAIL"}
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8");print(json.dumps(report,ensure_ascii=False,indent=2))
    if report["decision"] != "PASS": raise SystemExit(1)


if __name__=="__main__": main()
