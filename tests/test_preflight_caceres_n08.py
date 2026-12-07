"""Versión 1.2.0; puerta N08 Congreso; 2026-12-03; candidato.
Pruebas de checkpoint, políticas fail-closed y contratos sintéticos.
CAMBIOS 1.1.0: T-253/T-322, los seis tests que leían territorios/congreso/contrato_congreso_2026.json vivo leen una
  copia congelada (tests/fixtures/preflight_caceres_n08, sha256 fijado); las aserciones no cambian.
CAMBIOS 1.2.0: T-666c, M01 pasa a 7.3.0; el expediente acredita el M01 7.2.0 archivado.
ANTERIOR: legacy/tests/test_preflight_caceres_n08_v1.1.0.py
"""
import hashlib
import importlib.util
import json
import copy
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from herramientas.rutas_logicas import raiz_motor, ruta  # noqa: E402
DOSSIER = ROOT / 'motor/docs/ESTUDIOS/N08_CACERES_20261012'
SPEC = importlib.util.spec_from_file_location('caceres_preflight_tool', ROOT / 'motor/herramientas/preflight_caceres_n08.py')
TOOL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TOOL)

# T-253: copia congelada del contrato Congreso (estado de main el 2026-11-30); el vivo lo reescribe la planificación.
CONTRATO_CONGELADO = ROOT / 'tests/fixtures/preflight_caceres_n08/contrato_congreso_2026.json'
CONTRATO_CONGELADO_SHA256 = '3dbdbe42f2a7c77dc95140fcf81fb81cb7e847f496c92de971813b3dc1417223'


def contrato_congelado():
    data = CONTRATO_CONGELADO.read_bytes()
    assert hashlib.sha256(data).hexdigest() == CONTRATO_CONGELADO_SHA256, 'fixture del contrato alterado'
    return json.loads(data)


class CaceresN08PreflightTests(unittest.TestCase):
    def test_component_bound_failure_is_a_reportable_m04_block_not_abort(self):
        result = TOOL._m04_component_diagnostic([500, 20, 30, 40], 3)
        self.assertFalse(result['necessary_condition'])
        self.assertEqual(result['reason'], 'PHYSICAL_COMPONENTS_EXCEED_K')
        self.assertFalse(result['feasibility_proven'])

    def test_m05_uses_exact_floor_not_target_for_non_divisible_province_mean(self):
        contract = contrato_congelado()
        source_binding = {
            role: {'edition': 2025, 'sha256': contract['sources'][role]['sha256']}
            for role in ('geometry', 'population')
        }
        fixture = TOOL._synthetic_m06_contract(
            contract, source_binding, province='39', quota=5, population=593623)
        nodes = fixture.pop('_fixture_nodes')
        edges = fixture.pop('_fixture_edges')
        floor, cap = TOOL._approved_m05_bounds(contract, quota=5, population=593623)
        self.assertEqual(floor, 100915.91)
        self.assertEqual(cap, 136533.29)
        result = TOOL._synthetic_m05_contract(
            contract, nodes, edges, province='39', floor=floor, cap=cap)
        self.assertEqual(result['status'], 'SYNTHETIC_CONTRACT_PASS_ONLY')
        self.assertFalse(result['optimizer_executed'])

    def test_recorded_run_is_fail_closed_and_hashable(self):
        report = json.loads((DOSSIER / 'preflight/PREFLIGHT.json').read_text())
        checkpoint = json.loads((DOSSIER / 'preflight/CHECKPOINT.json').read_text())
        self.assertEqual((report['province'], report['inputs']['sections'], report['inputs']['population'], report['inputs']['physical_edges'], report['inputs']['k_approved']), ('10', 411, 388190, 1125, 3))
        self.assertFalse(report['generation_authorized'])
        self.assertFalse(report['real_partition_created'])
        self.assertEqual(report['districts_generated'], 0)
        self.assertEqual(checkpoint['preflight_sha256'], hashlib.sha256((DOSSIER / 'preflight/PREFLIGHT.json').read_bytes()).hexdigest())
        tool_hash = hashlib.sha256((ROOT / 'legacy/n08_caceres_20261012/preflight_caceres_n08_v1.py').read_bytes()).hexdigest()
        self.assertEqual(report['tool_sha256'], tool_hash)
        self.assertEqual(checkpoint['tool_sha256'], tool_hash)
        self.assertFalse(checkpoint['generation_authorized'])

    def test_recorded_source_hashes_match_contract(self):
        report = json.loads((DOSSIER / 'preflight/PREFLIGHT.json').read_text())
        contract = contrato_congelado()
        for role in ('geometry', 'population'):
            self.assertEqual(report['source_binding'][role]['edition'], 2025)
            self.assertEqual(report['source_binding'][role]['sha256'], contract['sources'][role]['sha256'])
        artifact = ROOT / 'motor/docs/ESTUDIOS/N08_TOPOLOGIA_NACIONAL_20251012/producto/unidades/10.json.gz'
        self.assertEqual(hashlib.sha256(artifact.read_bytes()).hexdigest(), report['topology_unit_sha256'])

    def test_pending_policies_never_open_technical_gate(self):
        # El expediente 2026-10-12 se ejecutó sobre contrato 0.3; conservarlo
        # para revisar su bloqueo histórico sin atribuirle reglas N08 posteriores.
        contract = json.loads((ROOT / 'legacy/n08_caceres_20261012/contrato_congreso_2026_v0_3.json').read_text())
        pending, values = TOOL._approved_policies(contract)
        self.assertTrue(pending)
        self.assertIsNone(values)
        passed_m05 = {'status': 'SYNTHETIC_CONTRACT_PASS_ONLY'}
        passed_m06 = {'status': 'SYNTHETIC_OUTPUT_AUDIT_PASS'}
        self.assertFalse(TOOL.report_gate_ready(pending, 'limits pending', passed_m05, passed_m06))
        self.assertFalse(TOOL.report_gate_ready({}, None, passed_m05, passed_m06,
                                                ['CIRCUMSCRIPTION_COVERAGE_NOT_ACCREDITED_52_OF_52']))
        self.assertFalse(TOOL.report_gate_ready({}, None, {'status': 'BLOCKED'}, passed_m06))
        self.assertFalse(TOOL.report_gate_ready({}, None, passed_m05, {'status': 'BLOCKED'}))
        self.assertFalse(json.loads((DOSSIER / 'preflight/PREFLIGHT.json').read_text())['generation_authorized'])

    def test_m06_fixture_is_parameterized_and_rejects_wrong_quota(self):
        from ddd_core.congreso_preflight_adapter import audit_synthetic_partition
        contract = contrato_congelado()
        binding = {r: {'edition': 2025, 'sha256': contract['sources'][r]['sha256']} for r in ('geometry', 'population')}
        fixture = TOOL._synthetic_m06_contract(contract, binding, province='10', quota=3, population=388190)
        self.assertEqual(fixture['status'], 'SYNTHETIC_OUTPUT_AUDIT_PASS')
        self.assertFalse(fixture['policy_approved'])
        with self.assertRaisesRegex(ValueError, 'PARTITION_EXTERNAL_QUOTA_MISMATCH'):
            TOOL._synthetic_m06_contract(contract, binding, province='10', quota=2, population=388190)

    def test_m05_fixture_uses_actual_final_invariant_checker(self):
        contract = contrato_congelado()
        binding = {r: {'edition': 2025, 'sha256': contract['sources'][r]['sha256']} for r in ('geometry', 'population')}
        fixture = TOOL._synthetic_m06_contract(contract, binding, province='10', quota=3, population=388190)
        result = TOOL._synthetic_m05_contract(contract, fixture['_fixture_nodes'], fixture['_fixture_edges'], province='10')
        self.assertEqual(result['status'], 'SYNTHETIC_CONTRACT_PASS_ONLY')
        self.assertFalse(result['optimizer_executed'])

    def test_m05_policy_is_derived_from_approved_contract_and_pending_fails_closed(self):
        contract = contrato_congelado()
        binding = {r: {'edition': 2025, 'sha256': contract['sources'][r]['sha256']} for r in ('geometry', 'population')}
        fixture = TOOL._synthetic_m06_contract(contract, binding, province='10', quota=3, population=388190)
        result = TOOL._synthetic_m05_contract(contract, fixture['_fixture_nodes'], fixture['_fixture_edges'], province='10')
        self.assertEqual(result['municipality_policy'], 'preserve_when_feasible_split_by_whole_CUSEC_when_necessary')
        pending = copy.deepcopy(contract)
        pending['decisions']['municipal_indivisibility']['status'] = 'PENDING'
        with self.assertRaisesRegex(ValueError, 'CONGRESS_MUNICIPAL_POLICY_PENDING'):
            TOOL._synthetic_m05_contract(pending, fixture['_fixture_nodes'], fixture['_fixture_edges'], province='10')

    def test_dossier_manifest(self):
        manifest = json.loads((DOSSIER / 'MANIFEST.json').read_text())
        report = json.loads((DOSSIER / 'preflight/PREFLIGHT.json').read_text())
        self.assertFalse(manifest['generation_authorized'])
        self.assertEqual(manifest['tool_sha256'], report['tool_sha256'])
        # El manifiesto histórico es inmutable. Las rutas que evolucionan
        # con N08 0.4 se comprueban contra copias idénticas del HEAD acreditado;
        # ninguna de las 26 entradas ni un SHA del manifiesto se reescribe.
        original = {
            # El manifiesto de Cáceres acredita el estado histórico anterior a
            # M02 v7.3.3; mantenerlo ligado al snapshot archivado evita que la
            # nueva implementación se presente como parte de aquella evidencia.
            # T-666c: M01 7.3.0 (ENTRADA_CODIGO_CAMBIADO); el expediente acredita el 7.2.0 archivado.
            'modulos/01_preparar_base_territorial.py':
                'legacy/modulo01/01_preparar_base_territorial_v7.2.0.py',
            'modulos/02_construir_adyacencias.py':
                'legacy/modulo02/02_construir_adyacencias_v7.3.2.py',
            # T-297: Deslinde 1.1 lleva M03 a 7.6.0; el expediente acredita el 7.5.0 archivado.
            'modulos/03_construir_grafo.py':
                'legacy/modulo03/03_construir_grafo_v7.5.0.py',
            'ddd_core/congreso_contract.py':
                'legacy/n08_caceres_20261012/congreso_contract_v1_1.py',
            'territorios/congreso/contrato_congreso_2026.json':
                'legacy/n08_caceres_20261012/contrato_congreso_2026_v0_3.json',
            'tests/test_preflight_caceres_n08.py':
                'legacy/n08_caceres_20261012/test_preflight_caceres_n08_v1.py',
            'ddd_core/congreso_preflight_adapter.py':
                'legacy/n08_caceres_20261012/congreso_preflight_adapter_v0_1.py',
            'ddd_core/m05_population_repair.py':
                'legacy/n08_caceres_20261012/m05_population_repair_v1_6.py',
            'herramientas/preflight_caceres_n08.py':
                'legacy/n08_caceres_20261012/preflight_caceres_n08_v1.py',
            'ddd_core/m04_seed_engine.py':
                'legacy/ddd_core/m04_seed_engine_v7.6.4.py',
            'modulos/06_consolidar_distritos.py':
                'legacy/modulo06/06_consolidar_distritos_v7.2.2.py',
        }
        for rel, record in manifest['files'].items():
            data = ruta(raiz_motor(ROOT), original.get(rel, rel)).read_bytes()  # T-754: claves lógicas
            self.assertEqual((len(data), hashlib.sha256(data).hexdigest()), (record['bytes'], record['sha256']))

    def test_historical_product_transition_is_diagnostic_and_hash_bound(self):
        transition = ROOT / 'motor/docs/ESTUDIOS/N08_CIERRE_NACIONAL_20261013/TRANSICION.json'
        product = ROOT / 'motor/docs/ESTUDIOS/N08_TOPOLOGIA_NACIONAL_20251012/producto'
        topology = json.loads((product / 'manifest.json').read_text())
        contrato_congelado()  # verifica el sha del fixture
        current_sha = CONTRATO_CONGELADO_SHA256
        evidence = TOOL._verify_historical_transition(transition, product, topology, current_sha)
        self.assertEqual(evidence['status'], 'CANDIDATE_DIAGNOSTIC_ONLY')
        self.assertEqual(evidence['product_certification'], 'NOT_PERFORMED')
        self.assertFalse(evidence['generation_authorized'])
        self.assertEqual(evidence['current_contract_sha256'], current_sha)

        altered = ROOT / 'motor/docs/ESTUDIOS/N08_CIERRE_NACIONAL_20261013/TRANSICION.json'
        changed = json.loads(altered.read_text())
        changed['source_product']['product_manifest_sha256'] = '0' * 64
        # A modified transition is supplied from a temporary sibling tree so
        # its paths still resolve to the checked-in product and outer manifest.
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / 'docs/ESTUDIOS/N08_CIERRE_NACIONAL_20261013/TRANSICION.json'
            target.parent.mkdir(parents=True)
            target.write_text(json.dumps(changed))
            with self.assertRaisesRegex(ValueError, 'ARTIFACT_TRANSITION_PRODUCT_MANIFEST_HASH'):
                TOOL._verify_historical_transition(target, product, topology, current_sha)


if __name__ == '__main__':
    unittest.main()
