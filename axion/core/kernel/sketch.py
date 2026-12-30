#!/usr/bin/env python3
"""Part sketches: planes, planar profile extraction and projected reference geometry.

Solver math stays in the browser (src/constraints.js). This module only reads the
saved sketch entities, joins them into closed loops and turns them into exact
OpenCascade wire definitions for part_model.py.
"""
from __future__ import annotations

import math

import axion.core.kernel.geometry as N

MAX_SKETCHES = 32
MAX_ENTITIES = 256
MAX_CONSTRAINTS = 256
MAX_PROJECTED = 64
TOLERANCE = 1e-5
DIMENSION_TYPES = frozenset(('distance', 'distance-x', 'distance-y', 'radius', 'diameter', 'angle'))
ORIGIN_PLANES = {
    # Canonical TASK-3 types (documented once, used everywhere).
    'origin_xy': ([0, 0, 0], [1, 0, 0], [0, 1, 0]),
    'origin_yz': ([0, 0, 0], [0, 1, 0], [0, 0, 1]),
    'origin_xz': ([0, 0, 0], [1, 0, 0], [0, 0, -1]),
    # Legacy aliases still persisted in older .kcad / .axprt files.
    'xy': ([0, 0, 0], [1, 0, 0], [0, 1, 0]),
    # XZ origin plane: x=+X, local y=-Z so right-handed normal is +Y (TASK-3).
    'xz': ([0, 0, 0], [1, 0, 0], [0, 0, -1]),
    'yz': ([0, 0, 0], [0, 1, 0], [0, 0, 1]),
}


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=False))


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def norm(value, label):
    import cadquery as cq
    values = N.vector(list(value), label)
    length = math.sqrt(dot(values, values))
    if length < 1e-12:
        raise ValueError(label + ' must be nonzero.')
    return cq.Vector(*[v / length for v in values])


def plane_frame(plane, state=None):
    """Return {origin,x,y,normal} for an origin plane, work plane or planar face."""
    import cadquery as cq
    if not isinstance(plane, dict):
        raise ValueError('Invalid sketch plane.')
    kind = plane.get('type', 'xy')
    if kind in ORIGIN_PLANES:
        origin, x, y = ORIGIN_PLANES[kind]
    elif kind in ('workplane', 'explicit'):
        origin = N.vector(plane.get('origin', [0, 0, 0]), 'plane origin')
        x = norm(plane.get('x', [1, 0, 0]), 'plane x axis').toTuple()
        raw_y = N.vector(plane.get('y', [0, 1, 0]), 'plane y axis')
        y = norm(cross(cross(x, raw_y), x), 'plane y axis').toTuple()
    elif kind == 'face':
        from axion.core.kernel.model import body_index, resolve_refs
        if not state or not state['bodies']:
            raise ValueError('A sketch on a face requires an existing body.')
        reference = plane.get('face') if isinstance(plane.get('face'), dict) else plane
        index = body_index(state['bodies'], reference.get('body'))
        body = state['bodies'][index if index is not None else len(state['bodies']) - 1]
        picked = resolve_refs(body['shape'].Faces(), [reference], body['faceIds'], body['faceFps'], 'face')
        face = body['shape'].Faces()[picked[0]]
        origin = face.Center().toTuple()
        face_normal = face.normalAt()
        edges = face.Edges()
        if not edges:
            raise ValueError('The referenced face has no boundary edge to orient the sketch.')
        tangent = edges[0].tangentAt(0)
        x = norm((tangent.x, tangent.y, tangent.z), 'face sketch x axis').toTuple()
        projected = [x[i] - face_normal.dot(cq.Vector(*x)) * (face_normal.toTuple()[i]) for i in range(3)]
        x = norm(projected, 'face sketch x axis').toTuple()
        y = cross((face_normal.x, face_normal.y, face_normal.z), x)
        y = norm(y, 'face sketch y axis').toTuple()
    else:
        raise ValueError('Unsupported sketch plane: ' + str(kind))
    x, y = norm(x, 'plane x axis').toTuple(), norm(y, 'plane y axis').toTuple()
    if abs(dot(x, y)) > 1e-7:
        raise ValueError('Sketch plane axes must be perpendicular.')
    return {'origin': list(origin), 'x': list(x), 'y': list(y), 'normal': cross(x, y)}


def to_local(point, frame):
    values = N.vector(list(point), 'sketch point')
    offset = [values[i] - frame['origin'][i] for i in range(3)]
    return [dot(offset, frame['x']), dot(offset, frame['y']), 0.0]


def to_world(point, frame):
    return [frame['origin'][i] + frame['x'][i] * point[0] + frame['y'][i] * point[1] for i in range(3)]


def local_direction(vector, frame):
    values = N.vector(vector, 'sketch axis')
    return [dot(values, frame['x']), dot(values, frame['y'])]


def normalize_angle(value):
    while value <= -math.pi:
        value += 2 * math.pi
    while value > math.pi:
        value -= 2 * math.pi
    return value


def entity_segments(entity, frame):
    """Flatten a saved sketch entity into 2D segments (circle is its own loop)."""
    kind = str(entity.get('type', '')).upper()
    identifier = str(entity.get('id', 'sketch entity'))
    # TASK-3: construction geometry never contributes to profiles.
    if entity.get('construction') or entity.get('reference'):
        return []
    if kind == 'POINT':
        return []
    if kind == 'CIRCLE':
        center = to_local(entity.get('center'), frame)
        radius = N.positive(entity.get('radius'), 'circle radius')
        return [{'kind': 'circle', 'center': center[:2], 'radius': radius, 'entity': identifier}]
    if kind in ('LINE', 'POLYLINE'):
        points = entity.get('points')
        if not isinstance(points, list) or len(points) < 2 or len(points) > MAX_ENTITIES:
            raise ValueError(identifier + ': a line needs two points.')
        local = [to_local(point, frame)[:2] for point in points]
        bulges = entity.get('bulges', [])
        if not isinstance(bulges, list) or len(bulges) > len(points):
            raise ValueError(identifier + ': invalid bulges.')
        count = len(local) if entity.get('closed') else len(local) - 1
        segments = []
        for index in range(count):
            a, b = local[index], local[(index + 1) % len(local)]
            if math.dist(a, b) < 1e-9:
                raise ValueError(identifier + ': zero-length segment.')
            bulge = N.num(bulges[index], 'bulge', -1e5, 1e5) if index < len(bulges) else 0.0
            segments.append({'kind': 'segment', 'a': a, 'b': b, 'bulge': bulge, 'entity': identifier})
        return segments
    if kind == 'ARC':
        center = to_local(entity.get('center'), frame)[:2]
        radius = N.positive(entity.get('radius'), 'arc radius')
        axis_x = local_direction(entity.get('axisX', [1, 0, 0]), frame)
        axis_y = local_direction(entity.get('axisY', [0, 1, 0]), frame)
        if math.hypot(*axis_x) < 1e-9 or math.hypot(*axis_y) < 1e-9:
            raise ValueError(identifier + ': arc axes must lie in the sketch plane.')
        scale_x = math.hypot(*axis_x)
        ux, uy = axis_x[0] / scale_x, axis_x[1] / scale_x
        start = N.num(entity.get('startAngle', 0), 'arc start angle', -1e7, 1e7)
        end = N.num(entity.get('endAngle', math.pi), 'arc end angle', -1e7, 1e7)
        sweep = normalize_angle(end - start)
        if abs(sweep) < 1e-9:
            raise ValueError(identifier + ': arc has zero sweep.')
        if abs(abs(sweep) - 2 * math.pi) < 1e-9:
            return [{'kind': 'circle', 'center': center, 'radius': radius, 'entity': identifier}]
        def point_at(angle):
            return [center[0] + radius * (ux * math.cos(angle) - uy * math.sin(angle)),
                                          center[1] + radius * (uy * math.cos(angle) + ux * math.sin(angle))]
        return [{'kind': 'segment', 'a': point_at(start), 'b': point_at(end),
                 'bulge': -math.tan(sweep / 4), 'entity': identifier}]
    raise ValueError(identifier + ': unsupported sketch entity ' + kind)


def key(point, quantum=TOLERANCE):
    return (round(point[0] / quantum), round(point[1] / quantum))


def segment_midpoint(segment):
    a, b = segment['a'], segment['b']
    dx, dy = b[0] - a[0], b[1] - a[1]
    bulge = segment['bulge']
    return [(a[0] + b[0]) / 2 + bulge * dy / 2, (a[1] + b[1]) / 2 - bulge * dx / 2]


def orientation(a, b, c):
    value = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return 0 if abs(value) < 1e-10 else 1 if value > 0 else -1


def segments_intersect(first, second):
    a, b = first['a'], first['b']
    c, d = second['a'], second['b']
    o1, o2, o3, o4 = orientation(a, b, c), orientation(a, b, d), orientation(c, d, a), orientation(c, d, b)
    return o1 != o2 and o3 != o4


def point_in_loop(point, loop):
    if loop['kind'] == 'circle':
        return math.dist(point, loop['center']) < loop['radius']
    inside = False
    polygon = loop['points']
    x, y = point
    for index in range(len(polygon)):
        a, b = polygon[index], polygon[(index + 1) % len(polygon)]
        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
            inside = not inside
    return inside


def wire_definition(loop, frame):
    if loop['kind'] == 'circle':
        return {'type': 'circle', 'center': to_world(loop['center'] + [0], frame),
                'radius': loop['radius'], 'normal': frame['normal'], 'xdir': frame['x']}
    return {'type': 'polyline', 'points': [to_world(point, frame) for point in loop['points']],
            'bulges': list(loop['bulges']), 'normal': frame['normal']}


def extract_profiles(sketch, frame):
    """Join sketch segments into closed loops, classify nesting and reject bad profiles."""
    segments = []
    for entity in sketch.get('entities', []):
        segments.extend(entity_segments(entity, frame))
    if not segments:
        raise ValueError('The sketch has no profile geometry.')
    loops = []
    used = set()
    circles = [segment for segment in segments if segment['kind'] == 'circle']
    lines = [segment for segment in segments if segment['kind'] == 'segment']
    for circle in circles:
        center, radius = circle['center'], circle['radius']
        loops.append({'kind': 'circle', 'center': center, 'radius': radius,
                      'points': [[center[0] + radius, center[1]], [center[0], center[1] + radius],
                                 [center[0] - radius, center[1]], [center[0], center[1] - radius]],
                      'bulges': [], 'entity': circle['entity']})
    adjacency = {}
    for index, segment in enumerate(lines):
        adjacency.setdefault(key(segment['a']), []).append((index, 'a'))
        adjacency.setdefault(key(segment['b']), []).append((index, 'b'))

    def connections_near(point):
        center = key(point)
        found = []
        for delta_x in (-1, 0, 1):
            for delta_y in (-1, 0, 1):
                found.extend(adjacency.get((center[0] + delta_x, center[1] + delta_y), []))
        return [(index, side) for index, side in found if math.dist(point, lines[index][side]) <= 1e-4]

    for segment in lines:
        for side in ('a', 'b'):
            if len({other for other, _ in connections_near(segment[side])}) > 2:
                raise ValueError('Open or branching sketch profile at ' + str([round(v, 4) for v in segment[side]]) + '.')
    for start_index in range(len(lines)):
        if start_index in used:
            continue
        chain = [lines[start_index]]
        used.add(start_index)
        start, end = lines[start_index]['a'], lines[start_index]['b']
        guard = 0
        while guard <= len(lines):
            guard += 1
            if math.dist(start, end) <= 1e-4:
                break
            choices = [(index, side) for index, side in connections_near(end)
                       if index not in used and not (index == start_index and side == 'a')]
            if not choices:
                break
            if len(choices) > 1:
                raise ValueError('Sketch profile branches at a shared vertex.')
            index, side = choices[0]
            segment = lines[index]
            next_end = segment['a'] if side == 'b' else segment['b']
            chain.append(segment if side == 'a' else {'kind': 'segment', 'a': segment['b'], 'b': segment['a'],
                                                      'bulge': -segment['bulge'], 'entity': segment['entity']})
            used.add(index)
            end = next_end
        if math.dist(start, end) > 1e-4:
            raise ValueError('Open sketch profile ending at ' + str([round(v, 4) for v in end]) + '.')
        points = [chain[0]['a']] + [segment['a'] for segment in chain[1:]] + [chain[0]['a']]
        bulges = [segment['bulge'] for segment in chain]
        sampled = []
        for segment in chain:
            sampled.append(segment['a'])
            if abs(segment['bulge']) > 1e-12:
                sampled.append(segment_midpoint(segment))
        loops.append({'kind': 'polygon', 'points': points, 'bulges': bulges,
                      'entity': chain[0]['entity']})
    for loop in loops:
        if loop['kind'] == 'circle':
            continue
        segments_to_check = [{'a': loop['points'][i], 'b': loop['points'][i + 1],
                              'bulge': loop['bulges'][i]} for i in range(len(loop['bulges']))]
        for first in range(len(segments_to_check)):
            for second in range(first + 2, len(segments_to_check)):
                if first == 0 and second == len(segments_to_check) - 1:
                    continue
                if segments_intersect(segments_to_check[first], segments_to_check[second]):
                    raise ValueError('Self-intersecting sketch profile in ' + loop['entity'] + '.')
    for loop in loops:
        if loop['kind'] == 'circle':
            loop['area'] = math.pi * loop['radius'] ** 2
            loop['testPoint'] = list(loop['center'])
        else:
            signed = sum(loop['points'][i][0] * loop['points'][i + 1][1] -
                         loop['points'][i + 1][0] * loop['points'][i][1]
                         for i in range(len(loop['points']) - 1)) / 2
            loop['area'] = abs(signed)
            loop['orientation'] = 1 if signed > 0 else -1
            loop['testPoint'] = [sum(p[0] for p in loop['points'][:-1]) / (len(loop['points']) - 1),
                                 sum(p[1] for p in loop['points'][:-1]) / (len(loop['points']) - 1)]
    for loop in loops:
        parents = [other for other in loops if other is not loop and other['area'] > loop['area'] * 1.000001
                   and point_in_loop(loop['testPoint'], other)]
        loop['parent'] = min(parents, key=lambda item: item['area']) if parents else None
    for loop in loops:
        loop['depth'] = 0
        parent = loop['parent']
        while parent is not None:
            loop['depth'] += 1
            parent = parent['parent']
    profiles = []
    for loop in loops:
        if loop['depth'] % 2:
            continue
        holes = [child for child in loops if child['parent'] is loop and child['depth'] % 2]
        profiles.append({'outer': wire_definition(loop, frame),
                         'holes': [wire_definition(child, frame) for child in holes],
                         'area': loop['area'] - sum(child['area'] for child in holes),
                         'entities': [loop['entity']] + [child['entity'] for child in holes]})
    profiles.sort(key=lambda item: (-item['area'], canonical_geometry(item['outer'])))
    return profiles


# Adapted from Artis-98/inventcraft (MIT) — kernel.sketch_regions_faces:
# real planar decomposition; crossing lines, nested loops, construction skipped.
def _region_edges(sketch, frame):
    """Build OCCT edges from sketch entities on the plane (construction/reference skipped)."""
    import cadquery as cq
    edges = []
    all_local = []
    for entity in sketch.get('entities', []):
        if entity.get('construction') or entity.get('reference'):
            continue
        for seg in entity_segments(entity, frame):
            if seg['kind'] == 'circle':
                center = to_world(seg['center'] + [0], frame)
                edges.append(cq.Edge.makeCircle(seg['radius'], cq.Vector(*center), cq.Vector(*frame['normal'])))
                cc = seg['center']; rr = seg['radius']
                all_local += [[cc[0] - rr, cc[1] - rr], [cc[0] + rr, cc[1] - rr], [cc[0] - rr, cc[1] + rr], [cc[0] + rr, cc[1] + rr]]
                continue
            a_w = to_world(seg['a'], frame); b_w = to_world(seg['b'], frame)
            all_local.append(seg['a']); all_local.append(seg['b'])
            if abs(seg.get('bulge', 0)) > 1e-12:
                mid = segment_midpoint(seg); m_w = to_world(mid, frame)
                edges.append(cq.Edge.makeThreePointArc(cq.Vector(*a_w), cq.Vector(*m_w), cq.Vector(*b_w)))
            else:
                edges.append(cq.Edge.makeLine(cq.Vector(*a_w), cq.Vector(*b_w)))
    return edges, all_local


def _split_at_intersections(edges):
    """Cut every edge where another crosses it (BOPAlgo_Builder)."""
    if len(edges) < 2:
        return list(edges)
    try:
        from OCP.BOPAlgo import BOPAlgo_Builder
        builder = BOPAlgo_Builder()
        for edge in edges:
            builder.AddArgument(edge.wrapped if hasattr(edge, 'wrapped') else edge)
        builder.SetFuzzyValue(1e-7)
        builder.Perform()
        if builder.HasErrors():
            return list(edges)
        result = builder.Shape()
        from OCP.TopAbs import TopAbs_EDGE
        from OCP.TopExp import TopExp
        from OCP.TopTools import TopTools_IndexedMapOfShape
        m = TopTools_IndexedMapOfShape(); TopExp.MapShapes_s(result, TopAbs_EDGE, m)
        out = [m.FindKey(i) for i in range(1, m.Extent() + 1)]
        return out or list(edges)
    except Exception:
        return list(edges)


def _wire_to_definition(wire, frame):
    """Convert an OCCT wire to a bounded Axion wire definition."""
    import cadquery as cq
    w = cq.Wire(wire.wrapped) if hasattr(wire, 'wrapped') else wire
    try:
        pts = [list(p.toTuple()) for p in w.sample(64)[0]]
    except Exception:
        pts = [list(v.toTuple()) for v in w.Vertices()]
    local = [to_local(p, frame)[:2] for p in pts]
    if len(local) > 1 and local[0] != local[-1]:
        local = local + [local[0]]
    normal = list(frame['normal'])
    return {'type': 'polyline', 'points': [to_world(p, frame) for p in local], 'bulges': [], 'normal': normal, 'closed': True}


def extract_profiles_regions(sketch, frame):
    """Planar decomposition; returns profiles for regions between crossing lines.

    Construction + reference-only entities ignored. Nested holes via inner wires.
    """
    import cadquery as cq
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Splitter
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp
    from OCP.TopTools import TopTools_IndexedMapOfShape, TopTools_ListOfShape
    edges, pts = _region_edges(sketch, frame)
    if not edges:
        raise ValueError('The sketch has no profile geometry.')
    curves = _split_at_intersections(edges)
    # host sheet
    if pts:
        us = [p[0] for p in pts]; vs = [p[1] for p in pts]
        umin, umax, vmin, vmax = min(us), max(us), min(vs), max(vs)
    else:
        umin = vmin = -1.0; umax = vmax = 1.0
    margin = 1.6; du = max(umax - umin, 1.0) * margin; dv = max(vmax - vmin, 1.0) * margin
    cu = (umin + umax) / 2.0; cv = (vmin + vmax) / 2.0
    corners = [(cu - du, cv - dv), (cu + du, cv - dv), (cu + du, cv + dv), (cu - du, cv + dv)]
    host_pts = [cq.Vector(*to_world([u, v], frame)) for u, v in corners] + [cq.Vector(*to_world(list(corners[0]), frame))]
    host = cq.Face.makeFromWires(cq.Wire.assembleEdges([cq.Edge.makeLine(host_pts[i], host_pts[i + 1]) for i in range(4)]))
    arguments = TopTools_ListOfShape(); arguments.Append(host.wrapped)
    tools = TopTools_ListOfShape()
    for edge in curves:
        tools.Append(edge.wrapped if hasattr(edge, 'wrapped') else edge)
    splitter = BRepAlgoAPI_Splitter(); splitter.SetArguments(arguments); splitter.SetTools(tools); splitter.SetFuzzyValue(1e-7); splitter.Build()
    if not splitter.IsDone():
        raise ValueError('Could not form regions from sketch.')
    fm = TopTools_IndexedMapOfShape(); TopExp.MapShapes_s(splitter.Shape(), TopAbs_FACE, fm)
    # border test params
    def to_local2(p):
        off = [p[i] - frame['origin'][i] for i in range(3)]; return [dot(off, frame['x']), dot(off, frame['y'])]
    profiles = []
    faces = [fm.FindKey(i) for i in range(1, fm.Extent() + 1)]
    for face in faces:
        cf = cq.Face(face)
        try:
            area = cf.Area()
        except Exception:
            continue
        if area < 1e-9:
            continue
        # drop border-touching leftover
        border = False
        for v in cf.Vertices():
            u, vv = to_local2(list(v.toTuple()))
            if abs(abs(u - cu) - du) < 1e-6 or abs(abs(vv - cv) - dv) < 1e-6:
                border = True; break
        if border:
            continue
        wires = cf.Wires()
        outer = _wire_to_definition(wires[0], frame) if wires else None
        holes = [_wire_to_definition(w, frame) for w in wires[1:]]
        if outer is None:
            continue
        profiles.append({'outer': outer, 'holes': holes, 'area': area, 'entities': []})
    profiles.sort(key=lambda item: (-item['area'], canonical_geometry(item['outer'])))
    if not profiles:
        raise ValueError('No enclosed regions in sketch.')
    return profiles


def canonical_geometry(value):
    import json
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def find_sketch(sketches, identifier):
    if not isinstance(identifier, str):
        raise ValueError('A feature must name its sketch by id.')
    for sketch in sketches:
        if sketch.get('id') == identifier:
            return sketch
    raise ValueError('Unknown sketch: ' + identifier)


def profiles_for(identifier, sketches, scope, state, resolve):
    sketch = find_sketch(sketches, identifier)
    frame = plane_frame(resolve(sketch.get('plane', {'type': 'xy'})), state)
    return extract_profiles(resolve(sketch), frame)



def revolve_axis(params, sketches, scope, state, resolve):
    """Resolve a Revolve axis from an origin axis, sketch line or work axis.

    Returns ``(start, end)`` world-space 3-vectors. Explicit ``axisStart`` /
    ``axisEnd`` remain the default so existing documents are unaffected.
    """
    source = str(params.get('axisSource', params.get('axis_source', 'points')) or 'points').lower()
    identifier = params.get('axis')
    if source == 'points':
        start = N.vector(params.get('axisStart', [0, 0, 0]), 'axisStart')
        end = N.vector(params.get('axisEnd', [0, 0, 1]), 'axisEnd')
        if math.dist(start, end) < 1e-12:
            raise ValueError('Revolve axis start and end must differ.')
        return start, end
    if source == 'origin':
        axes = {'x': ([0, 0, 0], [1, 0, 0]), 'y': ([0, 0, 0], [0, 1, 0]),
                'z': ([0, 0, 0], [0, 0, 1])}
        name = str(identifier or 'z').lower()
        if name not in axes:
            raise ValueError('Unknown origin axis: ' + str(identifier))
        start, end = axes[name]
        return N.vector(start, 'axisStart'), N.vector(end, 'axisEnd')
    if source == 'sketch_line':
        sketch = find_sketch(sketches, params.get('sketch'))
        frame = plane_frame(resolve(sketch.get('plane', {'type': 'xy'})), state)
        wanted = str(identifier or '')
        for entity in resolve(sketch).get('entities', []):
            if str(entity.get('id', '')) != wanted:
                continue
            kind = str(entity.get('type', '')).upper()
            if kind not in ('LINE', 'POLYLINE') or not isinstance(entity.get('points'), list) or len(entity['points']) < 2:
                raise ValueError('Revolve axis sketch entity must be a line with two points.')
            start = N.vector(to_world(to_local(resolve(entity['points'][0]), frame), frame), 'axisStart')
            end = N.vector(to_world(to_local(resolve(entity['points'][1]), frame), frame), 'axisEnd')
            return start, end
        raise ValueError('Revolve axis line not found in sketch: ' + wanted)
    if source == 'work_axis':
        wanted = str(identifier or '')
        for feature in params.get('workFeatures', []) or []:
            settings = feature.get('params') or {}
            if str(feature.get('id', '')) == wanted and 'direction' in settings:
                start = N.vector(settings.get('origin', [0, 0, 0]), 'work axis origin')
                delta = N.vector(settings.get('direction', [0, 0, 1]), 'work axis direction')
                end = tuple(start[i] + delta[i] for i in range(3))
                if math.dist(start, end) < 1e-12:
                    raise ValueError('Work axis direction must be nonzero.')
                return start, end
        raise ValueError('Unknown work axis: ' + wanted)
    raise ValueError('Unknown revolve axis source: ' + source)

def sketch_points(identifier, sketches, scope, state, resolve):
    """World-space points of a sketch's POINT entities (for Hole placement)."""
    sketch = find_sketch(sketches, identifier)
    frame = plane_frame(resolve(sketch.get('plane', {'type': 'xy'})), state)
    points = []
    for entity in sketch.get('entities', []):
        if str(entity.get('type', '')).upper() == 'POINT':
            points.append(to_world(to_local(resolve(entity.get('position')), frame), frame))
    if not points:
        raise ValueError('Sketch ' + identifier + ' has no points for hole placement.')
    return points


def projected_geometry(sketch, frame, state, resolve):
    """Resolve edge/face references against the last good body and return local polylines."""
    if not state['bodies']:
        return []
    from axion.core.kernel.model import body_index, resolve_refs
    out = []
    for item in sketch.get('projected', []):
        if not isinstance(item, dict) or item.get('kind') not in ('edge', 'face'):
            raise ValueError('Invalid projected geometry reference.')
        index = body_index(state['bodies'], item.get('body'))
        body = state['bodies'][index if index is not None else len(state['bodies']) - 1]
        kind = item['kind']
        collection = body['shape'].Edges() if kind == 'edge' else body['shape'].Faces()
        identifiers = body['edgeIds'] if kind == 'edge' else body['faceIds']
        fingerprints = body['edgeFps'] if kind == 'edge' else body['faceFps']
        picked = resolve_refs(collection, [item], identifiers, fingerprints, kind)
        selected = collection[picked[0]]
        edges = selected.Edges() if kind == 'face' else [selected]
        polylines = []
        for edge in edges:
            samples = edge.sample(min(128, max(8, int(edge.Length() / 0.5))))[0]
            polylines.append([to_local(sample.toTuple(), frame)[:2] for sample in samples])
        out.append({'id': item.get('id', ''), 'kind': kind, 'body': body['name'], 'polylines': polylines})
    return out


def validate_sketches(rows):
    if rows is None:
        return []
    if not isinstance(rows, list) or len(rows) > MAX_SKETCHES:
        raise ValueError(f'At most {MAX_SKETCHES} sketches are allowed.')
    seen = set()
    for sketch in rows:
        if not isinstance(sketch, dict) or not isinstance(sketch.get('id'), str) or not sketch['id'] or sketch['id'] in seen:
            raise ValueError('Invalid or duplicate sketch id.')
        seen.add(sketch['id'])
        for field, limit in (('entities', MAX_ENTITIES), ('constraints', MAX_CONSTRAINTS), ('projected', MAX_PROJECTED)):
            if field in sketch and (not isinstance(sketch[field], list) or len(sketch[field]) > limit):
                raise ValueError('Invalid sketch ' + field + ' limit.')
        for constraint in sketch.get('constraints', []):
            if not isinstance(constraint, dict) or not isinstance(constraint.get('id'), str):
                raise ValueError('Invalid sketch constraint.')
        for entity in sketch.get('entities', []):
            if not isinstance(entity, dict) or not isinstance(entity.get('type'), str):
                raise ValueError('Invalid sketch entity.')
    return rows


def hoist_dimensions(part):
    """Give every dimensional sketch value a named part parameter (d1, d2, ...)."""
    sketches = validate_sketches(part.get('sketches', []))
    parameters = part.get('parameters', [])
    if not isinstance(parameters, list):
        raise ValueError('Invalid part parameters.')
    parameters = [dict(row) for row in parameters]
    names = {row.get('name') for row in parameters if isinstance(row, dict)}
    used = set()
    for name in names:
        if isinstance(name, str) and name.startswith('d') and name[1:].isdigit():
            used.add(int(name[1:]))
    next_number = max(used, default=0) + 1
    normalized = []
    for source in sketches:
        sketch = dict(source)
        constraints = []
        for constraint in sketch.get('constraints', []):
            item = dict(constraint)
            if item.get('type') in DIMENSION_TYPES and 'value' in item:
                value = item['value']
                if not (isinstance(value, str) and value in names):
                    while 'd' + str(next_number) in names:
                        next_number += 1
                    name = 'd' + str(next_number)
                    next_number += 1
                    parameters.append({'name': name, 'expression': value})
                    names.add(name)
                    item['value'] = name
            constraints.append(item)
        sketch['constraints'] = constraints
        normalized.append(sketch)
    updated = dict(part)
    updated['parameters'] = parameters
    updated['sketches'] = normalized
    return updated
