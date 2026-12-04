"""Named model parameters table (Sprint 2, section 4.4 + section 2.6).

``PartDocument.parameters`` holds rows ``{name, expression, unit, comment}``.
User parameters + model parameters (`dN` from driving sketch dimensions).
Formulas via ``solver.evaluate``; circular references rejected; renaming a
parameter updates all references. This module provides pure helpers; it does
not itself trigger rebuild (caller rebuilds after editing).
"""
from __future__ import annotations

import re
from collections.abc import Mapping

from axion.core.errors import ValidationError
from axion.core.sketch.solver import identifier, resolve_parameters

_WORD_BOUNDARY = r"(?<![A-Za-z0-9_])"


def resolve_part_parameters(rows: list | None) -> dict:
    """Resolve a parameter table to numeric values (formula + cycle safe)."""
    return resolve_parameters(list(rows or []))


def _row_name(row: Mapping) -> str:
    name = row.get("name")
    if not isinstance(name, str) or not identifier(name):
        raise ValidationError(f"Invalid parameter name: {name!r}.")
    return name


def add_parameter(rows: list, name: str, expression, unit: str = "", comment: str = "") -> list:
    """Append a parameter; reject duplicate / invalid name. Returns new list."""
    if not identifier(name):
        raise ValidationError(f"Invalid parameter name: {name!r}.")
    out = [dict(r) for r in (rows or []) if isinstance(r, Mapping)]
    if any(r.get("name") == name for r in out):
        raise ValidationError(f"Duplicate parameter name: {name!r}.")
    out.append({"name": name, "expression": expression, "unit": unit, "comment": comment})
    # validate full table (circular refs etc.)
    resolve_part_parameters(out)
    return out


def set_parameter(rows: list, name: str, expression) -> list:
    """Set expression for existing parameter; revalidate. Returns new list."""
    out = [dict(r) for r in (rows or []) if isinstance(r, Mapping)]
    for r in out:
        if r.get("name") == name:
            r["expression"] = expression
            resolve_part_parameters(out)
            return out
    raise ValidationError(f"Unknown parameter: {name!r}.")


def _rename_in_expression(expr, old: str, new: str):
    if not isinstance(expr, str):
        return expr
    pattern = re.compile(_WORD_BOUNDARY + re.escape(old) + r"(?![A-Za-z0-9_])")
    return pattern.sub(new, expr)


def rename_parameter(rows: list, old: str, new: str) -> list:
    """Rename a parameter and update ALL references (section 2.6).

    Rejects invalid/duplicate new name; renames in every expression + the
    parameter's own name; revalidates (cycles caught). Returns new list.
    """
    if not identifier(new):
        raise ValidationError(f"Invalid parameter name: {new!r}.")
    out = [dict(r) for r in (rows or []) if isinstance(r, Mapping)]
    names = {r.get("name") for r in out}
    if old not in names:
        raise ValidationError(f"Unknown parameter: {old!r}.")
    if new != old and new in names:
        raise ValidationError(f"Duplicate parameter name: {new!r}.")
    for r in out:
        r["expression"] = _rename_in_expression(r.get("expression"), old, new)
        if r.get("name") == old:
            r["name"] = new
    resolve_part_parameters(out)
    return out
