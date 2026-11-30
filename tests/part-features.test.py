#!/usr/bin/env python3
"""Real OCCT tests for the extended part feature set and multi-body rules."""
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


def near(actual, expected, tolerance=1e-5):
    assert abs(actual - expected) <= tolerance * max(1, abs(expected)), (actual, expected)


def plate(features=None):
    return {'version': 1, 'features': [
        {'id': 'plate', 'type': 'box', 'params': {'width': 60, 'depth': 40, 'height': 10}},
    ] + (features or [])}


def hole(params, kind='hole'):
    return {'id': 'bore', 'type': kind, 'name': 'Bore',
            'params': dict({'points': [[30, 20, 10]], 'diameter': 8, 'depth': 10,
                            'direction': [0, 0, -1], 'operation': 'cut'}, **params)}


simple = P.rebuild(plate([hole({})]), use_cache=False)
counterbore = P.rebuild(plate([hole({'type': 'counterbore', 'headDiameter': 16, 'headDepth': 2})]), use_cache=False)


def holes_are_exact_native_cuts():
    assert [item['status'] for item in simple['features']] == ['built', 'built'], simple['features']
    near(simple['bodies'][0]['volume'], 24000 - math.pi * 16 * 10)
    assert len(simple['bodies'][0]['faces']) == 7
    near(counterbore['bodies'][0]['volume'], 24000 - (math.pi * 16 * 10 + math.pi * (64 - 16) * 2))


test('simple and counterbored holes remove exact cylindrical material', holes_are_exact_native_cuts)


def hole_placement_from_sketch_points():
    source = plate([hole({'sketch': 'pts', 'points': None})])
    source['sketches'] = [{'id': 'pts', 'plane': {'type': 'workplane', 'origin': [0, 0, 10], 'x': [1, 0, 0], 'y': [0, 1, 0]}, 'constraints': [], 'projected': [],
                           'entities': [{'id': 'p1', 'type': 'POINT', 'position': [30, 20, 10]}]}]
    result = P.rebuild(source, use_cache=False)
    assert [item['status'] for item in result['features']] == ['built', 'built'], result['features']
    near(result['bodies'][0]['volume'], 24000 - math.pi * 16 * 10)


test('hole placement can come from sketch points on a named plane', hole_placement_from_sketch_points)


def rectangular_and_circular_patterns():
    rect = P.rebuild(plate([{'id': 'pattern', 'type': 'pattern', 'params': {
        'source': 'plate', 'type': 'rectangular', 'countX': 3, 'countY': 2,
        'spacingX': 70, 'spacingY': 50, 'operation': 'new'}}]), use_cache=False)
    assert [item['status'] for item in rect['features']] == ['built', 'built'], rect['features']
    assert len(rect['bodies']) == 6, len(rect['bodies'])
    for body in rect['bodies']:
        near(body['volume'], 24000)
    circular = P.rebuild(plate([{'id': 'pattern', 'type': 'pattern', 'params': {
        'source': 'plate', 'type': 'circular', 'count': 4, 'angle': 360,
        'axisStart': [0, 0, 0], 'axisEnd': [0, 0, 1], 'operation': 'new'}}]), use_cache=False)
    assert len(circular['bodies']) == 4, circular['features']


test('rectangular and circular patterns create independent native bodies', rectangular_and_circular_patterns)


def mirror_about_a_plane():
    result = P.rebuild(plate([{'id': 'mirror', 'type': 'mirror', 'params': {
        'source': 'plate', 'plane': 'YZ', 'origin': [0, 0, 0], 'operation': 'new'}}]), use_cache=False)
    assert [item['status'] for item in result['features']] == ['built', 'built'], result['features']
    assert len(result['bodies']) == 2
    near(result['bodies'][1]['volume'], 24000)


test('mirror creates a second body about an origin plane', mirror_about_a_plane)


def workplanes_do_not_change_geometry():
    source = plate([{'id': 'wp', 'type': 'workplane', 'params': {
        'origin': [0, 0, 10], 'x': [1, 0, 0], 'y': [0, 1, 0]}},
        {'id': 'axis', 'type': 'workaxis', 'params': {'origin': [0, 0, 0], 'axis': [0, 0, 1]}}])
    result = P.rebuild(source, use_cache=False)
    assert [item['status'] for item in result['features']] == ['built', 'built', 'built']
    assert len(result['bodies']) == 1, result['features']
    near(result['bodies'][0]['volume'], 24000)


test('work plane and work axis features are construction data only', workplanes_do_not_change_geometry)


def multi_body_boolean_rules():
    source = {'version': 1, 'features': [
        {'id': 'first', 'type': 'box', 'params': {'width': 20, 'depth': 20, 'height': 10}},
        {'id': 'second', 'type': 'box', 'params': {'width': 10, 'depth': 10, 'height': 10,
                                                   'origin': [50, 0, 0]}},
        {'id': 'cutter', 'type': 'box', 'params': {'width': 5, 'depth': 5, 'height': 10,
                                                  'origin': [52, 0, 0], 'operation': 'cut'}},
        {'id': 'firstCut', 'type': 'box', 'params': {'width': 2, 'depth': 2, 'height': 10,
                                                    'origin': [1, 1, 0], 'operation': 'cut'}},
    ]}
    result = P.rebuild(source, use_cache=False)
    assert [item['status'] for item in result['features']] == ['built'] * 4, result['features']
    assert len(result['bodies']) == 2
    # The cut lands only in the body the tool actually meets (the second one).
    near(result['bodies'][0]['volume'], 4000 - 4 * 10)
    near(result['bodies'][1]['volume'], 1000 - 25 * 10)


test('cut targets the body the tool meets and the first solid has no boolean choice', multi_body_boolean_rules)


def cache_keeps_replay_tools():
    import os
    import tempfile
    with tempfile.TemporaryDirectory(prefix='kestrel-part-features-') as directory:
        previous = os.environ.get('KESTREL_PART_CACHE')
        os.environ['KESTREL_PART_CACHE'] = directory
        try:
            source = plate([{'id': 'pattern', 'type': 'pattern', 'params': {
                'source': 'plate', 'type': 'rectangular', 'countX': 2,
                'spacingX': 70, 'operation': 'new'}}])
            first = P.rebuild(source)
            second = P.rebuild(source)
            assert second['cachedFrom'] == 2, second['cachedFrom']
            assert len(second['bodies']) == len(first['bodies']) == 2
        finally:
            if previous is None:
                os.environ.pop('KESTREL_PART_CACHE', None)
            else:
                os.environ['KESTREL_PART_CACHE'] = previous


test('prefix cache preserves feature tools needed for replay', cache_keeps_replay_tools)


failed = sum(item['status'] == 'failed' for item in results)
(ROOT / 'tests/results').mkdir(exist_ok=True)
(ROOT / 'tests/results/part-features-results.json').write_text(json.dumps(
    {'suite': 'actual OCCT part features', 'passed': len(results) - failed,
     'failed': failed, 'tests': results}, indent=2) + '\n')
print(f'Part features: {len(results) - failed} passed, {failed} failed')
raise SystemExit(bool(failed))
