"""把 LinkML 子集编译为前端/校验器可用的扁平 schema。"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

VALIDATOR_VERSION = "0.1.0"

_BACKEND_ROOT = Path(__file__).resolve().parents[3]
SCHEMA_DIR = _BACKEND_ROOT / "schemas" / "linkml"
EDC_MAPPINGS_PATH = _BACKEND_ROOT / "schemas" / "edc" / "mappings.yaml"


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Schema must be a mapping: {path}")
    return data


def _resolve_import(name: str, seen: set[str]) -> dict[str, Any]:
    if name.startswith("linkml:"):
        return {}
    stem = name.split("/")[-1]
    if stem in seen:
        return {}
    path = SCHEMA_DIR / f"{stem}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"LinkML import not found: {name} ({path})")
    return _merge_schema(path, seen)


def _merge_schema(path: Path, seen: set[str] | None = None) -> dict[str, Any]:
    seen = seen or set()
    raw = _load_yaml(path)
    stem = path.stem
    seen.add(stem)

    enums: dict[str, Any] = {}
    classes: dict[str, Any] = {}
    prefixes: dict[str, Any] = {}
    version = raw.get("version")
    schema_id = raw.get("id")

    for imp in raw.get("imports") or []:
        imported = _resolve_import(str(imp), seen)
        prefixes.update(imported.get("prefixes") or {})
        enums.update(imported.get("enums") or {})
        classes.update(imported.get("classes") or {})
        version = version or imported.get("version")
        schema_id = schema_id or imported.get("id")

    prefixes.update(raw.get("prefixes") or {})
    enums.update(raw.get("enums") or {})
    classes.update(raw.get("classes") or {})
    return {
        "id": schema_id,
        "name": raw.get("name") or stem,
        "version": version,
        "prefixes": prefixes,
        "enums": enums,
        "classes": classes,
    }


def _flatten_class(name: str, classes: dict[str, Any], enums: dict[str, Any]) -> dict[str, Any]:
    cls = classes.get(name) or {}
    attributes: dict[str, Any] = {}
    parent = cls.get("is_a")
    if parent:
        attributes.update(_flatten_class(parent, classes, enums).get("attributes") or {})
    attributes.update(cls.get("attributes") or {})
    return {
        "name": name,
        "description": cls.get("description"),
        "attributes": attributes,
    }


def _enum_values(enums: dict[str, Any], enum_name: str) -> list[dict[str, Any]]:
    spec = enums.get(enum_name) or {}
    values = spec.get("permissible_values") or {}
    out = []
    for key, meta in values.items():
        meta = meta or {}
        if not isinstance(meta, dict):
            meta = {"description": str(meta)}
        out.append({
            "value": str(key),
            "description": meta.get("description"),
            "meaning": meta.get("meaning"),
        })
    return out


@lru_cache(maxsize=1)
def compile_all() -> dict[str, Any]:
    files = sorted(SCHEMA_DIR.glob("*.yaml"))
    if not files:
        raise FileNotFoundError(f"No LinkML schemas in {SCHEMA_DIR}")

    enums: dict[str, Any] = {}
    classes: dict[str, Any] = {}
    schemas_meta: list[dict[str, Any]] = []

    for path in files:
        merged = _merge_schema(path)
        enums.update(merged.get("enums") or {})
        classes.update(merged.get("classes") or {})
        schemas_meta.append({
            "file": path.name,
            "id": merged.get("id"),
            "name": merged.get("name"),
            "version": merged.get("version"),
        })

    compiled_classes = {}
    for class_name in classes:
        flat = _flatten_class(class_name, classes, enums)
        compiled_classes[class_name] = {
            **flat,
            "enums_used": sorted({
                rng
                for slot in (flat.get("attributes") or {}).values()
                for rng in _slot_ranges(slot)
                if rng in enums
            }),
        }

    compiled_enums = {
        name: {
            "name": name,
            "description": spec.get("description"),
            "values": _enum_values(enums, name),
        }
        for name, spec in enums.items()
    }

    return {
        "validator_version": VALIDATOR_VERSION,
        "schemas": schemas_meta,
        "enums": compiled_enums,
        "classes": compiled_classes,
    }


def _slot_ranges(slot: dict[str, Any]) -> list[str]:
    ranges: list[str] = []
    if slot.get("range"):
        ranges.append(str(slot["range"]))
    for item in slot.get("any_of") or []:
        if isinstance(item, dict) and item.get("range"):
            ranges.append(str(item["range"]))
    return ranges


def list_compiled_classes() -> list[dict[str, Any]]:
    compiled = compile_all()
    return [
        {
            "name": name,
            "description": spec.get("description"),
            "slot_count": len(spec.get("attributes") or {}),
        }
        for name, spec in compiled["classes"].items()
    ]


def get_compiled_class(name: str) -> dict[str, Any]:
    compiled = compile_all()
    spec = compiled["classes"].get(name)
    if not spec:
        raise KeyError(name)
    enums = {
        enum_name: compiled["enums"][enum_name]
        for enum_name in spec.get("enums_used") or []
        if enum_name in compiled["enums"]
    }
    class_file = {
        "AdverseEvent": "adverse_event.yaml",
        "LaboratoryResult": "laboratory.yaml",
        "ProvenanceStamp": "clinical_core.yaml",
    }.get(name)
    schema_version = next(
        (s.get("version") for s in compiled["schemas"] if s.get("file") == class_file),
        compiled["schemas"][-1].get("version") if compiled["schemas"] else "0.1.0",
    )
    return {
        "class_name": name,
        "description": spec.get("description"),
        "schema_version": schema_version,
        "validator_version": compiled["validator_version"],
        "attributes": spec.get("attributes") or {},
        "enums": enums,
    }


@lru_cache(maxsize=1)
def load_edc_mappings() -> dict[str, Any]:
    if not EDC_MAPPINGS_PATH.exists():
        return {"version": "listing-1.0.0", "formats": {}}
    data = _load_yaml(EDC_MAPPINGS_PATH)
    return data
