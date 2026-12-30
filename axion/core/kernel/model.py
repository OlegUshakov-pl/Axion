#!/usr/bin/env python3
"""Deterministic, history-based part rebuild engine (OpenCascade via CadQuery).

The browser sends only a bounded JSON feature list; every solid is rebuilt here.
No eval, no shell, no client file paths. References to topology are geometric
fingerprints, not bare indices, so a reference survives a rebuild that changes
the number or order of faces/edges.
"""
from __future__ import annotations

import base64
import contextlib
import hashlib
import io
import json
import math
import os
import re
import tempfile
from pathlib import Path

import axion.core.kernel.features as part_features
import axion.core.kernel.geometry as N
import axion.core.kernel.sketch as S

PART_VERSION = 1
CACHE_VERSION = 1
MAX_FEATURES = 256
MAX_PARAMETERS = 128
MAX_PROFILES = 64
MAX_POINTS = 2000
MAX_CACHE_ENTRIES = 16
MAX_REF_LENGTH = 500

FN = {'abs': abs, 'sqrt': math.sqrt, 'sin': math.sin, 'cos': math.cos,
      'tan': math.tan, 'asin': math.asin, 'acos': math.acos, 'atan': math.atan,
      'atan2': math.atan2, 'min': min, 'max': max, 'pow': math.pow,
      'round': lambda x: math.floor(x + 0.5), 'floor': math.floor,
      'ceil': math.ceil, 'hypot': math.hypot}
CONSTANTS = {'pi': math.pi, 'e': math.e, 'deg': math.pi / 180}
RESERVED = {'constructor', 'prototype', '__proto__'}
IDENT = re.compile(r'^[A-Za-z][A-Za-z0-9_]{0,47}$')
TOKEN = re.compile(r'\s*(?:(\d+(?:\.\d*)?(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)|([A-Za-z][A-Za-z0-9_]*)|([+\-*/^(),]))')


def finite(value, label='value'):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or abs(value) > 1e12:
        raise ValueError(f'Invalid {label}; expected a finite number within 1e12.')
    return float(value)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)


def chained(previous, value):
    return hashlib.sha256((previous + '\0' + canonical(value)).encode('utf-8')).hexdigest()


def expression(source, lookup=lambda name: (_ for _ in ()).throw(ValueError('Unknown parameter: ' + name))):
    """Bounded expression parser: the same grammar as K.Expressions in the browser."""
    if isinstance(source, bool):
        raise ValueError('Invalid expression value.')
    if isinstance(source, (int, float)):
        return finite(source)
    if not isinstance(source, str) or len(source) > 512:
        raise ValueError('Expression must contain at most 512 characters.')
    tokens = []
    pos = 0
    while pos < len(source):
        match = TOKEN.match(source, pos)
        if not match:
            if not source[pos:].strip():
                break
            raise ValueError('Invalid expression near ' + source[pos:pos + 20])
        if match.group(1) is not None:
            tokens.append({'n': finite(float(match.group(1)), 'number')})
        else:
            tokens.append(match.group(2) or match.group(3))
        pos = match.end()
        if len(tokens) > 256:
            raise ValueError('Expression too complex.')
    at, depth = 0, 0

    def parse(minimum=0):
        nonlocal at, depth
        depth += 1
        if depth > 48:
            raise ValueError('Expression nesting limit.')
        token = tokens[at] if at < len(tokens) else None
        at += 1
        if token in ('+', '-'):
            value = parse(3)
            value = value if token == '+' else -value
        elif token == '(':
            value = parse()
            if tokens[at:at + 1] != [')']:
                raise ValueError('Missing closing parenthesis.')
            at += 1
        elif isinstance(token, dict):
            value = token['n']
        elif isinstance(token, str) and token[:1].isalpha():
            if tokens[at:at + 1] == ['(']:
                if token not in FN:
                    raise ValueError('Unknown function ' + token)
                at += 1
                args = []
                if tokens[at:at + 1] != [')']:
                    while True:
                        args.append(parse())
                        if len(args) > 16:
                            raise ValueError('Too many function arguments.')
                        if tokens[at:at + 1] == [',']:
                            at += 1
                            continue
                        break
                if tokens[at:at + 1] != [')']:
                    raise ValueError('Missing closing parenthesis.')
                at += 1
                arity = 2 if token in ('atan2', 'pow') else None if token in ('min', 'max', 'hypot') else 1
                if (arity is not None and len(args) != arity) or not args:
                    raise ValueError('Wrong argument count for ' + token)
                try:
                    value = FN[token](*args)
                except (ValueError, OverflowError, ZeroDivisionError) as exc:
                    raise ValueError('Invalid function result in expression.') from exc
            else:
                value = CONSTANTS[token] if token in CONSTANTS else lookup(token)
        else:
            raise ValueError('Expected number or parameter in expression.')
        while at < len(tokens):
            op = tokens[at]
            precedence = {'+': 1, '-': 1, '*': 2, '/': 2, '^': 4}.get(op) if isinstance(op, str) else None
            if precedence is None or precedence < minimum:
                break
            at += 1
            right = parse(precedence + (0 if op == '^' else 1))
            try:
                value = value + right if op == '+' else value - right if op == '-' else \
                        value * right if op == '*' else value / right if op == '/' else math.pow(value, right)
            except (ValueError, OverflowError, ZeroDivisionError, TypeError) as exc:
                raise ValueError('Invalid arithmetic in expression.') from exc
            finite(value, 'expression result')
        depth -= 1
        return finite(value, 'expression result')

    result = parse()
    if at != len(tokens):
        raise ValueError('Unexpected expression token.')
    return result


def parameters(rows):
    """Resolve named parameters with memoization, cycle detection and depth limits."""
    if rows is None:
        rows = []
    if not isinstance(rows, list) or len(rows) > MAX_PARAMETERS:
        raise ValueError(f'At most {MAX_PARAMETERS} parameters are allowed.')
    definitions = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('Invalid parameter definition.')
        name = row.get('name')
        if not isinstance(name, str) or not IDENT.fullmatch(name) or name in RESERVED or name in FN or name in CONSTANTS or name in definitions:
            raise ValueError('Invalid or duplicate parameter name.')
        definitions[name] = row.get('expression', 0)
    values, visiting = {}, set()

    def get(name):
        if name in values:
            return values[name]
        if name not in definitions:
            raise ValueError('Unknown parameter: ' + name)
        if name in visiting:
            raise ValueError('Parameter dependency cycle at ' + name)
        if len(visiting) > 48:
            raise ValueError('Parameter dependency depth exceeded.')
        visiting.add(name)
        try:
            value = expression(definitions[name], get)
        finally:
            visiting.discard(name)
        values[name] = value
        return value

    for name in definitions:
        get(name)
    return values


METADATA_KEYS = frozenset(('id', 'type', 'name', 'operation', 'fingerprint', 'body', 'target',
                          'units', 'kind', 'plane', 'source', 'owner', 'roles', 'sections',
                           # Enumerated option names are data, not parameter expressions.
                           # Without these, 'distance-angle' / 'two-distances' are parsed
                           # as subtraction of unknown parameters (section 4.2).
                           'direction', 'mode', 'extent',
                           # Topology references carry '-' and must not be
                           # parsed as parameter subtraction expressions.
                           'edges', 'faces', 'target', 'body',
                           'axis', 'axisSource', 'axis_source', 'sketch', 'pathSketch'))


def resolve(value, scope, key=None):
    """Substitute named parameters without touching ids, type names or fingerprints."""
    if key in METADATA_KEYS:
        return value
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return finite(value)
    if isinstance(value, str):
        if IDENT.fullmatch(value) and value in scope:
            return scope[value]
        if any(char in value for char in '+-*/^(),') or any(re.search(r'\b' + re.escape(name) + r'\b', value) for name in scope):
            return expression(value, lambda name: scope[name] if name in scope else (_ for _ in ()).throw(ValueError('Unknown parameter: ' + name)))
        return value
    if isinstance(value, list):
        return [resolve(item, scope) for item in value]
    if isinstance(value, dict):
        return {item_key: resolve(item, scope, item_key) for item_key, item in value.items()}
    raise ValueError('Unsupported parameter value.')


def rounded(value, digits=6):
    return round(float(value), digits)


def vector_of(value):
    return [rounded(v) for v in value]


def local_position(center, bounds):
    """Position inside the body's bounding box: survives a resize of the body."""
    origin, span = bounds
    return [rounded((center[index] - origin[index]) / span[index], 4) for index in range(3)]


def face_fingerprint(face, bounds=None):
    center = vector_of(face.Center().toTuple())
    data = {'type': face.geomType(), 'area': rounded(face.Area()), 'center': center}
    if bounds is not None:
        data['local'] = local_position(center, bounds)
    with contextlib.suppress(Exception):
        data['normal'] = vector_of(face.normalAt().toTuple())
    return data


def edge_fingerprint(edge, bounds=None):
    center = vector_of(edge.Center().toTuple())
    data = {'type': edge.geomType(), 'length': rounded(edge.Length()), 'center': center}
    if bounds is not None:
        data['local'] = local_position(center, bounds)
    with contextlib.suppress(Exception):
        data['axis'] = vector_of(edge.tangentAt(0).toTuple())
    return data


def assign_ids(items, fingerprints, prefix):
    """Stable ids from topology fingerprints; a duplicate gets a deterministic suffix."""
    seen, identifiers = {}, []
    for fingerprint in fingerprints:
        digest = hashlib.sha256(canonical(fingerprint).encode('utf-8')).hexdigest()[:10]
        seen[digest] = seen.get(digest, 0) + 1
        identifiers.append(prefix + '-' + digest if seen[digest] == 1 else f'{prefix}-{digest}-{seen[digest]}')
    return identifiers


def make_body(name, shape, owner=''):
    faces, edges = shape.Faces(), shape.Edges()
    box = shape.BoundingBox()
    bounds = ([box.xmin, box.ymin, box.zmin],
              [max(box.xlen, 1e-6), max(box.ylen, 1e-6), max(box.zlen, 1e-6)])
    def stamp(fingerprint, kind):
        fingerprint['owner'] = owner
        fingerprint['roles'] = [owner + ':' + kind] if owner else []
        return fingerprint
    face_prints = [stamp(face_fingerprint(f, bounds), 'face') for f in faces]
    edge_prints = [stamp(edge_fingerprint(e, bounds), 'edge') for e in edges]
    return {'name': name, 'shape': shape, 'faceIds': assign_ids(faces, face_prints, 'f'),
            'edgeIds': assign_ids(edges, edge_prints, 'e'),
            'faceFps': face_prints, 'edgeFps': edge_prints}


def distance(a, b):
    if not isinstance(a, list) or not isinstance(b, list) or len(a) != 3 or len(b) != 3:
        return math.inf
    return math.sqrt(sum((float(x) - float(y)) ** 2 for x, y in zip(a, b, strict=False)))


def best_match(reference, fingerprints, kind, hint):
    if not isinstance(reference, dict):
        return hint if isinstance(hint, int) and 0 <= hint < len(fingerprints) else None
    size_key = 'area' if kind == 'face' else 'length'
    axis_key = 'normal' if kind == 'face' else 'axis'
    best, score = None, math.inf
    for index, candidate in enumerate(fingerprints):
        if not isinstance(candidate, dict) or candidate.get('type') != reference.get('type'):
            continue
        if 'local' in candidate and 'local' in reference:
            offset = distance(candidate['local'], reference['local'])
            if offset > 0.16:
                continue
        else:
            offset = distance(candidate.get('center'), reference.get('center'))
            if offset > 5.0:
                continue
        current_size = candidate.get(size_key, 0)
        wanted_size = reference.get(size_key, 0)
        if not isinstance(current_size, (int, float)) or not isinstance(wanted_size, (int, float)):
            continue
        size_error = abs(float(current_size) - float(wanted_size)) / max(1e-6, abs(float(current_size)), abs(float(wanted_size)))
        if size_error > (1.5 if kind == 'face' else 0.5):
            continue
        axis_error = distance(candidate.get(axis_key), reference.get(axis_key)) if axis_key in candidate and axis_key in reference else 0.0
        penalty = 6.0 if axis_error > 0.25 else 0.0
        rank = offset * 10 + size_error * 4 + penalty - (0.5 if index == hint else 0)
        owner = reference.get('owner')
        if owner and owner == candidate.get('owner'):
            rank -= 2.0
        if any(role in candidate.get('roles', []) for role in reference.get('roles', [])):
            rank -= 4.0
        if rank < score:
            best, score = index, rank
    return best


def resolve_refs(items, references, identifiers, fingerprints, kind):
    """Resolve by id, then tolerant fingerprint, then explicit index as last resort."""
    if not isinstance(references, list) or not references or len(references) > N.MAX_TOPOLOGY:
        raise ValueError(f'Select one or more {kind}s to reference.')
    chosen = []
    for reference in references:
        index = None
        if isinstance(reference, int) and not isinstance(reference, bool):
            index = reference
        elif isinstance(reference, dict):
            wanted = reference.get('id')
            if isinstance(wanted, str) and wanted in identifiers:
                index = identifiers.index(wanted)
            else:
                hint = reference.get('index')
                hint = hint if isinstance(hint, int) and not isinstance(hint, bool) and 0 <= hint < len(items) else None
                index = best_match(reference.get('fingerprint'), fingerprints, kind, hint)
            if index is None:
                name = str(wanted or reference.get('index') or 'unknown')
                raise ValueError(f'Lost {kind} reference {name}: no matching topology after rebuild.')
        if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < len(items):
            raise ValueError(f'Invalid {kind} reference; inspect the current body first.')
        if index in chosen:
            raise ValueError('Duplicate topology reference.')
        chosen.append(index)
    return chosen


def unify(shape):
    """Merge coplanar faces only when the exact solid is unchanged (seam cleanup)."""
    import cadquery as cq
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    before = sum(abs(s.Volume()) for s in shape.Solids())
    builder = ShapeUpgrade_UnifySameDomain(shape.wrapped, True, True, False)
    builder.SetSafeInputMode(True)
    builder.Build()
    merged = cq.Shape.cast(builder.Shape())
    N.checked(merged)
    after = sum(abs(s.Volume()) for s in merged.Solids())
    if len(merged.Solids()) != len(shape.Solids()) or abs(after - before) > max(1e-6, before * 1e-9):
        return shape
    return merged


def body_index(bodies, target):
    if target is None:
        return None
    if isinstance(target, int) and not isinstance(target, bool):
        index = target
    elif isinstance(target, str):
        index = next((i for i, body in enumerate(bodies) if body['name'] == target), None)
    else:
        raise ValueError('Body target must be a body name or index.')
    if index is None or not 0 <= index < len(bodies):
        raise ValueError('Body target does not exist in the part.')
    return index



def extent_vector(params, state, profiles, resolve):
    """Resolve section 4.2 extrusion termination against the target body.

    Returns the extrusion vector (tuple) whose length reaches the selected
    face / vertex. Plain ``distance`` extents are left untouched.
    """
    from axion.core.kernel.sketch import find_sketch
    extent = str(params.get('extent', 'distance') or 'distance').lower()
    # Get sketch plane type for direction adjustment
    plane_type = None
    if 'sketch' in params:
        sketch = find_sketch(state.get('sketches', []), params['sketch'])
        if sketch:
            plane_dict = sketch.get('plane', {})
            plane_type = plane_dict.get('type')
    # TASK-3: adjust default extrusion vector for canonical plane types
    if extent == 'distance':
        vec = N.vector(params.get('vector', [0, 0, 10]), 'extrusion vector')
        vec_list = list(vec)
        if plane_type == 'origin_yz' and vec_list == [0, 0, 10]:
            # YZ plane: extrude along X axis
            vec_list = [10, 0, 0]
        elif plane_type == 'origin_xz' and vec_list == [0, 0, 10]:
            # XZ plane: extrude along Y axis
            vec_list = [0, 10, 0]
        # origin_xy keeps [0, 0, 10] (extrude along Z, perpendicular to XY)
        return tuple(vec_list)
    bodies = state.get('bodies') or []
    if not bodies:
        raise ValueError('A ' + extent + ' extent requires an existing target body.')
    target = params.get('target')
    index = body_index(bodies, target)
    body = bodies[index if index is not None else len(bodies) - 1]
    direction = N.vector(params.get('vector', [0, 0, 10]), 'extrusion vector')
    length = math.sqrt(sum(v * v for v in direction))
    if length < 1e-12:
        raise ValueError('Extrusion vector must be nonzero.')
    unit = [v / length for v in direction]
    origin = profiles[0].Center().toTuple()
    start = sum(origin[i] * unit[i] for i in range(3))

    def projection(point):
        return sum(point[i] * unit[i] for i in range(3)) - start

    if extent == 'through-all':
        reach = max(projection(point.toTuple()) for point in body['shape'].Vertices()) + 1e-6
    elif extent == 'up-to-vertex':
        vertices = body['shape'].Vertices()
        reference = params.get('toVertex')
        if reference is None:
            indices = list(range(len(vertices)))
        else:
            index = reference if isinstance(reference, (int, float)) and not isinstance(reference, bool) else (
                reference.get('index') if isinstance(reference, dict) else None)
            if isinstance(index, float) and index.is_integer():
                index = int(index)
            if not isinstance(index, int) or isinstance(index, bool):
                raise ValueError('up-to-vertex needs a vertex index or {index: n}.')
            if not 0 <= index < len(vertices):
                raise ValueError('Vertex index is out of range.')
            indices = [index]
        reach = max(projection(vertices[i].toTuple()) for i in indices)
    elif extent == 'to-face':
        reference = params.get('toFace')
        if reference is None:
            raise ValueError('to-face requires a toFace reference.')
        if isinstance(reference, int) and not isinstance(reference, bool):
            selected = [reference]
        else:
            selected = resolve_refs(body['shape'].Faces(), [reference],
                                    body['faceIds'], body['faceFps'], 'face')
        face = body['shape'].Faces()[selected[0]]
        reach = projection(face.Center().toTuple())
    elif extent == 'to-next':
        candidates = [projection(face.Center().toTuple())
                      for face in body['shape'].Faces()]
        candidates = [value for value in candidates if value > 1e-6]
        if not candidates:
            raise ValueError('No face found in the extrusion direction.')
        reach = min(candidates)
    else:
        raise ValueError('Unknown extrude extent: ' + extent)
    if reach <= 1e-6:
        raise ValueError('The termination reference is not in the extrusion direction.')
    return tuple(unit[i] * reach for i in range(3))

def build_tool(kind, params, sketches=(), state=None, scope=None):
    import cadquery as cq
    if kind == 'box':
        shape = cq.Solid.makeBox(N.positive(params.get('width'), 'width'),
                                 N.positive(params.get('depth'), 'depth'),
                                 N.positive(params.get('height'), 'height'))
        origin = params.get('origin')
        if origin is not None:
            shape = shape.translate(cq.Vector(*N.vector(origin, 'origin')))
        return N.checked(shape)
    holes = params.get('holes', [])
    if not isinstance(holes, list) or len(holes) > MAX_PROFILES:
        raise ValueError(f'At most {MAX_PROFILES} inner profiles are allowed.')
    profiles = [N.wire(params.get('profile'))] + [N.wire(hole) for hole in holes]
    if kind in ('extrude', 'cut'):
        delta = extent_vector(params, state, profiles, resolve)
        if sum(v * v for v in delta) < 1e-12:
            raise ValueError('Extrusion vector must be nonzero.')
        taper = N.num(params.get('taper', 0), 'taper', -80, 80)
        direction = str(params.get('direction', 'one') or 'one').lower()
        # TASK-3 Phase 4: one side / both / symmetric / two-distances.
        if direction not in ('one', 'both', 'symmetric', 'two-distances', 'two'):
            raise ValueError('Unknown extrude direction: ' + direction)
        # CadQuery's extrudeLinear overload takes a Vector or a tuple; a plain
        # Python list as vecNormal does not dispatch (section 4.2).
        forward = cq.Vector(*delta)
        fwd = cq.Solid.extrudeLinear(profiles[0], profiles[1:], forward, taper)
        if direction == 'one':
            shape = fwd
        elif direction == 'symmetric':
            back = cq.Solid.extrudeLinear(profiles[0], profiles[1:], forward * -1, taper)
            shape = fwd.fuse(back).clean()
        else:  # 'both' / 'two-distances': second distance on opposite side
            d2 = params.get('distance2')
            n = math.sqrt(sum(v * v for v in delta))
            back_len = n if d2 is None else N.num(d2, 'second distance', 0, 10000000.0)
            back = cq.Solid.extrudeLinear(profiles[0], profiles[1:],
                                          forward * (-back_len / n), taper)
            shape = fwd.fuse(back).clean()
    elif kind == 'revolve':
        angle = N.num(params.get('angle', 360), 'angle', 0.01, 360)
        ax0, ax1 = S.revolve_axis(params, sketches, scope or {}, state,
                                  lambda value: resolve(value, scope))
        wires = [profiles[0]] + profiles[1:]
        if params.get('symmetric'):
            # Section 4.2: a symmetric revolve spans +/- angle/2 about the
            # profile plane. Rotate the profile by -angle/2 about the axis
            # before sweeping the full angle; the resulting solid is centred.
            axis_start, axis_end = cq.Vector(*ax0), cq.Vector(*ax1)
            wires = [wire.rotate(axis_start, axis_end, -angle / 2) for wire in wires]
        shape = cq.Solid.revolve(wires[0], wires[1:], angle, ax0, ax1)
    else:
        raise ValueError('Unsupported feature type: ' + str(kind))
    return N.checked(shape)


def touches(tool, shape):
    box, other = tool.BoundingBox(), shape.BoundingBox()
    if box.xmax < other.xmin - 1e-7 or other.xmax < box.xmin - 1e-7 or \
       box.ymax < other.ymin - 1e-7 or other.ymax < box.ymin - 1e-7 or \
       box.zmax < other.zmin - 1e-7 or other.zmax < box.zmin - 1e-7:
        return False
    try:
        return shape.intersect(tool).Volume() > 1e-7
    except Exception:
        return False


def combine(state, tool, operation, params, name, owner=''):
    bodies = state['bodies']
    if operation not in ('new', 'join', 'cut', 'intersect'):
        raise ValueError('Boolean operation must be new, join, cut or intersect.')
    if operation == 'new' or not bodies:
        bodies.append(make_body(name, tool, owner))
        return state
    index = body_index(bodies, params.get('target'))
    if index is None:
        index = next((i for i, body in enumerate(bodies) if touches(tool, body['shape'])), None)
        if index is None and operation != 'join':
            raise ValueError('The tool does not meet any body; choose a target body.')
    if index is None:
        bodies.append(make_body(name, tool, owner))
        return state
    source = bodies[index]['shape']
    if operation == 'join':
        result = unify(source.fuse(tool))
    elif operation == 'cut':
        result = source.cut(tool)
    else:
        result = source.intersect(tool)
    N.checked(result)
    if not result.Solids():
        raise ValueError('Boolean operation produced no solid.')
    bodies[index] = make_body(bodies[index]['name'], result, owner)
    return state


def modify(state, kind, params, name, owner=''):
    import cadquery as cq
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
    from OCP.TopTools import TopTools_ListOfShape
    bodies = state['bodies']
    if not bodies:
        raise ValueError('A ' + kind + ' feature requires an existing body.')
    index = body_index(bodies, params.get('body'))
    if index is None:
        index = len(bodies) - 1
    body = bodies[index]
    solids = body['shape'].Solids()
    if len(solids) != 1:
        raise ValueError(kind + ' requires exactly one connected solid in the target body.')
    solid = solids[0]
    key = 'faces' if kind == 'shell' else 'edges'
    items = solid.Faces() if kind == 'shell' else solid.Edges()
    identifiers = body['faceIds'] if kind == 'shell' else body['edgeIds']
    fingerprints = body['faceFps'] if kind == 'shell' else body['edgeFps']
    picked = [items[i] for i in resolve_refs(items, params.get(key), identifiers, fingerprints,
                                              'face' if kind == 'shell' else 'edge')]
    if kind == 'fillet':
        result = solid.fillet(N.positive(params.get('radius'), 'radius'), picked)
    elif kind == 'chamfer':
        first = N.positive(params.get('distance'), 'chamfer distance')
        second = N.positive(params['distance2'], 'second distance') if params.get('distance2') is not None else None
        if params.get('mode') == 'distance-angle':
            # Section 4.2: derive the second offset from the chamfer angle
            # instead of requiring an explicit second distance.
            angle = N.num(params.get('angle', 45), 'chamfer angle', 0.01, 179.99)
            second = first * math.tan(angle * math.pi / 180)
        elif params.get('mode') not in (None, 'distance-distance'):
            raise ValueError('Unknown chamfer mode: ' + str(params.get('mode')))
        result = solid.chamfer(first, second, picked)
    else:
        thickness = N.num(params.get('thickness'), 'thickness', -1e7, 1e7)
        if abs(thickness) < 1e-6:
            raise ValueError('Shell thickness must be nonzero.')
        faces = TopTools_ListOfShape()
        for face in picked:
            faces.Append(face.wrapped)
        builder = BRepOffsetAPI_MakeThickSolid()
        builder.MakeThickSolidByJoin(solid.wrapped, faces, thickness, 1e-5)
        if not builder.IsDone():
            raise ValueError('Shell construction failed.')
        result = cq.Shape.cast(builder.Shape())
    N.checked(result)
    if not result.Solids():
        raise ValueError(kind + ' produced no solid.')
    bodies[index] = make_body(body['name'], result, owner)
    return state


def hole_tool(params, sketches, scope, state, resolve):
    import cadquery as cq
    if 'sketch' in params:
        points = S.sketch_points(params['sketch'], sketches, scope, state,
                                 lambda value: resolve(value, scope))
    else:
        points = params.get('points')
    if not isinstance(points, list) or not points or len(points) > 64:
        raise ValueError('Hole needs 1–64 placement points (or a sketch with points).')
    diameter = N.positive(params.get('diameter'), 'hole diameter')
    through_all = bool(params.get('throughAll', params.get('through_all', False)))
    depth = N.positive(params.get('depth'), 'hole depth') if not through_all else 1e7  # through-all
    direction = N.vector(params.get('direction', [0, 0, -1]), 'hole direction')
    if sum(v * v for v in direction) < 1e-12:
        raise ValueError('Hole direction must be nonzero.')
    kind = params.get('type', 'simple')
    cutters = []
    for point in points:
        origin = cq.Vector(*N.vector(point, 'hole point'))
        axis = cq.Vector(*direction).normalized()
        cutter = cq.Solid.makeCylinder(diameter / 2, depth, origin, axis)
        if kind == 'counterbore':
            head_diameter = N.positive(params.get('headDiameter'), 'counterbore diameter')
            head_depth = N.positive(params.get('headDepth'), 'counterbore depth')
            if head_diameter <= diameter:
                raise ValueError('Counterbore diameter must exceed the hole diameter.')
            cutter = cutter.fuse(cq.Solid.makeCylinder(head_diameter / 2, head_depth, origin, axis))
        elif kind == 'countersink':
            head_diameter = N.positive(params.get('headDiameter'), 'countersink diameter')
            angle = N.num(params.get('angle', 90), 'countersink angle', 10, 170)
            if head_diameter <= diameter:
                raise ValueError('Countersink diameter must exceed the hole diameter.')
            height = (head_diameter - diameter) / 2 / math.tan(angle * math.pi / 360)
            cutter = cutter.fuse(cq.Solid.makeCone(head_diameter / 2, diameter / 2, height, origin, axis))
        elif kind != 'simple':
            raise ValueError('Hole type must be simple, counterbore or countersink.')
        cutters.append(N.checked(cutter))
    tool = cutters[0]
    for cutter in cutters[1:]:
        tool = tool.fuse(cutter)
    return N.checked(tool)


def integer(value, label, low, high):
    if isinstance(value, bool):
        raise ValueError('Invalid ' + label + '.')
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, int) and low <= value <= high:
        return value
    raise ValueError(label + ' must be an integer from ' + str(low) + ' to ' + str(high) + '.')


def pattern_copies(shape, params):
    import cadquery as cq
    kind = params.get('type', 'rectangular')
    if kind == 'rectangular':
        columns = integer(params.get('countX', 2), 'pattern column count', 1, 64)
        rows = integer(params.get('countY', 1), 'pattern row count', 1, 64)
        dx, dy = params.get('spacingX', 10), params.get('spacingY', 10)
        if columns * rows > 256:
            raise ValueError('Pattern is limited to 256 instances.')
        dx, dy = N.num(dx, 'pattern spacing X', -1e7, 1e7), N.num(dy, 'pattern spacing Y', -1e7, 1e7)
        return [shape.translate(cq.Vector(i * dx, j * dy, 0))
                for i in range(columns) for j in range(rows) if i or j]
    if kind == 'circular':
        count = integer(params.get('count', 2), 'pattern instance count', 2, 256)
        angle = N.num(params.get('angle', 360), 'pattern sweep', -1e7, 1e7)
        start = N.vector(params.get('axisStart', [0, 0, 0]), 'pattern axis start')
        end = N.vector(params.get('axisEnd', [0, 0, 1]), 'pattern axis end')
        if math.dist(start, end) < 1e-9:
            raise ValueError('Pattern axis must be nonzero.')
        return [shape.rotate(cq.Vector(*start), cq.Vector(*end), angle * index / count)
                for index in range(1, count)]
    raise ValueError('Pattern type must be rectangular or circular.')


def apply_feature(state, feature, scope, sketches=()):
    kind = feature.get('type')
    params = feature.get('params', {})
    if not isinstance(params, dict):
        raise ValueError('Feature parameters must be an object.')
    params = resolve(params, scope)
    name = str(feature.get('name') or feature.get('id'))
    if kind in ('sweep', 'loft'):
        builder = part_features.sweep if kind == 'sweep' else part_features.loft
        tool = builder(params, sketches, scope, state, lambda value: resolve(value, scope))
        operation = params.get('operation', 'new')
        state.setdefault('tools', {})[feature['id']] = tool
        return combine(state, tool, operation, params, name, feature['id'])
    if kind in ('box', 'extrude', 'cut', 'revolve'):
        if 'sketch' in params:
            profiles = S.profiles_for(params['sketch'], sketches, scope, state,
                                      lambda value: resolve(value, scope))
            index = params.get('profile', 0)
            if isinstance(index, float) and index.is_integer():
                index = int(index)
            if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < len(profiles):
                raise ValueError('Sketch profile index is out of range.')
            params = dict(params)
            params['profile'] = profiles[index]['outer']
            params['holes'] = profiles[index]['holes'] + (params.get('holes') or [])
        operation = params.get('operation', 'cut' if kind == 'cut' else 'new')
        # extent_vector() resolves the sketch plane from state['sketches'];
        # expose the sketches that rebuild() already passes here, including
        # when state came from the prefix cache.
        state['sketches'] = sketches
        tool = build_tool(kind, params, sketches, state, scope)
        state.setdefault('tools', {})[feature['id']] = tool
        return combine(state, tool, operation, params, name, feature['id'])
    if kind == 'hole':
        operation = params.get('operation', 'cut')
        if operation == 'new':
            raise ValueError('A hole must join, cut or intersect an existing body.')
        tool = hole_tool(params, sketches, scope, state, resolve)
        state.setdefault('tools', {})[feature['id']] = tool
        return combine(state, tool, operation, params, name, feature['id'])
    if kind in ('pattern', 'mirror'):
        bodies = state['bodies']
        source = params.get('source')
        if source is None and kind == 'pattern':
            source = params.get('feature')
            tool = state.get('tools', {}).get(source)
            if tool is None:
                raise ValueError('Pattern feature has no saved tool to replay.')
        else:
            index = body_index(bodies, source)
            if index is None:
                if not bodies:
                    raise ValueError('A ' + kind + ' requires an existing body.')
                index = len(bodies) - 1
            tool = bodies[index]['shape']
        operation = params.get('operation', 'new')
        if kind == 'pattern':
            copies = pattern_copies(tool, params)
        else:
            plane = params.get('plane', 'XY')
            origin = N.vector(params.get('origin', [0, 0, 0]), 'mirror origin')
            copies = [tool.mirror(plane, origin)]
        for copy in copies:
            N.checked(copy)
            state = combine(state, copy, operation, params, name, feature['id'])
        return state
    if kind in ('fillet', 'chamfer', 'shell'):
        return modify(state, kind, params, name, feature['id'])
    if kind in ('sketch', 'workplane', 'workaxis'):
        if kind in ('workplane', 'workaxis'):
            state.setdefault('workplanes', {})[feature['id']] = resolve(params, scope)
        return state  # construction data, no solid yet
    raise ValueError('Unsupported feature type: ' + str(kind))


def brep_of(shape):
    stream = io.BytesIO()
    if not shape.exportBrep(stream):
        raise ValueError('B-rep serialization failed in the rebuild cache.')
    return base64.b64encode(stream.getvalue()).decode('ascii')


def encode_state(state):
    bodies = [{'name': body['name'], 'brep': brep_of(body['shape']),
               'faceIds': body['faceIds'], 'edgeIds': body['edgeIds'],
               'faceFps': body['faceFps'], 'edgeFps': body['edgeFps']} for body in state['bodies']]
    tools = [{'id': key, 'brep': brep_of(shape)} for key, shape in state.get('tools', {}).items()]
    return {'version': CACHE_VERSION, 'bodies': bodies, 'tools': tools,
            'workplanes': state.get('workplanes', {}), 'status': state.get('lastStatus')}


def decode_state(data):
    if not isinstance(data, dict) or data.get('version') != CACHE_VERSION or not isinstance(data.get('bodies'), list):
        raise ValueError('Invalid rebuild cache entry.')
    bodies = []
    for item in data['bodies']:
        shape = N.read_shape({'provider': 'OCCT', 'brep': item['brep']})
        bodies.append({'name': item['name'], 'shape': shape, 'faceIds': item['faceIds'],
                       'edgeIds': item['edgeIds'], 'faceFps': item['faceFps'], 'edgeFps': item['edgeFps']})
    tools = {}
    for item in data.get('tools', []):
        tools[item['id']] = N.read_shape({'provider': 'OCCT', 'brep': item['brep']})
    state = {'bodies': bodies, 'tools': tools, 'workplanes': data.get('workplanes', {})}
    if data.get('status'):
        state['lastStatus'] = data['status']
    return state


class StateCache:
    """Prefix cache keyed by chained feature-list hashes, in memory and on disk."""

    def __init__(self, enabled=True):
        self.enabled = enabled
        self.memory = {}
        cache = os.environ.get('AXION_PART_CACHE')
        self.directory = Path(cache or str(Path(tempfile.gettempdir()) / 'axion-part-cache'))

    def file(self, digest):
        return self.directory / (digest + '.json')

    def get(self, digest):
        data = self.memory.get(digest)
        if data is None and self.enabled:
            try:
                data = json.loads(self.file(digest).read_text(encoding='utf-8'))
            except (OSError, ValueError):
                return None
        if data is None:
            return None
        try:
            return decode_state(data)
        except (ValueError, KeyError, TypeError):
            return None

    def put(self, digest, state):
        data = encode_state(state)
        self.memory[digest] = data
        if len(self.memory) > MAX_CACHE_ENTRIES:
            self.memory.pop(next(iter(self.memory)))
        if not self.enabled:
            return
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            self.file(digest).write_text(json.dumps(data), encoding='utf-8')
            files = sorted(self.directory.glob('*.json'), key=lambda path: path.stat().st_mtime_ns)
            for path in files[:-MAX_CACHE_ENTRIES]:
                path.unlink(missing_ok=True)
        except OSError:
            pass  # A read-only temp directory must not break rebuilding.

    def longest_prefix(self, digests):
        index, state = 0, None
        for position, digest in enumerate(digests):
            cached = self.get(digest)
            if cached is None:
                if position == 0:
                    continue  # The empty root state need not be materialized.
                break
            index, state = position, cached
        return index, state


def pack_body(body, tolerance):
    packed = N.pack(body['shape'], tolerance)
    for row, identifier, fingerprint in zip(packed['faces'], body['faceIds'], body['faceFps'], strict=False):
        row['id'], row['fingerprint'] = identifier, fingerprint
    for row, identifier, fingerprint in zip(packed['edges'], body['edgeIds'], body['edgeFps'], strict=False):
        row['id'], row['fingerprint'] = identifier, fingerprint
    packed['faceIds'], packed['edgeIds'] = body['faceIds'], body['edgeIds']
    packed['name'], packed['bodyId'] = body['name'], body['name']
    return packed


def validate_part(part):
    if not isinstance(part, dict) or part.get('version', PART_VERSION) != PART_VERSION:
        raise ValueError('Unsupported part document version.')
    features = part.get('features', [])
    if not isinstance(features, list) or len(features) > MAX_FEATURES:
        raise ValueError(f'A part accepts at most {MAX_FEATURES} features.')
    seen = set()
    for feature in features:
        if not isinstance(feature, dict) or not isinstance(feature.get('id'), str) or not feature['id']:
            raise ValueError('Every feature needs a non-empty string id.')
        if feature['id'] in seen:
            raise ValueError('Duplicate feature id: ' + feature['id'])
        seen.add(feature['id'])
        if not isinstance(feature.get('type'), str) or 'suppressed' in feature and not isinstance(feature['suppressed'], bool):
            raise ValueError('Invalid feature type or suppression flag.')
        if 'params' in feature and not isinstance(feature['params'], dict):
            raise ValueError('Feature params must be an object.')
    rollback = part.get('rollbackIndex')
    if rollback is not None and (isinstance(rollback, bool) or not isinstance(rollback, int) or not 0 <= rollback <= len(features)):
        raise ValueError('Invalid rollbackIndex.')
    return features, rollback


def rebuild(part, tolerance=0.1, use_cache=True):
    """Rebuild all bodies from the feature list, reusing the longest cached prefix."""
    features, rollback = validate_part(part)
    tolerance = N.num(tolerance, 'display tolerance', 0.001, 1000)
    normalized = S.hoist_dimensions(part)
    sketches = normalized['sketches']
    scope = parameters(normalized['parameters'])
    limit = len(features) if rollback is None else rollback
    hashes = [hashlib.sha256(('part-v' + str(PART_VERSION)).encode('utf-8')).hexdigest()]
    for feature in features:
        # The hash uses *resolved* parameters: a dimension change invalidates
        # the first feature that depends on it, not the whole part.
        try:
            signature = resolve(feature, scope)
            if isinstance(signature, dict) and isinstance(signature.get('params'), dict) and 'sketch' in signature['params']:
                identifier = signature['params']['sketch']
                try:
                    related = resolve(S.find_sketch(sketches, identifier), scope)
                except Exception:
                    related = identifier
                signature = dict(signature)
                signature['params'] = dict(signature['params'])
                signature['params']['_sketch'] = related
        except Exception:
            signature = feature
        hashes.append(chained(hashes[-1], signature))
    cache = StateCache(use_cache)
    start, state = cache.longest_prefix(hashes[:limit + 1]) if use_cache else (0, None)
    if state is None:
        state = {'bodies': [], 'tools': {}, 'workplanes': {}}
    reports = []
    for index in range(start):
        feature = features[index]
        cached = cache.get(hashes[index + 1])
        status = cached.get('lastStatus') if cached else None
        if not isinstance(status, dict):
            status = {'id': feature['id'], 'type': feature['type'],
                      'name': feature.get('name') or feature['id'],
                      'status': 'skipped' if feature.get('suppressed') else 'built'}
            if feature.get('suppressed'):
                status['error'] = 'Feature is suppressed.'
        reports.append(status)
    sketch_states = {}
    for index in range(start, limit):
        feature = features[index]
        item = {'id': feature['id'], 'type': feature['type'],
                'name': feature.get('name') or feature['id'], 'status': 'built'}
        raw_params = feature.get('params') or {}
        if isinstance(raw_params, dict) and isinstance(raw_params.get('sketch'), str):
            sketch_states.setdefault(raw_params['sketch'], {'bodies': list(state['bodies']),
                                                             'tools': dict(state.get('tools', {})),
                                                             'workplanes': dict(state.get('workplanes', {}))})
        if feature.get('suppressed'):
            item['status'] = 'skipped'
            item['error'] = 'Feature is suppressed.'
        else:
            try:
                state = apply_feature(state, feature, scope, sketches)
            except Exception as exc:
                item['status'] = 'error'
                item['error'] = (str(exc) or type(exc).__name__)[:MAX_REF_LENGTH]
        reports.append(item)
        state['lastStatus'] = dict(item)
        try:
            cache.put(hashes[index + 1], state)
        except Exception as exc:
            reports[-1]['warnings'] = ['Cache write failed: ' + (str(exc) or type(exc).__name__)[:200]]
    for feature in features[limit:]:
        reports.append({'id': feature['id'], 'type': feature['type'],
                        'name': feature.get('name') or feature['id'], 'status': 'rollback',
                        'error': 'After the end-of-part marker.'})
    sketch_report = []
    for sketch in sketches:
        item = {'id': sketch['id'], 'name': sketch.get('name') or sketch['id'],
                'plane': sketch.get('plane', {'type': 'xy'}), 'status': 'ok'}
        try:
            def evaluate(value):
                return resolve(value, scope)
            context = sketch_states.get(sketch['id'], state)
            profiles = S.profiles_for(sketch['id'], sketches, scope, context, evaluate)
            frame = S.plane_frame(evaluate(sketch.get('plane', {'type': 'xy'})), context)
            item['profiles'] = [{'outer': profile['outer'], 'holes': profile['holes'],
                                 'area': profile['area'], 'entities': profile['entities']}
                                for profile in profiles]
            item['projected'] = S.projected_geometry(evaluate(sketch), frame, context, evaluate)
        except Exception as exc:
            item['status'] = 'error'
            item['error'] = (str(exc) or type(exc).__name__)[:MAX_REF_LENGTH]
        sketch_report.append(item)
    return {'version': PART_VERSION, 'hash': hashes[limit], 'cachedFrom': start,
            'bodies': [pack_body(body, tolerance) for body in state['bodies']],
            'features': reports, 'parameters': dict(sorted(scope.items())),
            'sketches': sketch_report, 'rollbackIndex': rollback}
