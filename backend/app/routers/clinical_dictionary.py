from fastapi import APIRouter, Depends, HTTPException

from app.dependencies.rbac import require_permission
from app.services.clinical_dictionary.compiler import (
    compile_all,
    get_compiled_class,
    list_compiled_classes,
    load_edc_mappings,
)
from app.services.clinical_dictionary.validator import VALIDATOR_VERSION, listing_template_version

router = APIRouter(
    prefix="/api/clinical-dictionary",
    tags=["clinical-dictionary"],
    dependencies=[Depends(require_permission("study:read"))],
)


@router.get("", summary="临床数据字典总览")
def dictionary_overview():
    compiled = compile_all()
    return {
        "validator_version": VALIDATOR_VERSION,
        "template_version": listing_template_version(),
        "schemas": compiled.get("schemas"),
        "classes": list_compiled_classes(),
        "enums": list((compiled.get("enums") or {}).keys()),
    }


@router.get("/classes/{class_name}", summary="字段元数据（定义 / 指南 / 示例）")
def get_class_dictionary(class_name: str):
    try:
        spec = get_compiled_class(class_name)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"未知数据字典类: {class_name}")
    attributes = []
    for name, slot in (spec.get("attributes") or {}).items():
        examples = slot.get("examples") or []
        example_values = []
        for item in examples:
            if isinstance(item, dict):
                example_values.append(item.get("value"))
            else:
                example_values.append(item)
        attributes.append({
            "name": name,
            "title": name,
            "description": slot.get("description"),
            "comments": slot.get("comments"),
            "examples": example_values,
            "required": bool(slot.get("required")),
            "recommended": bool(slot.get("recommended")),
            "range": slot.get("range"),
            "any_of": slot.get("any_of"),
            "pattern": slot.get("pattern"),
        })
    return {**spec, "attributes": attributes}


@router.get("/enums/{enum_name}", summary="受控词表")
def get_enum(enum_name: str):
    compiled = compile_all()
    spec = (compiled.get("enums") or {}).get(enum_name)
    if not spec:
        raise HTTPException(status_code=404, detail=f"未知枚举: {enum_name}")
    return spec


@router.get("/edc-mappings", summary="EDC 列名映射配置")
def get_edc_mappings():
    return load_edc_mappings()
