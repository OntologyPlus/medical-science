#!/usr/bin/env python3
"""将 LinkML YAML 编译为扁平 JSON 与前端 TypeScript 枚举。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.services.clinical_dictionary.compiler import compile_all  # noqa: E402


def _ts_ident(name: str) -> str:
    return "".join(part[:1].upper() + part[1:] for part in name.replace("-", "_").split("_"))


def write_typescript(compiled: dict, dest: Path) -> None:
    lines = [
        "/** Generated from backend/schemas/linkml — do not edit by hand. */",
        f"export const VALIDATOR_VERSION = {json.dumps(compiled['validator_version'])};",
        "",
    ]
    for enum_name, spec in (compiled.get("enums") or {}).items():
        ident = _ts_ident(enum_name)
        values = spec.get("values") or []
        lines.append(f"export const {ident} = {{")
        for item in values:
            key = str(item["value"]).replace(" ", "_").replace("/", "_").replace("^", "")
            if key[0].isdigit():
                key = f"G{key}"
            lines.append(f"  {key}: {json.dumps(item['value'])},")
        lines.append("} as const;")
        lines.append(f"export type {ident}Value = (typeof {ident})[keyof typeof {ident}];")
        lines.append("")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    compiled = compile_all()
    json_dest = ROOT / "schemas" / "linkml" / "compiled" / "clinical_dictionary.json"
    json_dest.parent.mkdir(parents=True, exist_ok=True)
    json_dest.write_text(json.dumps(compiled, ensure_ascii=False, indent=2), encoding="utf-8")

    repo_root = ROOT.parent
    ts_dest = repo_root / "frontend" / "src" / "types" / "generated" / "clinical.ts"
    write_typescript(compiled, ts_dest)
    print(f"wrote {json_dest}")
    print(f"wrote {ts_dest}")


if __name__ == "__main__":
    main()
