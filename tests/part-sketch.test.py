#!/usr/bin/env python3
"""Real OCCT tests for part sketches, profile loops and projected geometry."""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import part_model as P
import part_sketch as S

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


def rectangle(x0, y0, x1, y1, prefix='l'):
    return [
        {'id': prefix + '1', 'type': 'LINE', 'points': [[x0, y0, 0], [x1, y0, 0]]},
        {'id': prefix + '2', 'type': 'LINE', 'points': [[x1, y0, 0], [x1, y1, 0]]},
        {'id': prefix + '3', 'type': 'LINE', 'points': [[x1, y1, 0], [x0, y1, 0]]},
        {'id': prefix + '4', 'type': 'LINE', 'points': [[x0, y1, 0], [x0, y0, 0]]},
    ]


def sketch(entities, plane=None, projected=None):
    return {'id': 'sk1', 'name': 'Profile', 'plane': plane or {'type': 'xy'},
            'entities': entities, 'constraints': [], 'projected': projected or []}


def part(sketch_data, parameters=None):
    return {'version': 1, 'parameters': parameters or [{'name': 'w', 'expression': 60},
                                                       {'name': 'h', 'expression': 40},
                                                       {'name': 'r', 'expression': 4}],
            'sketches': [sketch_data],
            'features': [{'id': 'plate', 'type': 'extrude', 'name': 'Plate',
                          'params': {'sketch': 'sk1', 'profile': 0, 'vector': [0, 0, 10], 'operation': 'new'}}]}


plate_entities = [
    {'id': 'l1', 'type': 'LINE', 'points': [[0, 0, 0], ['w', 0, 0]]},
    {'id': 'l2', 'type': 'LINE', 'points': [['w', 0, 0], ['w', 'h', 0]]},
    {'id': 'l3', 'type': 'LINE', 'points': [['w', 'h', 0], [0, 'h', 0]]},
    {'id': 'l4', 'type': 'LINE', 'points': [[0, 'h', 0], [0, 0, 0]]},
    {'id': 'c1', 'type': 'CIRCLE', 'center': ['w/2', 'h/2', 0], 'radius': 'r'},
]
plate_sketch = sketch(plate_entities)
plate_sketch['constraints'] = [
    {'id': 'd1c', 'type': 'distance', 'a': {'entity': 'l1'}, 'b': {'entity': 'l2'}, 'value': 60},
    {'id': 'd2c', 'type': 'radius', 'a': {'entity': 'c1'}, 'value': 4},
]
first = P.rebuild(part(plate_sketch), use_cache=False)
expected = 60 * 40 * 10 - math.pi * 16 * 10


def rectangle_with_circle():
    assert [item['status'] for item in first['features']] == ['built'], first['features']
    assert len(first['bodies']) == 1
    near(first['bodies'][0]['volume'], expected)
    assert len(first['bodies'][0]['faces']) == 7
    assert first['sketches'][0]['status'] == 'ok'
    profiles = first['sketches'][0]['profiles']
    assert len(profiles) == 1 and len(profiles[0]['holes']) == 1, profiles
    near(profiles[0]['area'], 2400 - math.pi * 16)
    near(profiles[0]['holes'][0]['radius'], 4)


test('sketch on XY with a rectangle and an inner circle extrudes to a hole', rectangle_with_circle)


def dimensions_are_named_parameters():
    assert first['parameters']['d1'] == 60.0, first['parameters']
    assert first['parameters']['d2'] == 4.0, first['parameters']
    assert first['sketches'][0]['status'] == 'ok'
    changed = part(plate_sketch)
    changed['parameters'][0]['expression'] = 100
    result = P.rebuild(changed, use_cache=False)
    near(result['bodies'][0]['volume'], 100 * 40 * 10 - math.pi * 16 * 10)
    assert [item['status'] for item in result['features']] == ['built']


test('sketch dimensions become named part parameters and edits rebuild the body', dimensions_are_named_parameters)


def open_profile_is_reported():
    broken = part(sketch([item for item in plate_entities if item['id'] != 'l4']))
    result = P.rebuild(broken, use_cache=False)
    assert result['features'][0]['status'] == 'error'
    assert 'Open sketch profile' in result['features'][0]['error']
    assert result['sketches'][0]['status'] == 'error'
    assert result['bodies'] == []


test('an open sketch profile produces a clear error, not a guessed solid', open_profile_is_reported)


def self_intersection_is_reported():
    bowtie = {'id': 'bow', 'type': 'POLYLINE', 'closed': True,
              'points': [[0, 0, 0], [10, 10, 0], [0, 10, 0], [10, 0, 0]]}
    result = P.rebuild(part(sketch([bowtie])), use_cache=False)
    assert result['features'][0]['status'] == 'error'
    assert 'Self-intersecting' in result['features'][0]['error']


test('a self-intersecting profile is rejected', self_intersection_is_reported)


def nested_loops_become_holes_and_islands():
    outer = rectangle(0, 0, 100, 100, 'o')
    inner = rectangle(30, 30, 70, 70, 'i')
    island = {'id': 'isle', 'type': 'CIRCLE', 'center': [50, 50, 0], 'radius': 5}
    source = part(sketch(outer + inner + [island]))
    result = P.rebuild(source, use_cache=False)
    assert 'profiles' in result['sketches'][0], result['sketches'][0]
    profiles = result['sketches'][0]['profiles']
    assert len(profiles) == 2, profiles
    assert near(profiles[0]['area'], 10000 - 1600, 1e-6) or profiles[0]['area'] > 8000
    assert len(profiles[0]['holes']) == 1
    near(profiles[1]['area'], math.pi * 25)
    near(result['bodies'][0]['volume'], (10000 - 1600) * 10)
    source['features'].append({'id': 'island', 'type': 'extrude',
                               'params': {'sketch': 'sk1', 'profile': 1, 'vector': [0, 0, 10], 'operation': 'new'}})
    two = P.rebuild(source, use_cache=False)
    assert len(two['bodies']) == 2
    near(two['bodies'][1]['volume'], math.pi * 25 * 10)


test('nested loops become holes and islands become separate profiles', nested_loops_become_holes_and_islands)


def projected_edges_track_the_body():
    edge = next(item for item in first['bodies'][0]['edges']
                if item['type'] == 'LINE' and abs(item['center'][0] - 60) < 1e-6)
    edge_id = edge['id']
    reference = {'kind': 'edge', 'id': edge_id, 'fingerprint': edge['fingerprint'], 'body': 'Plate'}
    source = part(plate_sketch)
    projection = sketch(plate_entities, projected=[reference])
    projection['id'] = 'sk2'
    source['sketches'].append(projection)
    result = P.rebuild(source, use_cache=False)
    assert 'projected' in result['sketches'][1], result['sketches'][1]
    projected = result['sketches'][1]['projected']
    assert len(projected) == 1 and projected[0]['polylines'], projected
    source['parameters'][0]['expression'] = 100
    wide = P.rebuild(source, use_cache=False)
    before = max(point[0] for line in projected[0]['polylines'] for point in line)
    after = max(point[0] for line in wide['sketches'][1]['projected'][0]['polylines'] for point in line)
    assert after > before + 20, (before, after)


test('projected geometry rebinds to the rebuilt body and follows its dimensions', projected_edges_track_the_body)


def sketch_on_planar_face():
    face = next(item for item in first['bodies'][0]['faces'] if abs(item['center'][2] - 10) < 1e-6)
    plane = {'type': 'face', 'body': 'Plate', 'face': {'id': face['id'], 'fingerprint': face['fingerprint']}}
    boss = {'id': 'sk2', 'name': 'Boss', 'plane': plane,
            'entities': [{'id': 'b1', 'type': 'CIRCLE', 'center': [10, 10, 0], 'radius': 2}],
            'constraints': [], 'projected': []}
    source = part(plate_sketch)
    source['sketches'].append(boss)
    source['features'].append({'id': 'boss', 'type': 'extrude',
                               'params': {'sketch': 'sk2', 'profile': 0, 'vector': [0, 0, 5],
                                          'operation': 'join', 'target': 'Plate'}})
    result = P.rebuild(source, use_cache=False)
    assert [item['status'] for item in result['features']] == ['built', 'built'], result['features']
    assert result['sketches'][1]['status'] == 'ok', result['sketches'][1]
    near(result['bodies'][0]['volume'], expected + math.pi * 4 * 5, 1e-4)


test('a sketch can be placed on a persistent planar face of the current body', sketch_on_planar_face)


def plane_variants():
    for kind, expected_normal in (('xz', [0, -1, 0]), ('yz', [1, 0, 0])):
        frame = S.plane_frame({'type': kind})
        near(abs(frame['normal'][0]), abs(expected_normal[0]))
        near(abs(frame['normal'][1]), abs(expected_normal[1]))
        near(abs(frame['normal'][2]), abs(expected_normal[2]))
    work = S.plane_frame({'type': 'workplane', 'origin': [0, 0, 5], 'x': [1, 0, 0], 'y': [0, 1, 0]})
    assert work['origin'] == [0, 0, 5]
    near(work['normal'][2], 1)


test('origin planes and work planes produce bounded orthonormal frames', plane_variants)


def crossing_regions():
    frame = S.plane_frame({'type': 'xy'})
    sk = {'id': 's', 'entities': [
        {'type': 'CIRCLE', 'id': 'a', 'center': [0, 0, 0], 'radius': 5},
        {'type': 'CIRCLE', 'id': 'b', 'center': [6, 0, 0], 'radius': 5}]}
    profiles = S.extract_profiles_regions(sk, frame)
    assert len(profiles) == 3, len(profiles)  # two overlapping circles -> 3 regions
    rect = {'id': 's', 'entities': [
        {'type': 'LINE', 'id': 'a', 'points': [[0, 0, 0], [10, 0, 0]]},
        {'type': 'LINE', 'id': 'b', 'points': [[10, 0, 0], [10, 10, 0]]},
        {'type': 'LINE', 'id': 'c', 'points': [[10, 10, 0], [0, 10, 0]]},
        {'type': 'LINE', 'id': 'd', 'points': [[0, 10, 0], [0, 0, 0]]}]}
    assert len(S.extract_profiles_regions(rect, frame)) == 1
    rect['entities'].append({'type': 'LINE', 'id': 'x', 'points': [[1, 1, 0], [9, 9, 0]], 'construction': True})
    rect['entities'].append({'type': 'LINE', 'id': 'y', 'points': [[1, 9, 0], [9, 1, 0]], 'reference': True})
    assert len(S.extract_profiles_regions(rect, frame)) == 1  # construction + reference ignored


test('crossing lines form regions; construction + reference ignored', crossing_regions)


failed = sum(item['status'] == 'failed' for item in results)
(ROOT / 'tests/results').mkdir(exist_ok=True)
(ROOT / 'tests/results/part-sketch-results.json').write_text(json.dumps(
    {'suite': 'actual OCCT part sketches', 'passed': len(results) - failed,
     'failed': failed, 'tests': results}, indent=2) + '\n')
print(f'Part sketches: {len(results) - failed} passed, {failed} failed')
raise SystemExit(bool(failed))
