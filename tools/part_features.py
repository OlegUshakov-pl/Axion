#!/usr/bin/env python3
"""Small OCP feature builders for KestrelCAD parts.

Sweep/loft ideas adapted from InventCraft (MIT, Copyright (c) 2026 SIA IITEG),
datum/core/kernel.py sweep_h/loft_h and datum/core/features.py
SweepFeature/LoftFeature. Re-implemented for KestrelCAD's CadQuery/OCP engine
and bounded JSON profile format; no InventCraft GUI/drawing code is used.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kernel as N
import part_sketch as S

MAX_SECTIONS = 64


def _profile_index(value, count):
    index = value
    if isinstance(value, float) and value.is_integer():
        index = int(value)
    elif isinstance(value, str) and value.strip().isdigit():
        index = int(value.strip())
    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < count:
        raise ValueError('Sketch profile index is out of range.')
    return index


def _profile(profiles, index):
    profile = profiles[_profile_index(index, len(profiles))]
    return profile


def _face(profile):
    import cadquery as cq
    outer = N.wire(profile['outer'])
    holes = [N.wire(hole) for hole in profile.get('holes', [])]
    face = cq.Face.makeFromWires(outer, holes)
    return N.checked(face)


def _profiles_for(sketch_id, sketches, scope, state, resolve, index=0):
    profiles = S.profiles_for(sketch_id, sketches, scope, state, resolve)
    return _profile(profiles, index)


def _sketch_frame(sketch, state, resolve):
    return S.plane_frame(resolve(sketch.get('plane', {'type': 'xy'})), state)


def _path_wire(sketch, sketches, scope, state, resolve):
    """Sweep path: open chain, closed profile or a single circle/arc.

    Supports connected LINE/POLYLINE/ARC/CIRCLE entities in one sketch. Unlike
    profile extraction this deliberately does not require a closed region.
    """
    import cadquery as cq
    sketch = S.find_sketch(sketches, sketch['id'])
    sketch = resolve(sketch)
    frame = _sketch_frame(sketch, state, resolve)
    edges = []
    segments = []
    for entity in sketch.get('entities', []):
        segments.extend(S.entity_segments(entity, frame))
    if not segments:
        raise ValueError('Path sketch has no usable curve geometry.')
    for segment in segments:
        if segment['kind'] == 'circle':
            center = cq.Vector(*S.to_world(segment['center'] + [0], frame))
            wire = N.wire({'type': 'circle', 'center': [center.x, center.y, center.z],
                           'radius': segment['radius'], 'normal': frame['normal'],
                           'xdir': frame['x']})
            edges.extend(wire.Edges())
            continue
        a = cq.Vector(*S.to_world(segment['a'] + [0], frame))
        b = cq.Vector(*S.to_world(segment['b'] + [0], frame))
        if (b - a).Length < 1e-9:
            raise ValueError('Path contains a zero-length segment.')
        wire = N.wire({'type': 'polyline', 'points': [[a.x, a.y, a.z], [b.x, b.y, b.z]],
                       'bulges': [segment.get('bulge', 0.0)], 'normal': frame['normal']}, closed=False)
        edges.extend(wire.Edges())
    wire = cq.Wire.assembleEdges(edges)
    if wire.isNull() or not wire.isValid():
        raise ValueError('Path sketch does not form a valid wire.')
    return wire


def sweep(params, sketches, scope, state, resolve):
    """Sweep a closed profile along a path sketch; returns a native solid."""
    import cadquery as cq
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe
    profile_sketch = params.get('sketch')
    path_sketch = params.get('pathSketch') or params.get('path')
    if not profile_sketch:
        raise ValueError('Sweep needs a profile sketch.')
    if not path_sketch:
        raise ValueError('Sweep needs a path sketch.')
    profile = _profiles_for(profile_sketch, sketches, scope, state, resolve, params.get('profile', 0))
    face = _face(profile)
    path_sketch_row = S.find_sketch(sketches, path_sketch)
    path = _path_wire(path_sketch_row, sketches, scope, state, resolve)
    mk = BRepOffsetAPI_MakePipe(path.wrapped, face.wrapped)
    mk.Build()
    if not mk.IsDone():
        raise ValueError('Sweep failed.')
    tool = N.checked(cq.Shape.cast(mk.Shape()))
    if not tool.Solids():
        raise ValueError('Sweep did not make a solid; profile must be closed and path must not break the shape.')
    return tool


def _section(spec, default_sketch, default_profile, sketches, scope, state, resolve):
    if isinstance(spec, str):
        sketch_id, index = spec, default_profile
    elif isinstance(spec, dict):
        sketch_id = spec.get('sketch') or spec.get('sketch_id') or default_sketch
        index = spec.get('profile', default_profile)
    else:
        sketch_id, index = default_sketch, default_profile
    profile = _profiles_for(sketch_id, sketches, scope, state, resolve, index)
    return N.wire(profile['outer'])


def _section_sketch(spec, default):
    if isinstance(spec, str):
        return spec
    if isinstance(spec, dict):
        return spec.get('sketch') or spec.get('sketch_id') or default
    return default


def _sections(params, sketches, scope, state, resolve):
    import cadquery as cq
    from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
    from OCP.TopoDS import TopoDS
    first = params.get('sketch')
    if not first:
        raise ValueError('Loft needs at least two sketch profiles.')
    sections = params.get('sections') or []
    if isinstance(sections, str):
        sections = [item.strip() for item in sections.split(',') if item.strip()]
    if not isinstance(sections, list) or len(sections) < 1:
        raise ValueError('Loft needs at least two sketch profiles.')
    # `sections` may contain only additional sections, or a full ordered list.
    if _section_sketch(sections[0], first) == first:
        ordered = sections
    else:
        ordered = [{'sketch': first, 'profile': params.get('profile', 0)}] + sections
    if len(ordered) < 2:
        raise ValueError('Loft needs at least two sketch profiles.')
    if len(ordered) > MAX_SECTIONS:
        raise ValueError('At most ' + str(MAX_SECTIONS) + ' loft sections are allowed.')
    default_profile = params.get('profile', 0)
    wires = [_section(spec, first, default_profile, sketches, scope, state, resolve) for spec in ordered]
    solid = _flag(params.get('closed', not _flag(params.get('surface', False))))
    ruled = _flag(params.get('ruled', False))
    mk = BRepOffsetAPI_ThruSections(solid, ruled, 1e-6)
    for wire in wires:
        mk.AddWire(TopoDS.Wire_s(wire.wrapped))
    mk.Build()
    if not mk.IsDone():
        raise ValueError('Loft failed.')
    tool = N.checked(cq.Shape.cast(mk.Shape()))
    if solid and not tool.Solids():
        raise ValueError('Loft did not make a solid; sections must be closed, clean, flat and compatible.')
    return tool


def _flag(value):
    if isinstance(value, str):
        return value.strip().lower() in ('1', 'true', 'yes', 'on')
    return bool(value)


def loft(params, sketches, scope, state, resolve):
    """Loft through at least two sketch profiles; `ruled` keeps planar spans."""
    return _sections(params, sketches, scope, state, resolve)
