#!/usr/bin/env python3
"""Real OCCT tests for the parametric part rebuild engine and its worker protocol."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import part_model as P

results = []


def test(name, fn):
    try:
        fn()
        results.append({'name': name, 'status': 'passed'})
        print('PASS', name, flush=True)
    except Exception as error:
        traceback.print_exc()
        results.append({'name': name, 'status': 'failed', 'error': str(error)})


def near(actual, expected, tolerance=1e-5):
    assert abs(actual - expected) <= tolerance * max(1, abs(expected)), (actual, expected)


RECT = {'type': 'polyline', 'points': [[0, 0, 0], ['d1', 0, 0], ['d1', 'd2', 0], [0, 'd2', 0]]}
BORE = {'type': 'circle', 'center': ['d1/2', 'd2/2', 0], 'radius': 'd3'}


def part(width=60, depth=40, radius=4, fillet=None):
    features = [
        {'id': 'plate', 'type': 'extrude', 'name': 'Plate',
         'params': {'profile': RECT, 'vector': [0, 0, 10], 'operation': 'new'}},
        {'id': 'bore', 'type': 'extrude', 'name': 'Bore',
         'params': {'profile': BORE, 'vector': [0, 0, 10], 'operation': 'cut'}},
    ]
    if fillet is not None:
        features.append({'id': 'round', 'type': 'fillet', 'name': 'Corner fillet',
                         'params': {'radius': 1, 'edges': fillet}})
    return {'version': 1, 'parameters': [{'name': 'd1', 'expression': width},
                                         {'name': 'd2', 'expression': depth},
                                         {'name': 'd3', 'expression': radius}],
            'features': features}


def corner_edges(result):
    picked = []
    for edge in result['bodies'][0]['edges']:
        x, y, z = edge['center']
        if edge['type'] == 'LINE' and abs(edge['length'] - 10) < 1e-6 and abs(z - 5) < 1e-6 and \
           min(abs(x), abs(x - result['parameters']['d1'])) < 1e-6 and \
           min(abs(y), abs(y - result['parameters']['d2'])) < 1e-6:
            picked.append({'id': edge['id'], 'fingerprint': edge['fingerprint']})
    assert len(picked) == 4, len(picked)
    return picked


plate = P.rebuild(part(), use_cache=False)
base_volume = 60 * 40 * 10 - math.pi * 16 * 10


def box_and_hole():
    assert len(plate['bodies']) == 1
    body = plate['bodies'][0]
    near(body['volume'], base_volume)
    near(body['area'], 2 * (2400 - math.pi * 16) + 2 * (60 + 40) * 10 + 2 * math.pi * 4 * 10)
    assert len(body['faces']) == 7, len(body['faces'])
    assert len(body['faceIds']) == len(body['faces']) == len(set(body['faceIds']))
    assert len(body['edgeIds']) == len(body['edges']) == len(set(body['edgeIds']))
    assert len(body['mesh']['vertices']) > 0 and len(body['mesh']['faces']) > 0
    assert [item['status'] for item in plate['features']] == ['built', 'built']
    assert plate['parameters'] == {'d1': 60.0, 'd2': 40.0, 'd3': 4.0}


test('extrude + cut rebuilds an exact analytic body with stable face/edge ids', box_and_hole)


references = corner_edges(plate)
rounded = P.rebuild(part(fillet=references), use_cache=False)


def fillet_result():
    assert len(rounded['bodies']) == 1
    body = rounded['bodies'][0]
    near(body['volume'], base_volume - 4 * (1 - math.pi / 4) * 10, 1e-4)
    assert len(body['faces']) == 11, len(body['faces'])
    assert [item['status'] for item in rounded['features']] == ['built', 'built', 'built']


test('fillet on fingerprint references rounds the correct four corners', fillet_result)


def failed_feature_is_skipped():
    broken = part(fillet=[{'id': 'missing-edge', 'fingerprint': {'type': 'LINE', 'center': [999, 999, 999]}, 'index': 999}])
    result = P.rebuild(broken, use_cache=False)
    assert [item['status'] for item in result['features']] == ['built', 'built', 'error']
    assert 'missing-edge' in result['features'][-1]['error']
    near(result['bodies'][0]['volume'], base_volume)
    later = part(fillet=[{'id': 'missing-edge', 'fingerprint': {}, 'index': 999}])
    later['features'].append({'id': 'boss', 'type': 'extrude', 'params': {
        'profile': {'type': 'circle', 'center': [10, 10, 8], 'radius': 2},
        'vector': [0, 0, 5], 'operation': 'join'}})
    rebuilt = P.rebuild(later, use_cache=False)
    assert [item['status'] for item in rebuilt['features']] == ['built', 'built', 'error', 'built']
    assert rebuilt['bodies'][0]['volume'] > base_volume


test('a failed feature is reported and skipped; later features still build', failed_feature_is_skipped)


def resize_rebinds_references():
    wide = P.rebuild(part(width=100, fillet=references), use_cache=False)
    assert [item['status'] for item in wide['features']] == ['built', 'built', 'built'], wide['features']
    expected = 100 * 40 * 10 - math.pi * 16 * 10 - 4 * (1 - math.pi / 4) * 10
    near(wide['bodies'][0]['volume'], expected, 1e-4)
    assert len(wide['bodies'][0]['faces']) == 11


test('a plate resize 60 to 100 rebinds fillets to the correct corners', resize_rebinds_references)


def prefix_cache():
    with tempfile.TemporaryDirectory(prefix='kestrel-part-cache-test-') as directory:
        previous = os.environ.get('KESTREL_PART_CACHE')
        os.environ['KESTREL_PART_CACHE'] = directory
        try:
            source = part(fillet=references)
            first = P.rebuild(source)
            second = P.rebuild(source)
            assert first['hash'] == second['hash']
            assert second['cachedFrom'] == 3, second['cachedFrom']
            near(first['bodies'][0]['volume'], second['bodies'][0]['volume'])
            source['features'].append({'id': 'extra', 'type': 'extrude', 'params': {
                'profile': {'type': 'circle', 'center': [10, 10, 8], 'radius': 2},
                'vector': [0, 0, 5], 'operation': 'new'}})
            extended = P.rebuild(source)
            assert extended['cachedFrom'] == 3, extended['cachedFrom']
            assert len(extended['bodies']) == 2
            source['parameters'][0]['expression'] = 80
            changed = P.rebuild(source)
            assert changed['cachedFrom'] == 0, changed['cachedFrom']
            assert [item['status'] for item in changed['features']][:3] == ['built'] * 3
        finally:
            if previous is None:
                os.environ.pop('KESTREL_PART_CACHE', None)
            else:
                os.environ['KESTREL_PART_CACHE'] = previous


test('rebuild cache reuses the unchanged prefix and rebuilds after the first change', prefix_cache)


def rollback_and_suppression():
    source = part(fillet=references)
    source['rollbackIndex'] = 2
    result = P.rebuild(source, use_cache=False)
    assert result['features'][-1]['status'] == 'rollback'
    near(result['bodies'][0]['volume'], base_volume)
    source['rollbackIndex'] = None
    source['features'][1]['suppressed'] = True
    result = P.rebuild(source, use_cache=False)
    assert result['features'][1]['status'] == 'skipped'
    assert result['features'][2]['status'] == 'built'
    near(result['bodies'][0]['volume'], 24000 - 4 * (1 - math.pi / 4) * 10, 1e-4)


test('rollback marker and suppression are honored', rollback_and_suppression)


def expression_parity():
    scope = P.parameters([{'name': 'd1', 'expression': '2*sqrt(9)'},
                          {'name': 'd2', 'expression': 'd1+deg*180'},
                          {'name': 'd3', 'expression': 'max(d1,d2,pi)'},
                          {'name': 'd4', 'expression': 'pow(2,3)'}])
    near(scope['d1'], 6)
    near(scope['d2'], 6 + math.pi)
    near(scope['d3'], 6 + math.pi)
    near(scope['d4'], 8)
    assert P.resolve(['d1', 'd1*2', 'polyline'], scope) == [6.0, 12.0, 'polyline']
    try:
        P.parameters([{'name': 'a', 'expression': 'b'}, {'name': 'b', 'expression': 'a'}])
        raise AssertionError('dependency cycle was accepted')
    except ValueError as error:
        assert 'cycle' in str(error)
    try:
        P.expression('__import__("os")')
        raise AssertionError('non-whitelisted function was accepted')
    except ValueError:
        pass


test('parameter expressions are bounded, cycle-safe and match the browser grammar', expression_parity)


def input_validation():
    try:
        P.rebuild({'version': 99, 'features': []}, use_cache=False)
        raise AssertionError('unsupported part version was accepted')
    except ValueError as error:
        assert 'version' in str(error)
    for invalid in ({'version': 1, 'features': [{'id': 'x', 'type': 'unknown'}]},
                    {'version': 1, 'features': [{'id': 'x', 'type': 'extrude', 'params': {
                        'profile': RECT, 'vector': [0, 0, 10], 'operation': 'weld'}}]},
                    {'version': 1, 'features': [{'id': 'x', 'type': 'extrude', 'params': {
                        'profile': RECT, 'vector': [0, 0, 10], 'operation': 'new', 'taper': 100}}]}):
        result = P.rebuild(invalid, use_cache=False)
        assert any(item['status'] == 'error' for item in result['features']), invalid
        assert result['bodies'] == []


test('invalid feature definitions are contained as errors', input_validation)


def worker_protocol():
    request = json.dumps({'part': part(), 'tolerance': 0.2})
    process = subprocess.run([sys.executable, str(ROOT / 'tools' / 'part_worker.py')],
                             input=request, text=True, capture_output=True, timeout=60)
    assert process.returncode == 0, process.stderr
    response = json.loads(process.stdout)
    assert 'result' in response, response
    near(response['result']['bodies'][0]['volume'], base_volume)
    bad = subprocess.run([sys.executable, str(ROOT / 'tools' / 'part_worker.py')],
                         input='{"part":{"version":1,"features":[{"id":"x","type":"nope"}]}}',
                         text=True, capture_output=True, timeout=60)
    assert bad.returncode == 0 and 'result' in json.loads(bad.stdout)


test('part_worker.py keeps stdout as pure JSON and validates the request', worker_protocol)


failed = sum(item['status'] == 'failed' for item in results)
(ROOT / 'tests/results').mkdir(exist_ok=True)
(ROOT / 'tests/results/part-model-results.json').write_text(json.dumps(
    {'suite': 'actual OCCT parametric part rebuild', 'passed': len(results) - failed,
     'failed': failed, 'tests': results}, indent=2) + '\n')
print(f'Part model: {len(results) - failed} passed, {failed} failed')
raise SystemExit(bool(failed))
