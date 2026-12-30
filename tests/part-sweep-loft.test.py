#!/usr/bin/env python3
"""Ported InventCraft sweep/loft ideas on Axion's optional OCP kernel.

Skips with a clear message when CadQuery/OpenCascade is not installed.
"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
OUT = ROOT / 'tests/results'
OUT.mkdir(exist_ok=True)
results = []
REPORT = 'part-sweep-loft-results.json'

def test(name, fn):
    try:
        fn(); results.append({'name': name, 'status': 'passed'}); print('PASS', name, flush=True)
    except Exception as exc:
        traceback.print_exc(); results.append({'name': name, 'status': 'failed', 'error': str(exc)}); print('FAIL', name, exc, flush=True)

def near(a, b, tol=1e-6):
    assert abs(a - b) < tol * max(1, abs(b)), (a, b)

def save(suite):
    failed = sum(item['status'] == 'failed' for item in results)
    passed = sum(item['status'] == 'passed' for item in results)
    (OUT / REPORT).write_text(json.dumps({'suite': suite, 'passed': passed, 'failed': failed, 'tests': results}, indent=2) + '\n')

try:
    import cadquery  # noqa: F401
except ModuleNotFoundError as exc:
    print('SKIP sweep/loft tests: CadQuery/OpenCascade is not installed. ' + str(exc), flush=True)
    results.append({'name': 'sweep/loft kernel tests', 'status': 'skipped', 'error': 'CadQuery is not installed. ' + str(exc)})
    save('sweep/loft skipped')
    sys.exit(0)

import part_model  # noqa: E402

PROFILE = {'id': 'p1', 'name': 'p1', 'plane': {'type': 'xy'},
           'entities': [{'id': 'r', 'type': 'POLYLINE', 'points': [[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]], 'closed': True}],
           'constraints': [], 'projected': []}
SECTION2 = {'id': 'p2', 'name': 'p2', 'plane': {'type': 'workplane', 'origin': [0, 0, 20], 'x': [1, 0, 0], 'y': [0, 1, 0], 'z': [0, 0, 1]},
            'entities': [{'id': 'r', 'type': 'POLYLINE', 'points': [[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]], 'closed': True}],
            'constraints': [], 'projected': []}
PATH = {'id': 'path', 'name': 'path', 'plane': {'type': 'workplane', 'origin': [5, 5, 0], 'x': [0, 0, 1], 'y': [1, 0, 0], 'z': [0, -1, 0]},
        'entities': [{'id': 'p', 'type': 'LINE', 'points': [[5, 5, 0], [5, 5, 30]]}], 'constraints': [], 'projected': []}

def sweep_part(params, sketches):
    return {'version': 1, 'name': 'sweep', 'parameters': [], 'sketches': sketches, 'rollbackIndex': None,
            'features': [{'id': 'f1', 'type': 'sweep', 'name': 'Sweep', 'params': params}]}

def loft_part(params, sketches):
    return {'version': 1, 'name': 'loft', 'parameters': [], 'sketches': sketches, 'rollbackIndex': None,
            'features': [{'id': 'f1', 'type': 'loft', 'name': 'Loft', 'params': params}]}

def sweep_test():
    out = part_model.rebuild(sweep_part({'sketch': 'p1', 'pathSketch': 'path', 'operation': 'new'}, [PROFILE, PATH]), tolerance=0.1, use_cache=False)
    assert out['features'][0]['status'] == 'built', out['features']
    assert len(out['bodies']) == 1
    near(out['bodies'][0]['volume'], 3000.0)

def loft_test():
    out = part_model.rebuild(loft_part({'sketch': 'p1', 'sections': 'p1,p2', 'closed': 'true', 'ruled': 'true', 'operation': 'new'}, [PROFILE, SECTION2]), tolerance=0.1, use_cache=False)
    assert out['features'][0]['status'] == 'built', out['features']
    assert len(out['bodies']) == 1
    near(out['bodies'][0]['volume'], 2000.0)

def invalid_rejected_test():
    out = part_model.rebuild(sweep_part({'sketch': 'p1', 'operation': 'new'}, [PROFILE]), tolerance=0.1, use_cache=False)
    assert out['features'][0]['status'] == 'error', out['features']
    assert len(out['bodies']) == 0
    loft = part_model.rebuild(loft_part({'sketch': 'p1', 'sections': 'p1', 'operation': 'new'}, [PROFILE]), tolerance=0.1, use_cache=False)
    assert loft['features'][0]['status'] == 'error', loft['features']
    assert len(loft['bodies']) == 0

test('sweep makes a valid native solid on a closed profile and path sketch', sweep_test)
test('loft through ordered sketch sections makes a valid native solid', loft_test)
test('invalid sweep/loft requests are rejected before any body is produced', invalid_rejected_test)
save('sweep/loft')
failed = sum(item['status'] == 'failed' for item in results)
print(f"sweep/loft: {len(results) - failed} passed, {failed} failed")
raise SystemExit(failed > 0)
