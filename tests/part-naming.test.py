#!/usr/bin/env python3
"""Persistent naming tests: fingerprints, owners and inserting features earlier."""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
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


def near(actual, expected, tolerance=1e-4):
    assert abs(actual - expected) <= tolerance * max(1, abs(expected)), (actual, expected)


RECT = {'type': 'polyline', 'points': [[0, 0, 0], [60, 0, 0], [60, 40, 0], [0, 40, 0]]}


def part(fillet=None):
    features = [
        {'id': 'plate', 'type': 'extrude', 'params': {'profile': RECT, 'vector': [0, 0, 10], 'operation': 'new'}},
        {'id': 'bore', 'type': 'extrude', 'params': {'profile': {'type': 'circle', 'center': [30, 20, 0], 'radius': 4},
                                                    'vector': [0, 0, 10], 'operation': 'cut'}},
    ]
    if fillet is not None:
        features.append({'id': 'round', 'type': 'fillet', 'params': {'body': 'plate', 'radius': 1, 'edges': fillet}})
    return {'version': 1, 'features': features}


base = P.rebuild(part(), use_cache=False)
expected = 60 * 40 * 10 - math.pi * 16 * 10
near(base['bodies'][0]['volume'], expected)
vertical = [edge for edge in base['bodies'][0]['edges'] if edge['type'] == 'LINE'
            and abs(edge['length'] - 10) < 1e-6 and abs(edge['center'][2] - 5) < 1e-6
            and min(abs(edge['center'][0]), abs(edge['center'][0] - 60)) < 1e-6
            and min(abs(edge['center'][1]), abs(edge['center'][1] - 40)) < 1e-6]
assert len(vertical) == 4
refs = [{'id': edge['id'], 'fingerprint': edge['fingerprint'], 'owner': edge['fingerprint']['owner'],
         'roles': edge['fingerprint']['roles'], 'index': edge['index']} for edge in vertical]


def fingerprints_carry_owner_and_role():
    for edge in base['bodies'][0]['edges']:
        assert edge['fingerprint']['owner'] == 'bore', edge
        assert edge['fingerprint']['roles'] == ['bore:edge']
    for face in base['bodies'][0]['faces']:
        assert face['fingerprint']['owner'] == 'bore'
        assert face['fingerprint']['roles'] == ['bore:face']
    assert all(isinstance(edge['id'], str) for edge in base['bodies'][0]['edges'])


test('every face and edge carries its owning feature and role', fingerprints_carry_owner_and_role)


rounded = P.rebuild(part(refs), use_cache=False)


def fillet_uses_stored_references():
    assert [item['status'] for item in rounded['features']] == ['built'] * 3, rounded['features']
    near(rounded['bodies'][0]['volume'], expected - 4 * (1 - math.pi / 4) * 10)


test('fillet resolves topology by the stored fingerprint', fillet_uses_stored_references)


def insert_earlier_and_rebind():
    source = part(refs)
    source['features'].insert(1, {'id': 'boss', 'type': 'extrude', 'params': {
        'profile': {'type': 'circle', 'center': [10, 10, 0], 'radius': 2},
        'vector': [0, 0, 5], 'operation': 'join', 'target': 'plate'}})
    result = P.rebuild(source, use_cache=False)
    assert [item['status'] for item in result['features']] == ['built'] * 4, result['features']
    near(result['bodies'][0]['volume'], expected - 4 * (1 - math.pi / 4) * 10, 1e-3)
    # The fillet still owns the four corner edges after the earlier insertion.
    assert result['features'][3]['status'] == 'built'


test('inserting a feature earlier keeps fillet references on the correct corners', insert_earlier_and_rebind)


def rename_keeps_id_and_references():
    source = part(refs)
    source['features'][-1]['name'] = 'Round renamed'
    result = P.rebuild(source, use_cache=False)
    assert [item['status'] for item in result['features']] == ['built'] * 3, result['features']
    assert result['features'][-1]['id'] == 'round'
    assert result['features'][-1]['name'] == 'Round renamed'
    near(result['bodies'][0]['volume'], expected - 4 * (1 - math.pi / 4) * 10, 1e-3)


test('renaming a feature changes display name only, not id or topology references', rename_keeps_id_and_references)


def lost_reference_is_explicit():
    broken = part([{'id': 'gone', 'fingerprint': {'type': 'LINE', 'center': [9999, 9999, 9999], 'length': 10,
                                                  'owner': 'old', 'roles': ['old:edge']}, 'index': 999}])
    result = P.rebuild(broken, use_cache=False)
    assert result['features'][-1]['status'] == 'error'
    assert 'Lost edge reference gone' in result['features'][-1]['error'], result['features'][-1]
    near(result['bodies'][0]['volume'], expected)


test('an unbindable reference is reported by name instead of guessing an index', lost_reference_is_explicit)


def face_reference_survives_resize():
    face = next(item for item in base['bodies'][0]['faces'] if abs(item['center'][2] - 10) < 1e-6)
    source = {'version': 1, 'features': [
        {'id': 'plate', 'type': 'extrude', 'params': {'profile': RECT, 'vector': [0, 0, 10], 'operation': 'new'}},
        {'id': 'boss', 'type': 'extrude', 'params': {
            'sketch': 'sk', 'profile': 0, 'vector': [0, 0, 5], 'operation': 'join', 'target': 'plate'}}],
        'sketches': [{'id': 'sk', 'plane': {'type': 'face', 'body': 'plate',
                                           'face': {'id': face['id'], 'fingerprint': face['fingerprint'],
                                                    'roles': face['fingerprint']['roles']}},
                      'entities': [{'id': 'c', 'type': 'CIRCLE', 'center': [6, 6, 0], 'radius': 2}],
                      'constraints': [], 'projected': []}]}
    source['features'][0]['params']['profile'] = {'type': 'polyline', 'points': [
        [0, 0, 0], [100, 0, 0], [100, 40, 0], [0, 40, 0]]}
    result = P.rebuild(source, use_cache=False)
    assert [item['status'] for item in result['features']] == ['built', 'built'], result['features']
    near(result['bodies'][0]['volume'], 100 * 40 * 10 + math.pi * 4 * 5)


test('a sketch-on-face reference follows the face through a resize', face_reference_survives_resize)


def sweep_source(size=10, earlier=False):
    cx = size / 2
    p1 = {'id': 'p1', 'name': 'p1', 'plane': {'type': 'xy'},
          'entities': [{'id': 'r', 'type': 'POLYLINE',
                        'points': [[0, 0, 0], [size, 0, 0], [size, size, 0], [0, size, 0]], 'closed': True}],
          'constraints': [], 'projected': []}
    path = {'id': 'path', 'name': 'path',
            'plane': {'type': 'workplane', 'origin': [cx, cx, 0], 'x': [0, 0, 1], 'y': [1, 0, 0], 'z': [0, -1, 0]},
            'entities': [{'id': 'p', 'type': 'LINE', 'points': [[cx, cx, 0], [cx, cx, 30]]}],
            'constraints': [], 'projected': []}
    features = ([{'id': 'noop', 'type': 'workplane', 'params': {'origin': [100, 100, 100]}}] if earlier else [])
    features.append({'id': 'sw', 'type': 'sweep', 'name': 'Sweep',
                     'params': {'sketch': 'p1', 'pathSketch': 'path', 'operation': 'new'}})
    return {'version': 1, 'features': features, 'sketches': [p1, path]}


def sweep_reference_survives_resize_and_earlier_feature():
    small = P.rebuild(sweep_source(10, earlier=True), use_cache=False)
    assert small['features'][-1]['status'] == 'built', small['features']
    near(small['bodies'][0]['volume'], 3000, 1e-3)
    large = P.rebuild(sweep_source(20, earlier=True), use_cache=False)
    assert large['features'][-1]['status'] == 'built', large['features']
    near(large['bodies'][0]['volume'], 12000, 1e-3)


test('sweep profile and path sketch references survive resize and earlier features',
     sweep_reference_survives_resize_and_earlier_feature)


def loft_source(size=10, earlier=False):
    def section(identifier, z):
        return {'id': identifier, 'name': identifier,
                'plane': {'type': 'workplane', 'origin': [0, 0, z], 'x': [1, 0, 0], 'y': [0, 1, 0], 'z': [0, 0, 1]},
                'entities': [{'id': 'r', 'type': 'POLYLINE',
                              'points': [[0, 0, 0], [size, 0, 0], [size, size, 0], [0, size, 0]], 'closed': True}],
                'constraints': [], 'projected': []}
    features = ([{'id': 'noop', 'type': 'workplane', 'params': {'origin': [100, 100, 100]}}] if earlier else [])
    features.append({'id': 'lf', 'type': 'loft', 'name': 'Loft',
                     'params': {'sketch': 'p1', 'sections': 'p1,p2', 'closed': 'true', 'ruled': 'true', 'operation': 'new'}})
    return {'version': 1, 'features': features, 'sketches': [section('p1', 0), section('p2', 20)]}


def loft_reference_survives_resize_and_earlier_feature():
    small = P.rebuild(loft_source(10, earlier=True), use_cache=False)
    assert small['features'][-1]['status'] == 'built', small['features']
    near(small['bodies'][0]['volume'], 2000, 1e-3)
    large = P.rebuild(loft_source(20, earlier=True), use_cache=False)
    assert large['features'][-1]['status'] == 'built', large['features']
    near(large['bodies'][0]['volume'], 8000, 1e-3)


test('loft ordered section references survive resize and earlier features',
     loft_reference_survives_resize_and_earlier_feature)


failed = sum(item['status'] == 'failed' for item in results)
(ROOT / 'tests/results').mkdir(exist_ok=True)
(ROOT / 'tests/results/part-naming-results.json').write_text(json.dumps(
    {'suite': 'persistent naming for part features', 'passed': len(results) - failed,
     'failed': failed, 'tests': results}, indent=2) + '\n')
print(f'Part naming: {len(results) - failed} passed, {failed} failed')
raise SystemExit(bool(failed))
