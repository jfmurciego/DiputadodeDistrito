"""Version 1.0.2; registro verificable de la campaña nacional; 2026-12-19.
Alcance: integridad estática del DAG A–J; estado: candidato.
Cambio/motivo: evitar IDs duplicados, dependencias rotas y matrices incoherentes.
Origen: nuevo; no sustituye a los gestores de ejecución territoriales.
Cambio 1.0.1: M-A8-05 (auditoría 18-12-2026): marca «# foto: 2026-12-18 motivo» en las funciones que el guardián T-728 listaba en foto_vivo_pendientes.json (caducaba el 2027-01-15); el conteo de filas de la matriz sale de las diez líneas A-J más el total; sin cambio de lógica de las aserciones.
Cambio 1.0.2: M-A3-14 (auditoría 19-12-2026): el certificador de candidatos del Congreso (NAT-I-001) y su prueba salieron del motor a archivo/legacy con los mismos bytes (lo comprueba test_mapa_vivo_muerto, que también exige que ya no estén en el motor); el dossier congelado los sigue listando como «implementados», así que esta prueba exige que existan solo los ficheros de NAT-B-002; sin cambio en el resto de aserciones.
Anterior: archivo/legacy/tests/test_national_campaign_registry_v1.0.1_20261219.py
"""
import csv
import json
from pathlib import Path

from herramientas.rutas_logicas import raiz_motor, ruta


ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "archivo/docs/ESTUDIOS/CAMPANA_NACIONAL_20261013"


def test_registry_ids_states_dependencies_and_dag_are_valid():
    registry = json.loads((CAMPAIGN / "TASK_REGISTRY.json").read_text())
    graph = json.loads((CAMPAIGN / "DEPENDENCIES.json").read_text())
    tasks = registry["tasks"]
    ids = [task["id"] for task in tasks]
    assert len(ids) == len(set(ids))
    assert all(task["status"] in registry["states"] for task in tasks)
    assert set(graph["nodes"]) == set(ids)
    assert all(edge["from"] in ids and edge["to"] in ids for edge in graph["edges"])
    assert all(dep in ids for task in tasks for dep in task["dependencies"])

    outgoing = {task_id: [] for task_id in ids}
    indegree = {task_id: 0 for task_id in ids}
    for edge in graph["edges"]:
        outgoing[edge["from"]].append(edge["to"])
        indegree[edge["to"]] += 1
    ready = sorted(task_id for task_id, degree in indegree.items() if degree == 0)
    visited = 0
    while ready:
        current = ready.pop(0)
        visited += 1
        for dependent in outgoing[current]:
            indegree[dependent] -= 1
            if indegree[dependent] == 0:
                ready.append(dependent)
    assert visited == len(ids), "dependency graph must be acyclic"


def test_completion_matrix_is_derived_from_task_registry():
    registry = json.loads((CAMPAIGN / "TASK_REGISTRY.json").read_text())
    rows = list(csv.DictReader((CAMPAIGN / "MATRIZ_CIERRE_AJ.csv").open(newline="")))
    tasks = registry["tasks"]
    by_line = {line: [task for task in tasks if task["line"] == line] for line in "ABCDEFGHIJ"}
    assert len(rows) == len(by_line) + 1  # las diez líneas A-J y la fila de total
    for row in rows[:-1]:
        expected = by_line[row["line"]]
        assert int(row["total_tasks"]) == len(expected)
        assert int(row["COMPLETE"]) == sum(task["status"] == "COMPLETE" for task in expected)
        assert int(row["READY"]) == sum(task["status"] == "READY" for task in expected)
        assert int(row["BLOCKED_EVIDENCE"]) == sum(task["status"] == "BLOCKED_EVIDENCE" for task in expected)
    total = rows[-1]
    assert int(total["total_tasks"]) == len(tasks)
    assert registry["main_sha"] == "21a4a150eb14f1abecd5d798b159d84a71df1f4a"
    columns = [key for key in rows[0] if key not in {"line", "total_tasks", "evidence"}]
    for column in columns:
        expected = sum(task["status"] == column for task in tasks)
        assert int(total[column]) == expected


def test_campaign_ledger_preserves_all_production_barriers():
    manifest = json.loads((CAMPAIGN / "CAMPAIGN_MANIFEST.json").read_text())
    assert manifest["state"] in {"NATIONAL_INCOMPLETE", "NATIONAL_EXHAUSTED_AUTHORIZED_WORK"}
    if manifest["state"] == "NATIONAL_EXHAUSTED_AUTHORIZED_WORK":
        registry = json.loads((CAMPAIGN / "TASK_REGISTRY.json").read_text())
        assert all(task["status"] not in {"READY", "DISCOVERED"} for task in registry["tasks"])
    assert manifest["baseline_main"] == "21a4a150eb14f1abecd5d798b159d84a71df1f4a"
    assert manifest["permissions"]["merge"] is False
    assert manifest["permissions"]["production_generation"] is False
    assert manifest["permissions"]["source_download"] is True
    assert manifest["source_acquisition_authorization"]["decision"] == "OWNER_AUTHORIZED"
    assert manifest["source_acquisition_authorization"]["receipt_verified"] is False
    assert "K=407" in manifest["owner_decisions_preserved"]
    assert "generation_authorized=false" in manifest["owner_decisions_preserved"]


def test_checkpoint_queues_and_blockers_agree_with_task_states():
    registry = json.loads((CAMPAIGN / "TASK_REGISTRY.json").read_text())
    checkpoint = json.loads((CAMPAIGN / "CHECKPOINT.json").read_text())
    review = json.loads((CAMPAIGN / "REVIEW_QUEUE.json").read_text())
    blockers = json.loads((CAMPAIGN / "BLOCKER_REGISTRY.json").read_text())
    locks = json.loads((CAMPAIGN / "RESOURCE_LOCKS.json").read_text())
    integration = json.loads((CAMPAIGN / "INTEGRATION_QUEUE.json").read_text())
    events = [json.loads(line) for line in (CAMPAIGN / "EVENT_LOG.jsonl").read_text().splitlines()]
    by_id = {task["id"]: task for task in registry["tasks"]}

    review_status = {"REVIEW_PASS": "REVIEW_PASS", "READY_TO_ASSIGN": "READY",
                     "PENDING_IMPLEMENTATION": "RUNNING", "IN_PROGRESS": "REVIEWING"}
    for item in review["items"]:
        assert by_id[item["task_id"]]["status"] == review_status[item["status"]]

    running = {task_id for task_id in checkpoint.get("running_work", [])}
    lock_running = {item["task"] for item in locks["locks"] if item["status"] == "RUNNING"}
    assert lock_running == running
    ready = set(checkpoint.get("ready_next", []))
    assert not running.intersection(ready)
    for task_id in running:
        assert by_id[task_id]["status"] in {"RUNNING", "TESTING", "IMPLEMENTED", "REVIEWING"}
    for task_id in ready:
        task = by_id[task_id]
        assert task["status"] == "READY"
        assert all(by_id[dep]["status"] in {"COMPLETE", "INTEGRATED", "REVIEW_PASS"}
                   for dep in task["dependencies"])
    expected_ready = {task["id"] for task in registry["tasks"]
                      if task["status"] == "READY"
                      and all(by_id[dep]["status"] in {"COMPLETE", "INTEGRATED", "REVIEW_PASS"}
                              for dep in task["dependencies"])}
    assert ready == expected_ready

    event_ids = [event.get("event_id", event.get("id")) for event in events]
    # CHECKPOINT.json documents the 2026-10-18 pre-reconciliation state
    # (see head_semantics). NAC continuation events are append-only evidence,
    # not retroactive mutations of that historical snapshot.
    assert checkpoint["head_semantics"] == "PRE_RECONCILIATION_VERIFIED_SNAPSHOT_NOT_FINAL_PR_HEAD"
    assert event_ids == [f"EV-{number:04d}" for number in range(1, len(events) + 1)]
    snapshot_event_id = checkpoint["latest_event"]
    assert snapshot_event_id in event_ids
    snapshot_index = event_ids.index(snapshot_event_id)
    assert checkpoint["created_at"] <= events[snapshot_index]["date"]
    assert all(
        event["date"] >= events[snapshot_index]["date"]
        for event in events[snapshot_index + 1:]
    )
    assert len(set(event_ids)) == len(events)
    review_pass = {item["task_id"] for item in review["items"]
                   if item["status"] == "REVIEW_PASS"}
    queued = {item["task_id"] for item in integration["items"]}
    assert review_pass.intersection({"NAT-B-002", "NAT-D-005", "NAT-I-001"}).issubset(queued)
    assert all(item["merge_authorized"] is False for item in integration["items"])

    for blocker in blockers["blockers"]:
        for task_id in blocker["tasks"]:
            assert by_id[task_id]["status"] in {"WAIT_OWNER", "BLOCKED_EVIDENCE", "BLOCKED_DEPENDENCY", "BLOCKED_ENVIRONMENT"}


# foto: 2026-12-18 dossier archivado CAMPANA_NACIONAL_20261013 (archivo/docs/ESTUDIOS): las 82 tareas del DAG A-J de TASK_REGISTRY.json están congeladas
def test_national_live_authorization_and_pr_reconciliation_is_explicit():
    registry = json.loads((CAMPAIGN / "TASK_REGISTRY.json").read_text())
    tasks = {row["id"]: row for row in registry["tasks"]}
    assert len(tasks) == 82
    assert tasks["NAT-C-056"]["status"] == "READY"
    assert tasks["NAT-C-056"]["permissions_required"] == []
    assert tasks["NAT-J-003"]["status"] == "IMPLEMENTED"
    assert tasks["NAT-F-003"]["status"] == "WAIT_OWNER"
    manifest = json.loads((CAMPAIGN / "CAMPAIGN_MANIFEST.json").read_text())
    assert manifest["state"] == "NATIONAL_INCOMPLETE"
    assert manifest["publication"]["pr"] == 268
    assert manifest["publication"]["merge_authorized"] is False
    assert manifest["permissions"]["production_generation"] is False
    assert manifest["source_acquisition_authorization"]["receipt_verified"] is False


def test_active_implementation_paths_are_real_and_match_task_scope():
    registry = json.loads((CAMPAIGN / "TASK_REGISTRY.json").read_text())
    by_id = {task["id"]: task for task in registry["tasks"]}
    for task_id in ("NAT-B-002", "NAT-I-001"):
        assert by_id[task_id]["files_affected"]
    # Nombres lógicos (relativos a motor/; pruebas/tests/ fuera): se resuelven con el mapa de rutas lógicas (T-754). NAT-I-001 salió del motor (M-A3-14,
    # retirado a archivo/legacy; ver la cabecera): el dossier congelado lo sigue listando y ya no hay implementación activa que exigir.
    assert all(ruta(raiz_motor(ROOT), rel).is_file() for rel in by_id["NAT-B-002"]["files_affected"])


# Bridge function-style regressions into the repository's unittest CI.
def load_tests(loader, tests, pattern):
    import unittest

    suite = unittest.TestSuite()
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            suite.addTest(unittest.FunctionTestCase(fn, description=name))
    return suite
