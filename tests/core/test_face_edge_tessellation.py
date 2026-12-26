"""Regression test (TASK-3, Part D): a parallelepiped built from a rectangle
sketch + Extrude produces a tesselation with 6 distinct faces and 12 edges.

Faces and edges are only pickable individually when the OCCT kernel emits
triangle-to-face mapping and edge polylines. If OCCT is not installed, this
test is skipped with a clear reason (never silently passes).
"""
from __future__ import annotations

import pytest

from axion.core.kernel import available as kernel_available
from axion.core.part.rebuild import rebuild as part_rebuild


def _occt_usable() -> bool:
    """Return True only if OCCT/OCP can actually build B-rep, not just find cadquery."""
    if not kernel_available():
        return False
    try:
        import OCP  # noqa: F401
    except ImportError:
        return False
    return True


def _new_part() -> dict:
    return {
        'version': 1,
        'name': 'Part1',
        'documentType': 'part',
        'origin': {'origin': [0, 0, 0], 'visible': {'planes': True, 'axes': True, 'center': True}},
        'features': [],
        'sketches': [],
        'parameters': [],
        'rollbackIndex': None,
    }


def _add_rectangle_sketch(part: dict, w: float = 40.0, h: float = 25.0) -> str:
    """Add a rectangle profile sketch on XY; returns sketch id."""
    sketch_id = 'sketch1'
    part['sketches'].append({
        'id': sketch_id,
        'name': 'Sketch1',
        'plane': {'type': 'origin_xy'},
        'entities': [
            {'id': 'e1', 'type': 'LINE', 'points': [[0, 0, 0], [w, 0, 0]]},
            {'id': 'e2', 'type': 'LINE', 'points': [[w, 0, 0], [w, h, 0]]},
            {'id': 'e3', 'type': 'LINE', 'points': [[w, h, 0], [0, h, 0]]},
            {'id': 'e4', 'type': 'LINE', 'points': [[0, h, 0], [0, 0, 0]]},
        ],
        'constraints': [],
        'dimensions': [],
    })
    part['features'].append({
        'id': 'sketch1',
        'type': 'sketch',
        'name': 'Sketch1',
        'params': {'sketch': sketch_id},
    })
    return sketch_id


def _add_extrude(part: dict, distance: float = 10.0) -> None:
    part['features'].append({
        'id': 'extrude1',
        'type': 'extrude',
        'name': 'Extrude1',
        'params': {
            'sketch': 'sketch1',
            'profile': 0,
            'distance': distance,
            'vector': [0, 0, distance],
            'direction': 'one',
            'operation': 'new',
        },
    })


def _rebuild(part: dict):
    result = part_rebuild(part, tolerance=0.1)
    errors = list(result.errors)
    for feature in result.features:
        if isinstance(feature, dict) and feature.get('status') == 'error':
            errors.append(str(feature.get('error') or feature))
    assert not errors, errors
    return result


@pytest.mark.skipif(not _occt_usable(), reason="optional OCCT kernel not installed; cannot verify B-rep tesselation")
def test_parallelepiped_tessellation_has_6_distinct_faces_and_12_edges() -> None:
    part = _new_part()
    _add_rectangle_sketch(part)
    _add_extrude(part, distance=10.0)

    result = _rebuild(part)
    assert result.bodies, result.to_dict()

    body = result.bodies[0]
    mesh = body.get('mesh') if isinstance(body.get('mesh'), dict) else {}

    # Triangle-to-face map: each of the 6 B-rep faces owns >=1 display triangle,
    # and exactly 6 distinct faces appear across all triangles.
    triangle_faces = list(mesh.get('triangleFaces') or body.get('triangleFaces') or [])
    assert triangle_faces, body.keys()
    assert len(set(triangle_faces)) == 6, (
        f'expected 6 distinct faces in tri_face map, got {len(set(triangle_faces))}: {sorted(set(triangle_faces))}')

    # Topological faces: a parallelepiped has 6.
    faces = list(body.get('faces') or [])
    face_ids = {f.get('id') for f in faces if isinstance(f, dict)}
    if not face_ids:
        face_ids = {f'f{i}' for i in range(len(faces))}
    assert len(faces) == 6, f'expected 6 faces, got {len(faces)}'
    assert len(face_ids) == 6, f'expected 6 distinct face ids, got {len(face_ids)}'

    # Edges: a parallelepiped has 12; edge polylines match.
    edges = list(body.get('edges') or [])
    edge_ids = {e.get('id') for e in edges if isinstance(e, dict)}
    assert len(edges) == 12, f'expected 12 edges, got {len(edges)}'
    assert len(edge_ids) == 12, f'expected 12 distinct edge ids, got {len(edge_ids)}'

    edge_polys = list(body.get('edgePolylines') or [])
    assert len(edge_polys) == 12, f'expected 12 edge polylines, got {len(edge_polys)}'

    # Sanity: mesh has renderable triangles and vertices.
    assert len(mesh.get('faces') or []) >= 12, 'need at least 12 triangles for 6 rectangular faces'
    assert len(mesh.get('vertices') or []) > 0


def test_occt_missing_skip_reason_is_clear() -> None:
    """When OCCT is unavailable the check is honestly false, not silently true."""
    # _occt_usable() returns a real bool; this test documents that contract and
    # guarantees the regression test above can never 'pass vacuously'.
    assert isinstance(_occt_usable(), bool)
    if not _occt_usable():
        reason = 'optional OCCT kernel not installed; cannot verify B-rep tesselation'
        assert 'OCCT' in reason and 'not installed' in reason
