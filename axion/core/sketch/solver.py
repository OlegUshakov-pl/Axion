"""Bounded planar nonlinear constraint solver (pure Python port).

Faithful port of the frontend ``web/src/constraints.js`` core: safe expression
evaluation, parameter resolution with cycle detection, a Levenberg-Marquardt
solver with numeric Jacobian, rank / degrees-of-freedom analysis and atomic
application. Constraint solving never partially mutates geometry: a failed
solve leaves inputs untouched.

Currently operates on 2D sketch-local coordinates. Projection of 3D entities
onto a saved sketch plane (and conic rebinding) remains transitional via the
kernel; see ``docs/ARCHITECTURE.md``.
"""
from __future__ import annotations

import math
import re
from collections.abc import Mapping

from axion.core.errors import ValidationError

MAX_EXPRESSION_LENGTH = 512
MAX_EXPRESSION_TOKENS = 256
MAX_EXPRESSION_DEPTH = 48
MAX_PARAMETERS = 128
MAX_CONSTRAINTS = 256
MAX_SCALARS = 512
MAX_VARIABLES = 160
MAX_ITERATIONS = 200

FUNCTIONS = {
    "abs": abs, "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "asin": math.asin, "acos": math.acos, "atan": math.atan, "atan2": math.atan2,
    "min": min, "max": max, "pow": pow, "round": round, "floor": math.floor,
    "ceil": math.ceil, "hypot": math.hypot,
}
CONSTANTS = {"pi": math.pi, "e": math.e, "deg": math.pi / 180.0}

CONSTRAINT_TYPES = frozenset({
    "horizontal", "vertical", "coincident", "distance", "distance-x", "distance-y",
    "fixed", "fix-entity", "parallel", "perpendicular", "collinear", "equal",
    "concentric", "radius", "diameter", "angle", "tangent", "point-on-line",
    "point-on-circle", "midpoint", "symmetric", "smooth",
})
TYPE_ARITY = {name: count for name, count in {
    "horizontal": 1, "vertical": 1, "coincident": 2, "distance": 2, "distance-x": 2,
    "distance-y": 2, "fixed": 1, "fix-entity": 1, "parallel": 2, "perpendicular": 2,
    "collinear": 2, "equal": 2, "concentric": 2, "radius": 1, "diameter": 1,
    "angle": 2, "tangent": 2, "point-on-line": 2, "point-on-circle": 2,
    "midpoint": 2, "symmetric": 3, "smooth": 2,
}.items()}
REF_KEYS = ("a", "b", "c")
REF_POINTS = ("center", "position", "start", "end", "mid")

_TOKEN = re.compile(r"\s*(?:(\d+(?:\.\d*)?(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)|([A-Za-z][A-Za-z0-9_]*)|([+\-*/^(),]))")
_IDENTIFIER = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,47}$")


class SolveResult:
    def __init__(self, converged, status, variables, equations, rank,
                 degrees_of_freedom, redundant_equations, max_residual,
                 iterations, conflicts, solution=None):
        self.converged = converged
        self.status = status
        self.variables = variables
        self.equations = equations
        self.rank = rank
        self.degrees_of_freedom = degrees_of_freedom
        self.redundant_equations = redundant_equations
        self.max_residual = max_residual
        self.iterations = iterations
        self.conflicts = conflicts
        self.solution = solution or []

    def to_dict(self) -> dict:
        return {
            "converged": self.converged, "status": self.status, "variables": self.variables,
            "equations": self.equations, "rank": self.rank,
            "degreesOfFreedom": self.degrees_of_freedom,
            "redundantEquations": self.redundant_equations, "maxResidual": self.max_residual,
            "iterations": self.iterations, "conflicts": self.conflicts, "solution": self.solution,
        }


# ---------------------------------------------------------------- expressions
def _finite(value: float, label: str = "value") -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError("Invalid " + label)
    try:
        finite = math.isfinite(value)
    except (OverflowError, ValueError):
        finite = False
    if not finite or abs(value) > 1e12:
        raise ValidationError("Invalid " + label)
    return float(value)


def evaluate(source, lookup=lambda name: (_ for _ in ()).throw(ValidationError("Unknown parameter"))):
    """Evaluate a bounded arithmetic expression safely (no eval)."""
    if isinstance(source, bool):
        raise ValidationError("Invalid expression")
    if isinstance(source, (int, float)):
        return _finite(source)
    if not isinstance(source, str) or len(source) > MAX_EXPRESSION_LENGTH:
        raise ValidationError(f"Expression must contain at most {MAX_EXPRESSION_LENGTH} characters.")

    tokens: list = []
    pos = 0
    while pos < len(source):
        match = _TOKEN.match(source, pos)
        if not match:
            if not source[pos:].strip():
                break
            raise ValidationError("Invalid expression near " + source[pos:pos + 20])
        if match.group(1) is not None:
            tokens.append(("n", float(match.group(1))))
        else:
            tokens.append(match.group(2) or match.group(3))
        pos = match.end()
        if len(tokens) > MAX_EXPRESSION_TOKENS:
            raise ValidationError("Expression too complex.")

    at = 0
    depth = 0

    def parse(min_prec: int = 0) -> float:
        nonlocal at, depth
        depth += 1
        if depth > MAX_EXPRESSION_DEPTH:
            raise ValidationError("Expression nesting limit.")
        token = tokens[at] if at < len(tokens) else None
        at += 1
        if token in ("+", "-"):
            value = parse(3)
            if token == "-":
                value = -value
        elif token == "(":
            value = parse()
            if at >= len(tokens) or tokens[at] != ")":
                raise ValidationError("Missing closing parenthesis.")
            at += 1
        elif isinstance(token, tuple) and token[0] == "n":
            value = token[1]
        elif isinstance(token, str) and token[:1].isalpha():
            if at < len(tokens) and tokens[at] == "(":
                if token not in FUNCTIONS:
                    raise ValidationError("Unknown function " + token)
                at += 1
                args = []
                if at < len(tokens) and tokens[at] != ")":
                    while True:
                        args.append(parse())
                        if len(args) > 16:
                            raise ValidationError("Too many function arguments.")
                        if at < len(tokens) and tokens[at] == ",":
                            at += 1
                            continue
                        break
                if at >= len(tokens) or tokens[at] != ")":
                    raise ValidationError("Missing closing parenthesis.")
                at += 1
                arity = 2 if token in ("atan2", "pow") else None if token in ("min", "max", "hypot") else 1
                if (arity is not None and len(args) != arity) or not args:
                    raise ValidationError("Wrong argument count for " + token)
                try:
                    value = FUNCTIONS[token](*args)
                except (ZeroDivisionError, OverflowError, ValueError) as exc:
                    raise ValidationError("Invalid expression result in " + token) from exc
            elif token in CONSTANTS:
                value = CONSTANTS[token]
            else:
                value = lookup(token)
        else:
            raise ValidationError("Expected number or parameter.")

        precedence = {"+": 1, "-": 1, "*": 2, "/": 2, "^": 4}
        while at < len(tokens):
            op = tokens[at]
            prec = precedence.get(op) if isinstance(op, str) else None
            if prec is None or prec < min_prec:
                break
            at += 1
            rhs = parse(prec + (0 if op == "^" else 1))
            if op == "+":
                value += rhs
            elif op == "-":
                value -= rhs
            elif op == "*":
                value *= rhs
            elif op == "/":
                try:
                    value /= rhs
                except (ZeroDivisionError, OverflowError, ValueError) as exc:
                    raise ValidationError("Invalid expression result") from exc
            else:
                try:
                    value = value ** rhs
                except (ZeroDivisionError, OverflowError, ValueError) as exc:
                    raise ValidationError("Invalid expression result") from exc
            _finite(value, "expression result")
        depth -= 1
        return _finite(value, "expression result")

    result = parse()
    if at != len(tokens):
        raise ValidationError("Unexpected expression token.")
    return result


def identifier(name: object) -> bool:
    return (isinstance(name, str) and bool(_IDENTIFIER.match(name))
            and name not in FUNCTIONS and name not in CONSTANTS
            and name not in ("constructor", "prototype", "__proto__"))


def resolve_parameters(rows=None) -> dict:
    """Resolve a bounded parameter list to numeric values with cycle detection."""
    rows = rows or []
    if not isinstance(rows, list) or len(rows) > MAX_PARAMETERS:
        raise ValidationError(f"Parameter limit is {MAX_PARAMETERS}.")
    defs: dict = {}
    for row in rows:
        if not isinstance(row, Mapping) or not identifier(row.get("name")) or row["name"] in defs:
            raise ValidationError("Invalid or duplicate parameter name.")
        defs[row["name"]] = row.get("expression")
    values: dict = {}
    visiting: set = set()

    def get(name: str) -> float:
        if name in values:
            return values[name]
        if name not in defs:
            raise ValidationError("Unknown parameter: " + name)
        if name in visiting:
            raise ValidationError("Parameter dependency cycle at " + name)
        if len(visiting) > 48:
            raise ValidationError("Parameter dependency depth exceeded.")
        visiting.add(name)
        value = evaluate(defs[name], get)
        visiting.discard(name)
        values[name] = value
        return value

    for name in defs:
        get(name)
    return values


# ------------------------------------------------------------- constraints
def _sub(a, b): return [a[0] - b[0], a[1] - b[1]]
def _dot(a, b): return a[0] * b[0] + a[1] * b[1]
def _cross(a, b): return a[0] * b[1] - a[1] * b[0]
def _len(a): return math.hypot(a[0], a[1])
def _mid(a, b): return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]


def validate_constraints(constraints: object, entity_ids=None) -> list:
    """Validate constraint records; raise ValidationError."""
    if not isinstance(constraints, list):
        raise ValidationError("constraints must be a list.")
    if len(constraints) > MAX_CONSTRAINTS:
        raise ValidationError(f"A sketch accepts at most {MAX_CONSTRAINTS} constraints.")
    ids: set = set()
    known = set(entity_ids) if entity_ids is not None else None
    for index, constraint in enumerate(constraints):
        if not isinstance(constraint, Mapping):
            raise ValidationError(f"constraints[{index}] must be an object.")
        cid = constraint.get("id")
        if not isinstance(cid, str) or not cid or len(cid) > 128 or cid in ids:
            raise ValidationError("Invalid constraint identifier.")
        ids.add(cid)
        kind = constraint.get("type")
        if kind not in CONSTRAINT_TYPES:
            raise ValidationError(f"Unsupported constraint type: {kind!r}.")
        arity = TYPE_ARITY[kind]
        for slot in range(arity):
            ref = constraint.get(REF_KEYS[slot])
            if not isinstance(ref, Mapping) or not isinstance(ref.get("entity"), str):
                raise ValidationError("Constraint reference must name an entity.")
            if known is not None and ref["entity"] not in known:
                raise ValidationError("Constraint references a missing entity.")
        if constraint.get("value") is not None:
            value = constraint["value"]
            ok = (isinstance(value, str) and len(value) <= MAX_EXPRESSION_LENGTH) or \
                 (isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value))
            if not ok:
                raise ValidationError("Invalid dimensional expression.")
        if constraint.get("suppressed") is not None and not isinstance(constraint["suppressed"], bool):
            raise ValidationError("Invalid constraint suppression.")
        if constraint.get("driving") is not None and not isinstance(constraint["driving"], bool):
            raise ValidationError("Invalid driving flag.")
    return list(constraints)


# ------------------------------------------------------------- compilation
def _point2(p) -> list:
    return [float(p[0]), float(p[1])]


def _entity_points(entity: Mapping) -> list:
    if entity.get("type") == "POINT":
        return [_point2(entity.get("position", [0, 0]))]
    pts = entity.get("points")
    if isinstance(pts, list) and pts:
        return [_point2(p) for p in pts]
    return [_point2(entity.get("position", [0, 0]))]


class _Compiled:
    def __init__(self, entities, active, values):
        self.entities = entities
        self.active = active
        self.values = values
        self.objects: dict = {}
        self.x: list = []
        self.scale = 1.0
        self._build()

    def _build(self) -> None:
        used = {ref["entity"] for c in self.active for ref in
                (c.get(k) for k in REF_KEYS[:TYPE_ARITY[c["type"]]]) if isinstance(ref, Mapping)}
        raw: dict = {}
        scalar_count = 0
        for entity_id in used:
            entity = self.entities.get(entity_id)
            if entity is None:
                raise ValidationError("Missing constrained entity.")
            kind = entity.get("type")
            if kind == "CIRCLE":
                center = _point2(entity.get("center", [0, 0]))
                radius = float(entity.get("radius", 0))
                vals = center + [radius]
            elif kind == "ARC":
                center = _point2(entity.get("center", [0, 0]))
                radius = float(entity.get("radius", 0))
                vals = center + [radius, float(entity.get("startAngle", 0.0)), float(entity.get("endAngle", math.pi))]
            else:
                vals = [coord for point in _entity_points(entity) for coord in point]
            scalar_count += len(vals)
            if scalar_count > MAX_SCALARS:
                raise ValidationError("Referenced sketch geometry exceeds 512 scalars.")
            raw[entity_id] = {"entity": entity, "values": vals}

        coords = [pair for o in raw.values() for pair in
                  ([o["values"][0], o["values"][1]] if o["entity"].get("type") in ("CIRCLE", "ARC") else o["values"])]
        if len(coords) % 2 == 1:
            coords = coords[:-1]
        xs = [coords[i] for i in range(0, len(coords), 2)]
        ys = [coords[i] for i in range(1, len(coords), 2)]
        bounds = [min(xs), min(ys), max(xs), max(ys)] if xs else [0.0, 0.0, 1.0, 1.0]
        origin = _mid(bounds[:2], bounds[2:])
        radii = [o["values"][2] for o in raw.values() if o["entity"].get("type") in ("CIRCLE", "ARC")]
        self.scale = max(1.0, bounds[2] - bounds[0], bounds[3] - bounds[1], *radii)
        self.origin = origin

        for entity_id, o in raw.items():
            kind = o["entity"].get("type")
            init = [(v - origin[0]) / self.scale if i % 2 == 0 else (v - origin[1]) / self.scale
                    for i, v in enumerate(o["values"])] if kind not in ("CIRCLE", "ARC") else \
                   [(o["values"][0] - origin[0]) / self.scale, (o["values"][1] - origin[1]) / self.scale,
                    o["values"][2] / self.scale, *o["values"][3:]]
            indices = [self._push(v) for v in init]
            self.objects[entity_id] = {"entity": o["entity"], "initial": init, "indices": indices, "kind": kind}

    def _push(self, value: float) -> int:
        self.x.append(value)
        return len(self.x) - 1

    def _vals(self, ref: Mapping, x: list) -> list:
        o = self.objects[ref["entity"]]
        return [o["initial"][i] if k < 0 else x[k] for i, k in enumerate(o["indices"])]

    def point(self, ref: Mapping, x: list) -> list:
        o = self.objects[ref["entity"]]
        v = self._vals(ref, x)
        p = ref.get("point")
        kind = o["kind"]
        if kind in ("CIRCLE", "ARC"):
            if p is None or p == "center":
                return v[:2]
            raise ValidationError("Use center for a circle, or start/end/mid for an arc.")
        if kind == "POINT":
            return v[:2]
        n = len(v) // 2
        if p == "mid":
            j = ref.get("segment", 0) or 0
            return _mid(v[j * 2:j * 2 + 2], v[((j + 1) % n) * 2:((j + 1) % n) * 2 + 2])
        if isinstance(p, bool) or (not isinstance(p, int) and p not in (None, "start", "end", "mid")):
            raise ValidationError("Invalid line/polyline point.")
        i = p if isinstance(p, int) else (n - 1 if p == "end" else 0)
        return v[i * 2:i * 2 + 2]

    def segment(self, ref: Mapping, x: list) -> dict:
        o = self.objects[ref["entity"]]
        if o["kind"] not in ("LINE", "POLYLINE"):
            raise ValidationError("This constraint requires a line segment.")
        v = self._vals(ref, x)
        i = ref.get("segment", 0) or 0
        n = len(v) // 2
        a = v[i * 2:i * 2 + 2]
        b = v[((i + 1) % n) * 2:((i + 1) % n) * 2 + 2]
        d = _sub(b, a)
        length = _len(d)
        if length < 1e-10:
            raise ValidationError("Constrained segment is degenerate.")
        return {"a": a, "b": b, "d": d, "l": length}

    def circle(self, ref: Mapping, x: list) -> dict:
        o = self.objects[ref["entity"]]
        if o["kind"] not in ("CIRCLE", "ARC"):
            raise ValidationError("This constraint requires a circle or arc.")
        v = self._vals(ref, x)
        return {"p": v[:2], "r": v[2]}

    def parts(self, c: Mapping, x: list) -> list:
        kind = c["type"]
        a = c.get("a")
        b = c.get("b")
        scale = self.scale
        value = self._value(c)
        p = lambda: self.point(a, x)  # noqa: E731
        q = lambda: self.point(b, x)  # noqa: E731
        sa = lambda: self.segment(a, x)  # noqa: E731
        sb = lambda: self.segment(b, x)  # noqa: E731
        ca = lambda: self.circle(a, x)  # noqa: E731
        cb = lambda: self.circle(b, x)  # noqa: E731

        if kind == "horizontal":
            return [sa()["d"][1]]
        if kind == "vertical":
            return [sa()["d"][0]]
        if kind == "coincident":
            return _sub(p(), q())
        if kind == "distance":
            return [_len(_sub(p(), q())) - value / scale]
        if kind == "distance-x":
            return [q()[0] - p()[0] - value / scale]
        if kind == "distance-y":
            return [q()[1] - p()[1] - value / scale]
        if kind == "parallel":
            u, v = sa(), sb()
            return [_cross(u["d"], v["d"]) / (u["l"] * v["l"])]
        if kind == "perpendicular":
            u, v = sa(), sb()
            return [_dot(u["d"], v["d"]) / (u["l"] * v["l"])]
        if kind == "collinear":
            u, v = sa(), sb()
            return [_cross(u["d"], v["d"]) / (u["l"] * v["l"]), _cross(_sub(v["a"], u["a"]), u["d"]) / u["l"]]
        if kind == "equal":
            if self.objects[a["entity"]]["kind"] in ("CIRCLE", "ARC"):
                return [ca()["r"] - cb()["r"]]
            return [sa()["l"] - sb()["l"]]
        if kind == "concentric":
            return _sub(ca()["p"], cb()["p"])
        if kind == "radius":
            return [ca()["r"] - value / scale]
        if kind == "diameter":
            return [ca()["r"] * 2 - value / scale]
        if kind == "angle":
            u, v = sa(), sb()
            r = math.atan2(_cross(u["d"], v["d"]), _dot(u["d"], v["d"])) - value * math.pi / 180
            return [math.atan2(math.sin(r), math.cos(r))]
        if kind == "point-on-line":
            v = sb()
            return [_cross(_sub(p(), v["a"]), v["d"]) / v["l"]]
        if kind == "point-on-circle":
            v = cb()
            return [_len(_sub(p(), v["p"])) - v["r"]]
        if kind == "midpoint":
            v = sb()
            return _sub(p(), _mid(v["a"], v["b"]))
        if kind == "symmetric":
            v = self.segment(c["c"], x)
            u, w = p(), q()
            return [_cross(_sub(_mid(u, w), v["a"]), v["d"]) / v["l"], _dot(_sub(u, w), v["d"]) / v["l"]]
        if kind == "fixed":
            tgt = c.get("target") or [0.0, 0.0]
            norm_tgt = [(tgt[0] - self.origin[0]) / scale, (tgt[1] - self.origin[1]) / scale]
            return _sub(p(), norm_tgt)
        if kind == "fix-entity":
            o = self.objects[a["entity"]]
            norm = self.normalize(o, list(c.get("target") or []))
            return [v - norm[i] for i, v in enumerate(self._vals(a, x))]
        if kind == "tangent":
            ka = self.objects[a["entity"]]["kind"]
            kb = self.objects[b["entity"]]["kind"]
            if ka in ("CIRCLE", "ARC") and kb in ("CIRCLE", "ARC"):
                u, v = ca(), cb()
                return [_len(_sub(u["p"], v["p"])) - (abs(u["r"] - v["r"]) if c.get("internal") else u["r"] + v["r"])]
            if ka in ("CIRCLE", "ARC"):
                line, cc = sb(), ca()
            else:
                line, cc = sa(), cb()
            return [abs(_cross(_sub(cc["p"], line["a"]), line["d"]) / line["l"]) - cc["r"]]
        if kind == "smooth":
            co = self.parts({**c, "type": "coincident"}, x)
            ka = self.objects[a["entity"]]["kind"]
            kb = self.objects[b["entity"]]["kind"]
            tg = self.parts({**c, "type": "tangent"}, x) if ka in ("CIRCLE", "ARC") or kb in ("CIRCLE", "ARC") else []
            curv = lambda r: (1 / max(1e-10, self.circle(r, x)["r"])) if self.objects[r["entity"]]["kind"] in ("CIRCLE", "ARC") else 0.0  # noqa: E731
            return [*co, *tg, curv(a) - curv(b)]
        raise ValidationError("Unsupported constraint " + kind)

    def _value(self, c: Mapping) -> float:
        if c.get("value") is None:
            return 0.0

        def lookup(name: str) -> float:
            if name in self.values:
                return self.values[name]
            _raise_unknown(name)

        return evaluate(c["value"], lookup)

    def residual(self, x: list) -> list:
        result = [v for c in self.active for v in self.parts(c, x)]
        if len(result) > MAX_SCALARS or any(not math.isfinite(v) for v in result):
            raise ValidationError("Invalid/oversized constraint system.")
        return result

    def normalize(self, o: dict, v: list) -> list:
        out = []
        for i, value in enumerate(v):
            if o["kind"] in ("CIRCLE", "ARC"):
                if i == 0:
                    out.append((value - self.origin[0]) / self.scale)
                elif i == 1:
                    out.append((value - self.origin[1]) / self.scale)
                elif i == 2:
                    out.append(value / self.scale)
                else:
                    out.append(value)
            else:
                out.append((value - self.origin[i % 2]) / self.scale)
        return out

    def denormalize(self, o: dict, v: list) -> list:
        out = []
        for i, value in enumerate(v):
            if o["kind"] in ("CIRCLE", "ARC"):
                if i == 0:
                    out.append(value * self.scale + self.origin[0])
                elif i == 1:
                    out.append(value * self.scale + self.origin[1])
                elif i == 2:
                    out.append(value * self.scale)
                else:
                    out.append(value)
            else:
                out.append(value * self.scale + self.origin[i % 2])
        return out

    def apply(self, x: list, entities: dict) -> None:
        for entity_id, o in self.objects.items():
            v = self.denormalize(o, self._vals({"entity": entity_id}, x))
            entity = o["entity"]
            if o["kind"] in ("CIRCLE", "ARC"):
                entity["center"] = [v[0], v[1], 0.0]
                entity["radius"] = v[2]
                if o["kind"] == "ARC":
                    entity["startAngle"] = v[3]
                    entity["endAngle"] = v[4]
            elif o["kind"] == "POINT":
                entity["position"] = [v[0], v[1], 0.0]
            else:
                entity["points"] = [[v[i], v[i + 1], 0.0] for i in range(0, len(v), 2)]


def _raise_unknown(name: str):
    raise ValidationError("Unknown parameter: " + name)


def _jacobian(fn, x: list, r: list) -> list:
    n = len(x)
    j = [[0.0] * n for _ in range(len(r))]
    for c in range(n):
        h = 1e-6 * max(1.0, abs(x[c]))
        a = list(x); a[c] += h
        b = list(x); b[c] -= h
        ra = fn(a); rb = fn(b)
        for k in range(len(r)):
            j[k][c] = (ra[k] - rb[k]) / (2 * h)
    return j


def _rank(matrix: list, n: int) -> int:
    a = [row[:] for row in matrix]
    row = 0
    for col in range(n):
        if row >= len(a):
            break
        pivot = row
        for k in range(row + 1, len(a)):
            if abs(a[k][col]) > abs(a[pivot][col]):
                pivot = k
        if abs(a[pivot][col]) < 1e-7:
            continue
        a[row], a[pivot] = a[pivot], a[row]
        d = a[row][col]
        for c in range(col, n):
            a[row][c] /= d
        for k in range(row + 1, len(a)):
            f = a[k][col]
            for c in range(col, n):
                a[k][c] -= f * a[row][c]
        row += 1
    return row


def _linear(a: list, b: list):
    n = len(b)
    aug = [list(row) + [b[i]] for i, row in enumerate(a)]
    for i in range(n):
        p = i
        for k in range(i + 1, n):
            if abs(aug[k][i]) > abs(aug[p][i]):
                p = k
        if abs(aug[p][i]) < 1e-20:
            return None
        aug[i], aug[p] = aug[p], aug[i]
        for k in range(i + 1, n):
            f = aug[k][i] / aug[i][i]
            for j in range(i, n + 1):
                aug[k][j] -= f * aug[i][j]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        v = aug[i][n]
        for j in range(i + 1, n):
            v -= aug[i][j] * x[j]
        x[i] = v / aug[i][i]
    return x


def _valid(x: list) -> bool:
    return all(math.isfinite(v) and abs(v) < 1e10 for v in x)


def solve(sketch: object, constraints=None, *, apply: bool = True,
          max_iterations: int = 80) -> SolveResult:
    """Solve a planar sketch; never partially applies geometry on failure.

    ``sketch`` may be a :class:`Sketch`, a mapping with ``entities``, or a
    parametric document. ``constraints`` defaults to any on the sketch.
    """
    entities = _collect_entities(sketch)
    checked = validate_constraints(
        constraints if constraints is not None else _collect_constraints(sketch),
        entity_ids=set(entities),
    )
    active = [c for c in checked if not c.get("suppressed") and c.get("driving") is not False]
    parameters = _collect_parameters(sketch)
    if not active:
        return SolveResult(True, "inactive", 0, 0, 0, 0, 0, 0.0, 0, [])

    entity_map = {key: _as_mutable(entity) for key, entity in entities.items()}
    sys = _Compiled(entity_map, active, parameters)
    n = len(sys.x)
    if n > MAX_VARIABLES:
        raise ValidationError(f"Sketch limit: {MAX_VARIABLES} scalar variables.")
    # Work on a copy of entity geometry so failure never mutates inputs.
    work_entities = {key: _as_mutable(entity) for key, entity in entities.items()}
    sys.entities = work_entities
    for o in sys.objects.values():
        o["entity"] = work_entities[o["entity"].get("id", "")] if o["entity"].get("id") in work_entities else o["entity"]

    x = list(sys.x)
    r = sys.residual(x)
    error = sum(v * v for v in r)
    lam = 1e-3
    iteration = 0
    max_res = max((abs(v) for v in r), default=0.0)

    for iteration in range(min(MAX_ITERATIONS, max_iterations)):
        max_res = max((abs(v) for v in r), default=0.0)
        if max_res <= 1e-8 or n == 0:
            break
        j = _jacobian(sys.residual, x, r)
        a = [[0.0] * n for _ in range(n)]
        b = [0.0] * n
        for k in range(len(r)):
            for u in range(n):
                b[u] -= j[k][u] * r[k]
                for v in range(u + 1):
                    a[u][v] += j[k][u] * j[k][v]
        if iteration == 0 and max((abs(v) for v in b), default=0.0) < 1e-15 and error > 1e-16:
            seeded = [v + 1e-4 * math.sin((i + 1) * 2.399963) for i, v in enumerate(x)]
            if _valid(seeded):
                try:
                    r = sys.residual(seeded)
                    error = sum(v * v for v in r)
                    x = seeded
                    continue
                except ValidationError:
                    pass
        for u in range(n):
            for v in range(u):
                a[v][u] = a[u][v]
            a[u][u] += lam * (a[u][u] + 1e-3)
        dx = _linear(a, b)
        if not dx:
            break
        nxt = [v + dx[i] for i, v in enumerate(x)]
        ne = math.inf
        nr = None
        if _valid(nxt):
            try:
                nr = sys.residual(nxt)
                ne = sum(v * v for v in nr)
            except ValidationError:
                nr = None
        if ne < error:
            x, r, error = nxt, nr, ne
            lam = max(1e-12, lam / 3)
        else:
            lam = min(1e12, lam * 10)

    max_res = max((abs(v) for v in r), default=0.0)
    converged = max_res <= 1e-8 and _valid(x)
    j = _jacobian(sys.residual, x, r)
    rk = _rank(j, n)
    conflicts = sorted(
        ({"id": c["id"], "type": c["type"], "residual": max((abs(v) for v in sys.parts(c, x)), default=0.0)}
         for c in active if max((abs(v) for v in sys.parts(c, x)), default=0.0) > 1e-8),
        key=lambda item: -item["residual"],
    )
    status = "fully-constrained" if converged and n - rk == 0 else \
             "under-constrained" if converged else "failed-to-converge"
    result = SolveResult(converged, status, n, len(r), rk, n - rk, len(r) - rk,
                         max_res, iteration, conflicts, solution=x)
    if converged and apply:
        try:
            sys.apply(x, work_entities)
        except (ValidationError, KeyError, IndexError):
            result.converged = False
            result.status = "failed-to-converge"
            return result
        # Commit solved geometry back onto the caller's sketch on success only.
        if isinstance(sketch, dict) and isinstance(sketch.get("entities"), list):
            for entity in sketch["entities"]:
                key = entity.get("id")
                if key in work_entities:
                    entity.clear(); entity.update(work_entities[key])
    return result


def _collect_entities(sketch: object) -> dict:
    if isinstance(sketch, Mapping) and isinstance(sketch.get("entities"), list):
        source = sketch["entities"]
    elif hasattr(sketch, "entities"):
        source = [entity.to_dict() if hasattr(entity, "to_dict") else entity for entity in sketch.entities]
    else:
        raise ValidationError("sketch.entities must be a list.")
    result = {}
    for entity in source:
        if not isinstance(entity, Mapping):
            raise ValidationError("Sketch entity must be an object.")
        key = entity.get("id") or f"entity-{len(result)}"
        result[key] = dict(entity)
        result[key].setdefault("id", key)
    return result


def _collect_constraints(sketch: object) -> list:
    if isinstance(sketch, Mapping):
        parametric = sketch.get("production", {}).get("parametric", {}) if isinstance(sketch.get("production"), Mapping) else {}
        if isinstance(parametric.get("constraints"), list):
            return parametric["constraints"]
        if isinstance(sketch.get("constraints"), list):
            return sketch["constraints"]
    if hasattr(sketch, "constraints") and isinstance(sketch.constraints, list):
        return sketch.constraints
    return []


def _collect_parameters(sketch: object) -> dict:
    rows = []
    if isinstance(sketch, Mapping):
        parametric = sketch.get("production", {}).get("parametric", {}) if isinstance(sketch.get("production"), Mapping) else {}
        rows = parametric.get("parameters", []) or sketch.get("parameters", []) or []
    elif hasattr(sketch, "parameters"):
        rows = sketch.parameters
    try:
        return resolve_parameters(rows)
    except ValidationError:
        return {}


def _as_mutable(entity: object) -> dict:
    if isinstance(entity, Mapping):
        return dict(entity)
    if hasattr(entity, "to_dict"):
        return entity.to_dict()
    raise ValidationError("Sketch entity must be an object.")
