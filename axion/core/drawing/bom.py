"""Bill of materials and numbered balloons.

``BOM`` is built from an :class:`AssemblyDocument` or a drawing's part
references; ``Balloon`` is a numbered callout linked to a BOM entry and a
target entity. Pure Python; no kernel.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from axion.core.errors import ValidationError

MAX_ENTRIES = 4096
MAX_BALLOONS = 4096


@dataclass
class BOMEntry:
    id: str
    name: str
    quantity: int = 1
    part: str | None = None
    material: str | None = None
    description: str | None = None
    unit: str = "pcs"
    mass: float | str | None = None

    def validate(self) -> None:
        if not isinstance(self.id, str) or not self.id:
            raise ValidationError("BOM entry id must be a non-empty string.")
        if not isinstance(self.name, str) or not self.name:
            raise ValidationError("BOM entry name must be a non-empty string.")
        if isinstance(self.quantity, bool) or not isinstance(self.quantity, int) or self.quantity < 1:
            raise ValidationError("BOM quantity must be a positive integer.")

    def to_dict(self) -> dict:
        data = {"id": self.id, "name": self.name, "quantity": self.quantity, "unit": self.unit}
        if self.part is not None:
            data["part"] = self.part
        if self.mass is not None:
            data["mass"] = self.mass
        if self.material is not None:
            data["material"] = self.material
        if self.description is not None:
            data["description"] = self.description
        return data


@dataclass
class BOM:
    title: str = "Bill of Materials"
    entries: list = field(default_factory=list)
    source: str | None = None

    def validate(self) -> None:
        if len(self.entries) > MAX_ENTRIES:
            raise ValidationError(f"BOM supports at most {MAX_ENTRIES} entries.")
        ids: set = set()
        for entry in self.entries:
            checked = entry if isinstance(entry, BOMEntry) else BOMEntry(**_entry_kwargs(entry))
            checked.validate()
            if checked.id in ids:
                raise ValidationError("Duplicate BOM entry id.")
            ids.add(checked.id)

    def total_quantity(self) -> int:
        return sum(int(e["quantity"] if isinstance(e, Mapping) else e.quantity) for e in self.entries)

    def to_dict(self) -> dict:
        entries = [e.to_dict() if isinstance(e, BOMEntry) else dict(e) for e in self.entries]
        return {"title": self.title, "entries": entries, "source": self.source,
                "totalQuantity": self.total_quantity()}

    @classmethod
    def from_dict(cls, data: object) -> "BOM":
        if not isinstance(data, Mapping):
            raise ValidationError("BOM must be an object.")
        bom = cls(title=str(data.get("title", "Bill of Materials")),
                  entries=list(data.get("entries", [])), source=data.get("source"))
        bom.validate()
        return bom


def _entry_kwargs(entry: Mapping) -> dict:
    return {key: entry[key] for key in ("id", "name", "quantity", "part", "material", "description", "unit", "mass")
            if key in entry}


def build_bom(document: object) -> BOM:
    """Aggregate components into a bill of materials."""
    # Local imports avoid a cycle with axion.core.
    from axion.core.assembly import AssemblyDocument
    from axion.core.drawing import DrawingDocument

    counts: dict = {}
    if isinstance(document, AssemblyDocument):
        items = list(document.components)
    elif isinstance(document, DrawingDocument):
        items = [e for e in document.entities if isinstance(e, Mapping)]
    else:
        raise ValidationError("build_bom() expects a part, assembly or drawing document.")

    for index, item in enumerate(items):
        if not isinstance(item, Mapping):
            continue
        key = str(item.get("part") or item.get("block") or item.get("name") or item.get("id") or f"item-{index}")
        name = str(item.get("name") or item.get("label") or key)
        entry = counts.setdefault(key, BOMEntry(
            id=f"bom-{len(counts) + 1}", name=name, quantity=0,
            part=item.get("part") if isinstance(item.get("part"), str) else None,
            material=item.get("material") if isinstance(item.get("material"), str) else None,
            description=item.get("description") if isinstance(item.get("description"), str) else None,
        ))
        entry.quantity += 1

    bom = BOM(title="Bill of Materials", entries=list(counts.values()),
              source=document.name if hasattr(document, "name") else None)
    bom.validate()
    return bom


@dataclass
class Balloon:
    id: str
    number: int
    entity: str
    label: str | None = None
    position: list | None = None
    sheet: str | None = None
    bom_entry: str | None = None
    layer: str | None = None
    style: str = "circle"

    def validate(self) -> None:
        if not isinstance(self.id, str) or not self.id:
            raise ValidationError("balloon id must be a non-empty string.")
        if isinstance(self.number, bool) or not isinstance(self.number, int) or self.number < 1:
            raise ValidationError("balloon number must be a positive integer.")
        if not isinstance(self.entity, str) or not self.entity:
            raise ValidationError("balloon entity must be a non-empty string.")
        if self.position is not None and (not isinstance(self.position, list) or len(self.position) < 2):
            raise ValidationError("balloon position must be a 2D or 3D point.")

    def to_dict(self) -> dict:
        data = {"id": self.id, "number": self.number, "entity": self.entity, "style": self.style}
        for key, value in (("label", self.label), ("position", self.position), ("sheet", self.sheet),
                           ("bomEntry", self.bom_entry), ("layer", self.layer)):
            if value is not None:
                data[key] = list(value) if key == "position" else value
        return data


def auto_number(entities, numbering: str = "by-creation") -> list:
    """Assign sequential balloon numbers; returns Balloon records.

    ``entities`` is an iterable of entity ids or ``{"entity", "label"...}``
    mappings. Numbers start at 1 in input order.
    """
    if numbering != "by-creation":
        raise ValidationError(f"Unsupported balloon numbering: {numbering!r}.")
    balloons = []
    for index, item in enumerate(entities, start=1):
        if len(balloons) + 1 > MAX_BALLOONS:
            raise ValidationError(f"At most {MAX_BALLOONS} balloons.")
        if isinstance(item, Mapping):
            entity = str(item.get("entity", ""))
            label = item.get("label")
            position = item.get("position")
            sheet = item.get("sheet")
            bom_entry = item.get("bomEntry")
            layer = item.get("layer")
        else:
            entity = str(item); label = None; position = None; sheet = None; bom_entry = None; layer = None
        if not entity:
            raise ValidationError("balloon entity must be a non-empty string.")
        balloon = Balloon(id=f"balloon-{index}", number=index, entity=entity, label=label,
                          position=position, sheet=sheet, bom_entry=bom_entry, layer=layer)
        balloon.validate()
        balloons.append(balloon)
    return balloons


def bom_to_balloons(bom: BOM) -> list:
    """Create one numbered balloon per BOM entry."""
    return auto_number([{"entity": entry.id if isinstance(entry, BOMEntry) else entry["id"],
                         "label": entry.name if isinstance(entry, BOMEntry) else entry["name"],
                         "bomEntry": entry.id if isinstance(entry, BOMEntry) else entry["id"]}
                        for entry in bom.entries])


def build_assembly_bom(assembly: object, load_part=None, density: float = 1.0) -> BOM:
    """Build a BOM from an assembly with quantity, material and optional mass.

    ``load_part(path)`` may return a :class:`PartDocument` or a mapping with
    ``metadata`` and ``bodies``; when omitted, material and mass are blank.
    """
    from axion.core.assembly import AssemblyDocument
    if not isinstance(assembly, AssemblyDocument):
        raise ValidationError("build_assembly_bom() expects an AssemblyDocument.")
    counts: dict = {}
    for index, component in enumerate(assembly.components):
        if not isinstance(component, Mapping):
            continue
        source = component.get("source") if isinstance(component.get("source"), Mapping) else {}
        key = str(source.get("path") or source.get("uuid") or component.get("name") or component.get("id") or f"item-{index}")
        entry = counts.get(key)
        metadata = {}
        mass: float | str = "-"
        if load_part is not None and source.get("path"):
            try:
                part = load_part(str(source["path"]))
            except Exception:
                part = None
            if part is not None:
                data = part.to_dict()["data"] if hasattr(part, "to_dict") else part
                metadata = data.get("metadata") or {}
                bodies = data.get("bodies") or []
                if bodies and isinstance(bodies[0], Mapping) and isinstance(bodies[0].get("volume"), (int, float)):
                    mass = round(float(bodies[0]["volume"]) * float(density), 6)
        if entry is None:
            entry = BOMEntry(
                id=f"bom-{len(counts) + 1}",
                name=str(component.get("name") or key),
                quantity=0,
                part=key,
                material=metadata.get("material"),
                description=metadata.get("description"),
                mass=mass,
            )
            counts[key] = entry
        entry.quantity += 1
    bom = BOM(title="Bill of Materials", entries=list(counts.values()), source=assembly.name)
    bom.validate()
    return bom


def bom_csv(bom: BOM) -> str:
    """Export a BOM as simple CSV (section 5.3)."""
    import csv
    import io
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["item", "name", "quantity", "part", "material", "mass", "description"])
    for index, entry in enumerate(bom.entries, start=1):
        data = entry if isinstance(entry, Mapping) else entry.to_dict()
        writer.writerow([data.get("id", f"bom-{index}"), data.get("name", ""),
                         data.get("quantity", 0), data.get("part", ""),
                         data.get("material", ""), data.get("mass", "-"),
                         data.get("description", "")])
    return stream.getvalue()


def sync_drawing_bom(drawing: object, bom: BOM) -> list:
    """Refresh a drawing's BOM balloons so numbers match BOM rows.

    Balloons keep their entity targets; only numbering, labels and BOM links
    change. Returns the refreshed balloon list.
    """
    balloons = []
    for index, entry in enumerate(bom.entries, start=1):
        data = entry if isinstance(entry, Mapping) else entry.to_dict()
        identifier = str(data.get("id", f"bom-{index}"))
        balloons.append({
            "id": f"balloon-{index}", "number": index,
            "entity": identifier, "label": data.get("name", ""),
            "bomEntry": identifier,
        })
    if hasattr(drawing, "bom"):
        drawing.bom = bom.to_dict()
    if hasattr(drawing, "balloons"):
        drawing.balloons = balloons
    return balloons
