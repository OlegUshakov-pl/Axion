"""Assembly documents: component instances and assembly constraints."""
from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from axion.core.document import Document, check_records, dict_field, list_field
from axion.core.errors import ValidationError


def _check_relative_path(path: str, index: int) -> None:
    p = Path(path)
    if p.is_absolute() or path.startswith(("/", "\\\\")):
        raise ValidationError(f"data.components[{index}].path must be relative: {path!r}.")
    if ".." in p.parts:
        raise ValidationError(f"data.components[{index}].path must not escape the assembly folder: {path!r}.")


MAX_COMPONENTS = 1024
MAX_CONSTRAINTS = 1024
MAX_PARAMETERS = 256


class AssemblyDocument(Document):
    """A collection of placed components with assembly constraints."""

    document_type = "assembly"
    extension = ".axasm"

    def __init__(
        self,
        name: str = "Untitled",
        units: str = "mm",
        metadata: Mapping | None = None,
        uuid: str | None = None,
        schema_version: int = 1,
        created: str | None = None,
        modified: str | None = None,
        thumbnail: bytes | None = None,
        components: list | None = None,
        constraints: list | None = None,
        parameters: list | None = None,
        entities: list | None = None,
        camera: dict | None = None,
        legacy: dict | None = None,
    ) -> None:
        super().__init__(
            name=name, units=units, metadata=metadata, uuid=uuid,
            schema_version=schema_version, created=created, modified=modified,
            thumbnail=thumbnail,
        )
        self.components = list(components or [])
        self.constraints = list(constraints or [])
        self.parameters = list(parameters or [])
        self.entities = list(entities or [])
        self.camera = camera
        self.legacy = legacy or {}

    def _to_dict(self) -> dict:
        return {
            "components": list(self.components),
            "constraints": list(self.constraints),
            "parameters": list(self.parameters),
            "entities": list(self.entities),
            "camera": self.camera,
            "legacy": self.legacy,
        }

    def _from_dict(self, data: dict) -> None:
        self.components = list_field(data, "components")
        self.constraints = list_field(data, "constraints")
        self.parameters = list_field(data, "parameters")
        self.entities = list_field(data, "entities")
        self.camera = dict_field(data, "camera") or None
        self.legacy = dict_field(data, "legacy")

    def _validate(self) -> None:
        check_records(self.components, "components", ("id",), MAX_COMPONENTS)
        check_records(self.constraints, "constraints", ("id", "type"), MAX_CONSTRAINTS)
        check_records(self.parameters, "parameters", ("name", "expression"), MAX_PARAMETERS)
        check_records(self.entities, "entities", ("id", "type"), 200_000)
        if self.camera is not None and not isinstance(self.camera, Mapping):
            raise ValidationError("data.camera must be an object.")
        self._validate_components()

    def _validate_components(self) -> None:
        ids: set[str] = set()
        for index, component in enumerate(self.components):
            if not isinstance(component, Mapping):
                raise ValidationError(f"data.components[{index}] must be an object.")
            cid = component.get("id")
            if cid in ids:
                raise ValidationError(f"Duplicate component id: {cid!r}.")
            if cid is not None:
                ids.add(cid)
            path = component.get("path")
            if path is not None:
                if not isinstance(path, str) or not path.strip():
                    raise ValidationError(f"data.components[{index}].path must be a non-empty string.")
                _check_relative_path(path, index)
        # Constraint references must point at known component ids or world.
        for index, constraint in enumerate(self.constraints):
            if not isinstance(constraint, Mapping):
                continue
            for key in ("a", "b"):
                ref = constraint.get(key)
                if isinstance(ref, Mapping):
                    target = ref.get("component", ref.get("componentId", ref.get("entity")))
                    if isinstance(target, str) and target not in ids and target not in ("world", "WORLD"):
                        raise ValidationError(
                            f"data.constraints[{index}].{key} references unknown component {target!r}."
                        )

    # -- Operations (section 5.2) ---------------------------------------
    def insert_component(self, identifier: str, path: str | None = None,
                         name: str | None = None, transform: list | None = None,
                         source_type: str = "part", uuid: str | None = None,
                         grounded: bool | None = None) -> dict:
        from axion.core.assembly.operations import insert_component
        return insert_component(self, identifier, path, name, transform, source_type, uuid, grounded)

    def set_ground(self, identifier: str, grounded: bool = True) -> None:
        from axion.core.assembly.operations import set_ground
        set_ground(self, identifier, grounded)

    def solve(self, **options) -> dict:
        from axion.core.assembly.operations import solve_assembly
        return solve_assembly(self, **options)

    def move_component(self, identifier: str, transform: list, force: bool = False) -> None:
        from axion.core.assembly.operations import move_component
        move_component(self, identifier, transform, force)

    def rotate_component(self, identifier: str, axis: list, angle: float,
                         force: bool = False) -> None:
        from axion.core.assembly.operations import rotate_component
        rotate_component(self, identifier, axis, angle, force)

    def replace_component(self, identifier: str, path: str,
                          name: str | None = None, source_type: str = "part") -> dict:
        from axion.core.assembly.operations import replace_component
        return replace_component(self, identifier, path, name, source_type)

    def broken_links(self, base_dir: str | Path) -> list:
        from axion.core.assembly.operations import broken_links
        return broken_links(self, base_dir)

    def find_file(self, identifier: str, path: str, base_dir: str | Path) -> None:
        from axion.core.assembly.operations import find_file
        find_file(self, identifier, path, base_dir)

    def subassemblies(self) -> list:
        from axion.core.assembly.operations import subassemblies
        return subassemblies(self)

    def resolve_paths(self, base_dir: str | Path) -> dict[str, dict]:
        """Resolve component ``path`` values relative to ``base_dir``.

        Returns ``{component_id: {path, resolved, exists, broken}}``; missing
        linked parts are reported, never silently dropped.
        """
        base = Path(base_dir).expanduser()
        report: dict[str, dict] = {}
        for component in self.components:
            if not isinstance(component, Mapping):
                continue
            cid = component.get("id")
            path = component.get("path")
            if not isinstance(path, str) or not path.strip():
                report[cid] = {"path": path, "resolved": None, "exists": True, "broken": False, "embedded": True}
                continue
            resolved = (base / path).resolve() if not Path(path).is_absolute() else Path(path).resolve()
            exists = resolved.is_file()
            report[cid] = {
                "path": path, "resolved": str(resolved), "exists": exists, "broken": not exists, "embedded": False,
            }
        return report

    def normalize_paths(self, base_dir: str | Path) -> None:
        """Rewrite component ``path`` values as POSIX paths relative to ``base_dir``."""
        base = Path(base_dir).expanduser().resolve()
        for component in self.components:
            if not isinstance(component, Mapping):
                continue
            path = component.get("path")
            if not isinstance(path, str) or not path.strip():
                continue
            target = Path(path).resolve() if Path(path).is_absolute() else (base / path).resolve()
            try:
                relative = target.relative_to(base)
            except ValueError:
                relative = Path(os.path.relpath(target, base))
            component["path"] = relative.as_posix()
