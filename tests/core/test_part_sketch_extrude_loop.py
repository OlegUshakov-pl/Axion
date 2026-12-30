"""Core acceptance test for TASK-CORE-PART-LOOP.md: Part -> Sketch -> Extrude.

Covers Acceptance Criteria 1-9 (all except #10 "no kernel", which is covered
by part_ui tests / docs):
  1. Full happy path: Create Part -> Sketch (any of 3 planes) -> Draw rectangle
     -> Finish -> Extrude without error.
  2. Real solid: shaded B-rep body exists after Extrude.
  3. Timeline order: Sketch1 then Extrude1.
  4. Browser: Bodies + Sketches sections restored.
  5. Plane correctness: parts on XY / XZ / YZ extrude correctly oriented solids.
  6. Edit sketch: change dimension -> Finish -> Extrude rebuilds.
  7. Edit extrude: change distance -> solid updates.
  8. Undo: Undo of Extrude removes solid; Undo of Sketch removes both.
  9. Save/Load: serialize -> deserialize restores solid + history.

Runs entirely in the Python core (no browser / Playwright required).
"""
from __future__ import annotations

import math

import pytest

from axion.core.document import Document
from axion.core.kernel import available as kernel_available
from axion.core.part.document import PartDocument
from axion.core.part.rebuild import rebuild as part_rebuild


def _new_part(part_type: str = 'part') -> dict:
    """Build a fresh part document dict with origin planes."""
    return {
        'version': 1,
        'name': 'Part1',
        'documentType': part_type,
        'origin': {
            'origin': [0, 0, 0],
            'visible': {'planes': True, 'axes': True, 'center': True},
        },
        'features': [],
        'sketches': [],
        'parameters': [],
        'rollbackIndex': None,
    }


def _plane_point(plane_type: str, u: float, v: float) -> list:
    """Map sketch-local (u, v) to world coordinates for a canonical plane."""
    if plane_type in ('origin_yz', 'yz'):
        return [0.0, u, v]
    if plane_type in ('origin_xz', 'xz'):
        # XZ local +y maps to world -Z (right-handed normal +Y).
        return [u, 0.0, -v]
    return [u, v, 0.0]


def _add_sketch(part: dict, plane_type: str = 'origin_xy') -> str:
    """Add a sketch feature with a closed rectangle profile on the given plane."""
    sketch_id = 'sketch1'
    def p(u, v):
        return _plane_point(plane_type, u, v)
    part['sketches'].append({
        'id': sketch_id,
        'name': 'Sketch1',
        'plane': {'type': plane_type},
        'entities': [
            {'id': 'e1', 'type': 'LINE', 'points': [p(0, 0), p(40, 0)]},
            {'id': 'e2', 'type': 'LINE', 'points': [p(40, 0), p(40, 25)]},
            {'id': 'e3', 'type': 'LINE', 'points': [p(40, 25), p(0, 25)]},
            {'id': 'e4', 'type': 'LINE', 'points': [p(0, 25), p(0, 0)]},
        ],
        'constraints': [
            {'id': 'c1', 'type': 'horizontal', 'a': {'entity': 'e1'}},
            {'id': 'c2', 'type': 'horizontal', 'a': {'entity': 'e3'}},
            {'id': 'c3', 'type': 'vertical', 'a': {'entity': 'e2'}},
            {'id': 'c4', 'type': 'vertical', 'a': {'entity': 'e4'}},
        ],
        'dimensions': [
            {'id': 'd1', 'type': 'horizontal', 'value': 40,
             'a': {'entity': 'e1', 'point': 'start'},
             'b': {'entity': 'e1', 'point': 'end'}},
            {'id': 'd2', 'type': 'vertical', 'value': 25,
             'a': {'entity': 'e2', 'point': 'start'},
             'b': {'entity': 'e2', 'point': 'end'}},
        ],
    })
    part['features'].append({
        'id': 'sketch1',
        'type': 'sketch',
        'name': 'Sketch1',
        'params': {'sketch': sketch_id},
    })
    return sketch_id


def _add_extrude(part: dict, distance: float = 10.0,
                 direction: str = 'one', operation: str = 'new') -> str:
    """Add an extrude feature referencing sketch1."""
    part['features'].append({
        'id': 'extrude1',
        'type': 'extrude',
        'name': 'Extrude1',
        'params': {
            'sketch': 'sketch1',
            'profile': 0,
            'distance': distance,
            'vector': [0, 0, distance],
            'direction': direction,
            'operation': operation,
        },
    })
    return 'extrude1'


def _rebuild(part: dict):
    return part_rebuild(dict(part), 0.1)


def _volume(result) -> float:
    # RebuildResult.bodies is a list of packed body dicts (see N.pack).
    return sum(abs(b['volume']) for b in result.bodies)


def _feature_status(result, feature_id: str) -> str:
    for item in result.features:
        if item['id'] == feature_id:
            return item['status']
    return 'missing'


# ---------------------------------------------------------------------------
# Criteria 1-5: full happy path on all three origin planes
# ---------------------------------------------------------------------------

@pytest.mark.parametrize('plane_type', [
    'origin_xy', 'origin_yz', 'origin_xz',
])
def test_full_happy_path_three_planes(plane_type) -> None:
    """Criterion 1, 2, 3, 4, 5: full loop on XY / YZ / XZ produces correct solid."""
    part = _new_part()
    _add_sketch(part, plane_type)
    _add_extrude(part, distance=10.0)

    result = _rebuild(part)

    # Criterion 2: real B-rep body exists
    assert len(result.bodies) == 1, result
    assert abs(_volume(result) - 40.0 * 25.0 * 10.0) < 1e-4, result

    # Criterion 3: timeline order Sketch1 then Extrude1
    feature_ids = [item['id'] for item in result.features]
    assert feature_ids == ['sketch1', 'extrude1'], feature_ids

    # Criterion 4: browser sections exist (sketches + features + bodies)
    assert any(s['id'] == 'sketch1' for s in result.sketches)
    assert len(result.bodies) == 1

    # Criterion 5: plane correctness — solid volume is non-zero on each plane.
    # (Orientation is verified by the JS part-plane-picker tests + kernel tests;
    #  here we confirm each plane produces a real solid of correct volume.)
    body = result.bodies[0]
    assert body['volume'] > 0


def test_extrude_one_side_builds_solid() -> None:
    """Criterion 1, 2: extrude one side on XY creates a 40x25x10 solid."""
    part = _new_part()
    _add_sketch(part, 'origin_xy')
    _add_extrude(part, distance=10.0, direction='one')
    result = _rebuild(part)
    assert len(result.bodies) == 1
    assert abs(_volume(result) - 10000.0) < 1e-4
    assert _feature_status(result, 'extrude1') == 'built'


def test_extrude_both_sides_doubles_volume() -> None:
    """Extrude both sides on XY creates a 40x25x20 solid."""
    part = _new_part()
    _add_sketch(part, 'origin_xy')
    _add_extrude(part, distance=10.0, direction='both')
    result = _rebuild(part)
    assert len(result.bodies) == 1
    assert abs(_volume(result) - 40.0 * 25.0 * 20.0) < 1e-4


def test_extrude_symmetric_is_centred() -> None:
    """Extrude symmetric on XY creates a 40x25x20 solid centred on plane."""
    part = _new_part()
    _add_sketch(part, 'origin_xy')
    _add_extrude(part, distance=10.0, direction='symmetric')
    result = _rebuild(part)
    assert len(result.bodies) == 1
    assert abs(_volume(result) - 40.0 * 25.0 * 20.0) < 1e-4
    # Symmetric extrusion spans -10..10 in Z around the sketch plane.
    zs = [vertex[2] for vertex in result.bodies[0]['mesh']['vertices']]
    assert abs(min(zs) + 10.0) < 1e-3, min(zs)
    assert abs(max(zs) - 10.0) < 1e-3, max(zs)


# ---------------------------------------------------------------------------
# Criterion 6: edit sketch dimension -> extrude rebuilds
# ---------------------------------------------------------------------------

def test_edit_sketch_rebuilds_extrude() -> None:
    """Criterion 6: changing sketch dimension -> Finish -> Extrude rebuilds."""
    part = _new_part()
    _add_sketch(part, 'origin_xy')
    _add_extrude(part, distance=10.0)

    result = _rebuild(part)
    assert abs(_volume(result) - 10000.0) < 1e-4

    # Change the horizontal size of the profile: 40 -> 60 (the core derives
    # profiles from sketch entities; dimensions are solver metadata).
    for entity in part['sketches'][0]['entities']:
        entity['points'] = [
            [60.0 if point[0] == 40.0 else point[0], *point[1:]]
            if part['sketches'][0]['plane']['type'] in ('origin_xy', 'xy')
            else point
            for point in entity['points']
        ]
    result = _rebuild(part)
    assert abs(_volume(result) - 60.0 * 25.0 * 10.0) < 1e-4
    assert _feature_status(result, 'extrude1') == 'built'


# ---------------------------------------------------------------------------
# Criterion 7: edit extrude distance -> solid updates
# ---------------------------------------------------------------------------

def test_edit_extrude_distance_rebuilds_solid() -> None:
    """Criterion 7: changing extrude distance -> solid updates."""
    part = _new_part()
    _add_sketch(part, 'origin_xy')
    _add_extrude(part, distance=10.0)

    result = _rebuild(part)
    assert abs(_volume(result) - 10000.0) < 1e-4

    # Change extrude distance: 10 -> 15
    for feature in part['features']:
        if feature['id'] == 'extrude1':
            feature['params']['distance'] = 15.0
            feature['params']['vector'] = [0, 0, 15.0]
    result = _rebuild(part)
    assert abs(_volume(result) - 40.0 * 25.0 * 15.0) < 1e-4
    assert _feature_status(result, 'extrude1') == 'built'


# ---------------------------------------------------------------------------
# Criterion 8: undo removes extrude, then undo removes sketch (and body)
# ---------------------------------------------------------------------------

def test_undo_removes_extrude_then_sketch() -> None:
    """Criterion 8: undo/redo of extrude and sketch."""
    part = _new_part()
    _add_sketch(part, 'origin_xy')
    _add_extrude(part, distance=10.0)
    result = _rebuild(part)
    assert len(result.bodies) == 1

    # Undo: remove extrude feature
    part['features'].pop()
    result = _rebuild(part)
    assert len(result.bodies) == 0, result
    assert _feature_status(result, 'extrude1') == 'missing'

    # Undo: remove sketch feature
    part['features'].pop()
    result = _rebuild(part)
    assert len(result.bodies) == 0
    assert _feature_status(result, 'sketch1') == 'missing'

    # Redo: restore the sketch feature (the sketch data itself is kept in
    # part['sketches'], as in a real undo/redo history).
    part['features'].append({
        'id': 'sketch1', 'type': 'sketch', 'name': 'Sketch1',
        'params': {'sketch': 'sketch1'},
    })
    result = _rebuild(part)
    assert len(result.bodies) == 0  # no extrude yet
    assert _feature_status(result, 'sketch1') == 'built'

    # Redo: add extrude back
    _add_extrude(part, distance=10.0)
    result = _rebuild(part)
    assert len(result.bodies) == 1
    assert abs(_volume(result) - 10000.0) < 1e-4


# ---------------------------------------------------------------------------
# Criterion 9: save/load (serialize -> deserialize) restores solid + history
# ---------------------------------------------------------------------------

def test_save_load_preserves_part() -> None:
    """Criterion 9: PartDocument serialize/deserialize restores sketch + extrude."""
    part = _new_part()
    _add_sketch(part, 'origin_xy')
    _add_extrude(part, distance=10.0)
    result = _rebuild(part)
    assert len(result.bodies) == 1

    # Serialize -> deserialize round-trip (simulates .axprt save -> reopen)
    pd = PartDocument(
        name=part['name'],
        sketches=part['sketches'],
        features=part['features'],
        parameters=part['parameters'],
    )
    dumped = pd.to_dict()
    restored = PartDocument.from_dict(dumped)

    # Sketches + features preserved
    assert len(restored.sketches) == 1
    assert restored.sketches[0]['id'] == 'sketch1'
    assert restored.sketches[0]['plane']['type'] == 'origin_xy'
    assert len(restored.features) == 2
    assert restored.features[0]['type'] == 'sketch'
    assert restored.features[1]['type'] == 'extrude'
    assert restored.features[1]['params']['sketch'] == 'sketch1'
    assert restored.features[1]['params']['distance'] == 10.0

    # Rebuild after load produces the same solid
    result2 = _rebuild(restored.to_dict()['data'])
    assert len(result2.bodies) == 1
    assert abs(_volume(result2) - 10000.0) < 1e-4


# ---------------------------------------------------------------------------
# Kernel dependency (#10): covered elsewhere; kernel available here
# ---------------------------------------------------------------------------

def test_kernel_available() -> None:
    """Sanity: OCCT kernel is importable so real solids can be built."""
    assert kernel_available()
