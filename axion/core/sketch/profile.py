"""Core sketch profile validation (Sprint 1, section 3.4).

Validate that a set of sketch entities forms a usable closed profile before any
Extrude / Revolve / Hole runs. This is a *core*, kernel-independent check; the
geometry kernel still does its own validation. It deliberately fails locally
with a precise location instead of a generic "Rebuild failed".

Scope (explicit, not silently partial):
- Entity types handled here: ``LINE``, ``POLYLINE`` (open + ``closed``) and
  ``CIRCLE``. ``construction`` entities are ignored. A construction entity is
  never part of a profile.
- Closed-loop detection on straight edges + standalone circles.
- ``not-closed`` gap detection on dangling endpoints, with gap location and the
  nearest other endpoint.
- Self-intersection detection among **straight** edges (proper + collinear
  overlap), reported with the intersection point.
- Dangling endpoints, duplicate segments / duplicate entities, zero-length
  (degenerate) edges.
- Multi-loop handling: ``allow_multiple`` controls whether more than one closed
  loop is accepted (Extrude with holes allows it; Revolve rejects it).

Not handled here (defer to the kernel, tracked separately in Sprint 1):
- ``ARC`` / ``SPLINE`` curved-boundary loops and curve<->edge intersection.
- Circle<->edge / circle<->circle intersection.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

from axion.core.errors import ValidationError

Point = tuple[float, float]

STRAIGHT_TYPES = frozenset({"LINE", "POLYLINE"})
SUPPORTED_TYPES = STRAIGHT_TYPES | {"CIRCLE"}


@dataclass
class ProfileError:
    """One precise profile problem."""

    code: str
    message: str
    location: Point | None = None
    nearest: Point | None = None
    entity_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "message": self.message,
            "location": list(self.location) if self.location is not None else None,
            "nearest": list(self.nearest) if self.nearest is not None else None,
            "entityIds": list(self.entity_ids),
        }


@dataclass
class ProfileLoop:
    """One detected closed loop."""

    entity_ids: list[str]
    kind: str  # "closed" (straight network) | "closed-polyline" | "circle"

    def to_dict(self) -> dict:
        return {"entityIds": list(self.entity_ids), "kind": self.kind}


@dataclass
class ProfileValidation:
    """Result of :func:`validate_profile`."""

    ok: bool
    loops: list[ProfileLoop] = field(default_factory=list)
    errors: list[ProfileError] = field(default_factory=list)

    @property
    def loops_count(self) -> int:
        return len(self.loops)

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "loops": [loop.to_dict() for loop in self.loops],
            "errors": [err.to_dict() for err in self.errors],
        }


# --------------------------------------------------------------------- helpers
def _point2(value: object) -> Point:
    try:
        x = float(value[0]); y = float(value[1])  # type: ignore[index]
    except (TypeError, ValueError, IndexError, KeyError) as error:
        raise ValidationError("Profile point must be [x, y].") from error
    if not (math.isfinite(x) and math.isfinite(y)):
        raise ValidationError("Profile point must contain finite numbers.")
    return (x, y)


def _quantize(p: Point, tol: float) -> tuple[int, int]:
    return (round(p[0] / tol), round(p[1] / tol))


def _dist(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _cross(ax: float, ay: float, bx: float, by: float) -> float:
    return ax * by - ay * bx


def _fmt(p: Point) -> str:
    return f"({p[0]:.6g}, {p[1]:.6g})"


# ------------------------------------------------------------- segment model
@dataclass
class _Segment:
    a: Point
    b: Point
    entity_id: str
    edge_index: int

    def length(self) -> float:
        return _dist(self.a, self.b)


@dataclass
class _Circle:
    center: Point
    radius: float
    entity_id: str


def _collect(entities: object, tol: float) -> tuple[list[_Segment], list[_Circle], list[ProfileError]]:
    """Extract straight segments, circles and per-entity problems.

    Accepts ``SketchEntity`` instances or plain mappings. Unsupported entity
    types and malformed geometry raise ``ValidationError`` (fail visibly) rather
    than being silently skipped; construction entities are skipped on purpose.
    """
    if not isinstance(entities, (list, tuple)):
        raise ValidationError("Profile entities must be a list.")

    segments: list[_Segment] = []
    circles: list[_Circle] = []
    errors: list[ProfileError] = []
    seen_entity_ids: set[str] = set()
    seen_segments: dict[tuple, str] = {}

    for raw in entities:
        if hasattr(raw, "to_dict"):
            ent = raw.to_dict()
        elif isinstance(raw, Mapping):
            ent = dict(raw)
        else:
            raise ValidationError("Sketch entity must be an object.")

        if ent.get("construction"):
            continue

        etype = str(ent.get("type", "")).upper()
        entity_id = str(ent.get("id") or f"entity-{len(seen_entity_ids)}")

        if entity_id in seen_entity_ids:
            errors.append(ProfileError(
                code="duplicate",
                message=f"Duplicate entity id {entity_id!r}.",
                entity_ids=[entity_id],
            ))
            continue
        seen_entity_ids.add(entity_id)

        if etype not in SUPPORTED_TYPES:
            raise ValidationError(
                f"Profile validation does not support entity type {etype!r} "
                f"for entity {entity_id!r}; supported: {sorted(SUPPORTED_TYPES)}."
            )

        if etype == "CIRCLE":
            center = _point2(ent.get("center", [0, 0]))
            radius = float(ent.get("radius", 0.0))
            if not math.isfinite(radius) or radius <= 0:
                raise ValidationError(f"CIRCLE {entity_id!r} requires a positive finite radius.")
            circles.append(_Circle(center=center, radius=radius, entity_id=entity_id))
            continue

        # Straight edges.
        if etype == "LINE":
            pts = [_point2(p) for p in (ent.get("points") or [])]
            if len(pts) < 2:
                raise ValidationError(f"LINE {entity_id!r} requires two points.")
            edges = [(pts[0], pts[1])]
        else:  # POLYLINE
            pts = [_point2(p) for p in (ent.get("points") or [])]
            if len(pts) < 2:
                raise ValidationError(f"POLYLINE {entity_id!r} requires at least two points.")
            edges = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
            if ent.get("closed"):
                edges.append((pts[-1], pts[0]))

        for edge_index, (a, b) in enumerate(edges):
            seg = _Segment(a=a, b=b, entity_id=entity_id, edge_index=edge_index)
            if seg.length() <= tol:
                errors.append(ProfileError(
                    code="degenerate",
                    message=f"Zero-length edge at {_fmt(a)}.",
                    location=a, entity_ids=[entity_id],
                ))
                continue
            key = _segment_key(a, b, tol)
            if key in seen_segments:
                errors.append(ProfileError(
                    code="duplicate",
                    message=f"Duplicate edge at {_fmt(a)}.",
                    location=a, entity_ids=[entity_id, seen_segments[key]],
                ))
                continue
            seen_segments[key] = entity_id
            segments.append(seg)

    return segments, circles, errors


def _segment_key(a: Point, b: Point, tol: float) -> tuple:
    qa = _quantize(a, tol)
    qb = _quantize(b, tol)
    return (qa, qb) if qa <= qb else (qb, qa)


# ---------------------------------------------------------- intersection math
def _segments_intersect(s1: _Segment, s2: _Segment, tol: float) -> Point | None:
    """Return an intersection point for two straight segments, or None.

    Handles proper crossings, endpoint touches and collinear overlap. Segments
    that merely share an endpoint are reported at that shared point; callers
    filter adjacency.
    """
    p1, p2 = s1.a, s1.b
    p3, p4 = s2.a, s2.b
    d1 = (p2[0] - p1[0], p2[1] - p1[1])
    d2 = (p4[0] - p3[0], p4[1] - p3[1])
    denom = _cross(d1[0], d1[1], d2[0], d2[1])
    r = (p3[0] - p1[0], p3[1] - p1[1])

    if abs(denom) > tol * tol:
        t = _cross(r[0], r[1], d2[0], d2[1]) / denom
        u = _cross(r[0], r[1], d1[0], d1[1]) / denom
        if -tol <= t <= 1 + tol and -tol <= u <= 1 + tol:
            return (p1[0] + t * d1[0], p1[1] + t * d1[1])
        return None

    # Parallel: collinear check.
    if abs(_cross(r[0], r[1], d1[0], d1[1])) > tol * max(1.0, _dist(p1, p2)):
        return None
    # Collinear overlap -> pick an overlapping endpoint.
    def on(p: Point, s: _Segment) -> bool:
        return (min(s.a[0], s.b[0]) - tol <= p[0] <= max(s.a[0], s.b[0]) + tol
                and min(s.a[1], s.b[1]) - tol <= p[1] <= max(s.a[1], s.b[1]) + tol)
    for p in (p3, p4):
        if on(p, s1):
            return p
    for p in (p1, p2):
        if on(p, s2):
            return p
    return None


def _shares_endpoint(s1: _Segment, s2: _Segment, tol: float) -> bool:
    for p in (s1.a, s1.b):
        for q in (s2.a, s2.b):
            if _dist(p, q) <= tol:
                return True
    return False


# ------------------------------------------------------------- loop assembly
def _components(segments: list[_Segment], tol: float) -> list[list[_Segment]]:
    """Group straight segments into connected components by shared endpoints."""
    parent: list[int] = list(range(len(segments)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj

    # Bucket endpoints to find shared vertices.
    buckets: dict[tuple[int, int], list[int]] = {}
    for idx, seg in enumerate(segments):
        for p in (seg.a, seg.b):
            buckets.setdefault(_quantize(p, tol), []).append(idx)
    for indices in buckets.values():
        for other in indices[1:]:
            union(indices[0], other)

    groups: dict[int, list[_Segment]] = {}
    for idx, seg in enumerate(segments):
        groups.setdefault(find(idx), []).append(seg)
    return list(groups.values())


def _component_closed(component: list[_Segment], tol: float) -> bool:
    """Closed iff every vertex has degree >= 2 (no dangling endpoint)."""
    degree: dict[tuple[int, int], int] = {}
    for seg in component:
        for p in (seg.a, seg.b):
            degree[_quantize(p, tol)] = degree.get(_quantize(p, tol), 0) + 1
    if not degree:
        return False
    return all(d >= 2 for d in degree.values())


def _dangling(segments: list[_Segment], tol: float) -> list[Point]:
    degree: dict[tuple[int, int], int] = {}
    coord: dict[tuple[int, int], Point] = {}
    for seg in segments:
        for p in (seg.a, seg.b):
            key = _quantize(p, tol)
            degree[key] = degree.get(key, 0) + 1
            coord[key] = p
    return [coord[k] for k, d in degree.items() if d == 1]


def _nearest(p: Point, candidates: list[Point], exclude_tol: float) -> Point | None:
    best = None
    best_d = math.inf
    for q in candidates:
        if _dist(p, q) <= exclude_tol:
            continue
        d = _dist(p, q)
        if d < best_d:
            best_d = d
            best = q
    return best


# -------------------------------------------------------------------- public
def validate_profile(
    entities: object,
    *,
    allow_multiple: bool = True,
    tol: float = 1e-7,
) -> ProfileValidation:
    """Validate that ``entities`` form closed profile loop(s).

    Returns a :class:`ProfileValidation`; never mutates input. ``ok`` is True
    only when there are no errors and at least one closed loop. When
    ``allow_multiple`` is False, more than one closed loop is an error
    (e.g. Revolve, unlike Extrude-with-holes).
    """
    if tol <= 0 or not math.isfinite(tol):
        raise ValidationError("Profile tolerance must be a positive finite number.")

    segments, circles, errors = _collect(entities, tol)

    # Closed standalone circles are loops.
    loops: list[ProfileLoop] = [ProfileLoop(entity_ids=[c.entity_id], kind="circle") for c in circles]

    # Closed polylines / straight networks.
    # A 'closed-polyline' is reconstructed inside _collect; we re-detect kind
    # from entity ids here only for labeling; correctness comes from geometry.
    for component in _components(segments, tol):
        if _component_closed(component, tol):
            entity_ids = sorted({seg.entity_id for seg in component})
            kind = "closed-polyline" if len(component) >= 3 and len(entity_ids) == 1 else "closed"
            loops.append(ProfileLoop(entity_ids=entity_ids, kind=kind))
        # dangling reported globally below

    # Self-intersection among straight edges (non-adjacent, not shared endpoint).
    n = len(segments)
    for i in range(n):
        for j in range(i + 1, n):
            s1, s2 = segments[i], segments[j]
            if s1.entity_id == s2.entity_id:
                # Within one polyline, only adjacent edges share endpoints;
                # non-adjacent edges of the same entity may self-intersect.
                if _shares_endpoint(s1, s2, tol):
                    continue
            elif _shares_endpoint(s1, s2, tol):
                continue
            hit = _segments_intersect(s1, s2, tol)
            if hit is not None and not _shares_endpoint(s1, s2, tol):
                errors.append(ProfileError(
                    code="self-intersection",
                    message=f"Self-intersection at {_fmt(hit)}.",
                    location=hit, entity_ids=sorted({s1.entity_id, s2.entity_id}),
                ))

    # Dangling endpoints / not-closed gap.
    dangling = _dangling(segments, tol)
    if dangling and not loops:
        # Whole profile open.
        for p in dangling:
            nearest = _nearest(p, dangling + [q for s in segments for q in (s.a, s.b)], tol)
            errors.append(ProfileError(
                code="not-closed",
                message=f"Profile not closed at {_fmt(p)}.",
                location=p, nearest=nearest,
            ))
    elif dangling:
        # Mixed: closed loop(s) plus dangling geometry.
        for p in dangling:
            nearest = _nearest(p, [q for s in segments for q in (s.a, s.b)], tol)
            errors.append(ProfileError(
                code="dangling",
                message=f"Dangling endpoint at {_fmt(p)}.",
                location=p, nearest=nearest,
            ))

    if not loops and not errors:
        errors.append(ProfileError(code="empty", message="Profile is empty; no closed loop found."))

    if not allow_multiple and len(loops) > 1:
        errors.append(ProfileError(
            code="multiple-loops",
            message=f"Multiple loops ({len(loops)}) not allowed here; expected a single closed loop.",
        ))

    return ProfileValidation(ok=bool(loops) and not errors, loops=loops, errors=errors)
