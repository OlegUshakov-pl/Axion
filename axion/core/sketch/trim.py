"""Sketch split / trim (Sprint 1, section 3.5).

Core, kernel-independent splitting of straight segments. Scope (explicit):

- :func:`split_line` -> split a segment at parameter ``t in (0, 1)``.
- :func:`split_line_at_point` -> project a point onto the line and split there
  (point must project onto the segment interior).
- :func:`trim_line` -> remove a middle span, returning the kept outer piece(s).
  Spans are given as sorted parameters ``0 <= t0 < t1 <= 1``; endpoints are
  inclusive-trimmed. ``keep`` selects which side(s) to keep.
- :func:`trim_line_by_cutters` -> split a segment at its intersections with
  straight ``cutters`` (reuses :func:`_segments_intersect`) and keep the piece
  containing ``keep_at`` (a parameter in [0, 1]); other pieces are trimmed.

Not implemented here (tracked separately): full trim for CIRCLE/ARC/SPLINE,
trim-aware profile rebuilding, sketch fillet/chamfer, pattern, mirror,
projected geometry, sketch-on-face. The JS suite already has richer
``trim-polyline`` / ``trim-spline``; core scopes straight LINE + POLYLINE.
``split_polyline_at_cutters`` splits a POLYLINE into pieces at intersections
(does not remove trimmed spans; which pieces to keep is caller-level).
"""
from __future__ import annotations

import math

from axion.core.errors import ValidationError
from axion.core.sketch.profile import _segments_intersect, _Segment

Point = tuple[float, float]
_EPS = 1e-9


def _p(value: object) -> Point:
    try:
        x = float(value[0]); y = float(value[1])  # type: ignore[index]
    except (TypeError, ValueError, IndexError, KeyError) as error:
        raise ValidationError("Point must be [x, y].") from error
    if not (math.isfinite(x) and math.isfinite(y)):
        raise ValidationError("Point must contain finite numbers.")
    return (x, y)


def _lerp(a: Point, b: Point, t: float) -> Point:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def split_line(a: object, b: object, t: object) -> tuple[tuple[Point, Point], tuple[Point, Point]]:
    """Split segment ``a->b`` at parameter ``t in (0,1)`` into two segments."""
    pa, pb = _p(a), _p(b)
    try:
        tt = float(t)  # type: ignore[arg-type]
    except (TypeError, ValueError) as error:
        raise ValidationError("Split parameter must be a number.") from error
    if not math.isfinite(tt) or not (0.0 < tt < 1.0):
        raise ValidationError("Split parameter must be in (0, 1).")
    if math.hypot(pb[0] - pa[0], pb[1] - pa[1]) <= _EPS:
        raise ValidationError("Cannot split a zero-length segment.")
    p = _lerp(pa, pb, tt)
    return ((pa, p), (p, pb))


def _project_t(a: Point, b: Point, point: Point) -> float:
    dx = b[0] - a[0]; dy = b[1] - a[1]
    length2 = dx * dx + dy * dy
    if length2 <= _EPS:
        raise ValidationError("Cannot split a zero-length segment.")
    return ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / length2


def split_line_at_point(a: object, b: object, point: object) -> tuple[tuple[Point, Point], tuple[Point, Point]]:
    """Project ``point`` onto the line and split; must land in segment interior."""
    pa, pb, pp = _p(a), _p(b), _p(point)
    t = _project_t(pa, pb, pp)
    if not (0.0 < t < 1.0):
        raise ValidationError("Point does not project onto the segment interior.")
    return split_line(pa, pb, t)


def trim_line(a: object, b: object, t0: object, t1: object, *, keep: str = "outer") -> list[tuple[Point, Point]]:
    """Remove middle span ``[t0, t1]`` (sorted params, 0<=t0<t1<=1).

    ``keep``:
    - ``"outer"`` (default): keep both outer pieces (may return one or two).
    - ``"left"``: keep only ``[0, t0]``.
    - ``"right"``: keep only ``[t1, 1]``.
    """
    pa, pb = _p(a), _p(b)
    try:
        lo = float(t0); hi = float(t1)  # type: ignore[arg-type]
    except (TypeError, ValueError) as error:
        raise ValidationError("Trim parameters must be numbers.") from error
    if not (math.isfinite(lo) and math.isfinite(hi)):
        raise ValidationError("Trim parameters must be finite.")
    if not (0.0 <= lo < hi <= 1.0):
        raise ValidationError("Trim span must satisfy 0 <= t0 < t1 <= 1.")
    if keep not in ("outer", "left", "right"):
        raise ValidationError(f"Unknown trim keep mode: {keep!r}.")
    if math.hypot(pb[0] - pa[0], pb[1] - pa[1]) <= _EPS:
        raise ValidationError("Cannot trim a zero-length segment.")

    pieces: list[tuple[Point, Point]] = []
    left = (pa, _lerp(pa, pb, lo)) if lo > _EPS else None
    right = (_lerp(pa, pb, hi), pb) if hi < 1.0 - _EPS else None

    if keep in ("outer", "left") and left is not None:
        pieces.append(left)
    if keep in ("outer", "right") and right is not None:
        pieces.append(right)
    return pieces


def split_polyline_at_cutters(points: list, cutters: list, *, closed: bool = False) -> list[list[Point]]:
    """Split a POLYLINE into separate polyline pieces at straight intersections.

    Returns ordered pieces (each a list of points). Every intersection with
    ``cutters`` splits the polyline; no trimmed span is removed here (which
    pieces to keep is caller-level; see :func:`trim_line_by_cutters` for
    straight lines). Does not mutate input.
    """
    if not isinstance(points, (list, tuple)) or len(points) < 2:
        raise ValidationError("Polyline needs at least two points.")
    pts = [_p(p) for p in points]
    n = len(pts)
    edges: list[tuple[Point, Point]] = [(pts[i], pts[i + 1]) for i in range(n - 1)]
    if closed:
        edges.append((pts[-1], pts[0]))
    cutter_segs = _cutter_segments(cutters)

    pieces: list[list[Point]] = []
    current: list[Point] = [edges[0][0]] if edges else []
    for a, b in edges:
        if (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 <= _EPS:
            continue
        cuts = [0.0, 1.0]
        base = _Segment(a=a, b=b, entity_id="_pl", edge_index=0)
        for c0, c1 in cutter_segs:
            hit = _segments_intersect(base, _Segment(a=c0, b=c1, entity_id="_c", edge_index=0), _EPS)
            if hit is not None:
                t = _project_t(a, b, hit)
                if _EPS < t < 1.0 - _EPS:
                    cuts.append(t)
        cuts = sorted(set([0.0, 1.0, *(round(c, 12) for c in cuts)]))
        for i in range(len(cuts) - 1):
            lo, hi = cuts[i], cuts[i + 1]
            if hi - lo <= _EPS:
                continue
            p_lo = _lerp(a, b, lo); p_hi = _lerp(a, b, hi)
            if current[-1] != p_lo:
                if len(current) >= 2:
                    pieces.append(current)
                current = [p_lo]
            current.append(p_hi)
            if hi < 1.0 - _EPS:        # internal cut -> break into separate piece
                pieces.append(current)
                current = [p_hi]
    if len(current) >= 2:
        pieces.append(current)
    return [p for p in pieces if len(p) >= 2]


def _cutter_segments(cutters: list) -> list[tuple[Point, Point]]:
    out: list[tuple[Point, Point]] = []
    for cutter in cutters or []:
        try:
            c0 = _p(cutter[0]); c1 = _p(cutter[1])
        except (ValidationError, IndexError, TypeError, KeyError):
            raise ValidationError("Cutter must be a (point, point) pair.") from None
        out.append((c0, c1))
    return out


def trim_line_by_cutters(a: object, b: object, cutters: list, keep_at: object = 0.0) -> list[tuple[Point, Point]]:
    """Split ``a->b`` at intersections with straight ``cutters``; keep piece at ``keep_at``.

    ``cutters`` are ``(c0, c1)`` segment pairs. ``keep_at`` is a parameter in
    [0, 1] on ``a->b`` selecting which sub-segment to keep. Returns a single
    kept piece (possibly empty list if nothing remains at ``keep_at``).
    """
    pa, pb = _p(a), _p(b)
    if math.hypot(pb[0] - pa[0], pb[1] - pa[1]) <= _EPS:
        raise ValidationError("Cannot trim a zero-length segment.")
    try:
        keep_t = float(keep_at)  # type: ignore[arg-type]
    except (TypeError, ValueError) as error:
        raise ValidationError("keep_at must be a number.") from error
    if not math.isfinite(keep_t):
        raise ValidationError("keep_at must be finite.")
    keep_t = min(1.0, max(0.0, keep_t))

    base = _Segment(a=pa, b=pb, entity_id="_trim", edge_index=0)
    cuts = [0.0, 1.0]
    for cutter in cutters or []:
        try:
            c0 = _p(cutter[0]); c1 = _p(cutter[1])
        except (ValidationError, IndexError, TypeError, KeyError):
            raise ValidationError("Cutter must be a (point, point) pair.") from None
        other = _Segment(a=c0, b=c1, entity_id="_cutter", edge_index=0)
        hit = _segments_intersect(base, other, _EPS)
        if hit is not None:
            t = _project_t(pa, pb, hit)
            if _EPS < t < 1.0 - _EPS:
                cuts.append(t)
    cuts = sorted(set(round(c, 12) for c in cuts))
    cuts = [c for c in cuts if -_EPS <= c <= 1.0 + _EPS]
    cuts = [min(1.0, max(0.0, c)) for c in cuts]
    cuts = sorted(set([0.0, 1.0, *cuts]))

    # locate sub-segment containing keep_t
    for i in range(len(cuts) - 1):
        lo, hi = cuts[i], cuts[i + 1]
        if hi - lo <= _EPS:
            continue
        if lo - _EPS <= keep_t <= hi + _EPS:
            return [(_lerp(pa, pb, lo), _lerp(pa, pb, hi))]
    return []
