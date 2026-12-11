"""Execute checked-in skill packages only inside fixed, typed business workflows."""
from pathlib import Path
import hashlib
from app.services.skills.skill_loader import FrontmatterParser

ROOT = Path(__file__).resolve().parents[2] / "skills"
PACKAGES = {"knowledge": "knowledge/literature-reader", "competitor": "competitor/report-generator",
            "monitoring": "monitoring/safety-monitor", "csr": "writing/csr-writer"}


def load_skill(kind):
    directory = (ROOT / PACKAGES[kind]).resolve()
    if not directory.is_relative_to(ROOT.resolve()):
        raise PermissionError("Skill outside controlled package root")
    path = directory / "SKILL.md"
    frontmatter, content = FrontmatterParser().parse_file(path)
    h = hashlib.sha256(path.read_bytes())
    references = []
    for ref in sorted((directory / "references").glob("*.md")):
        if not ref.resolve().is_relative_to(directory):
            raise PermissionError("Reference outside package")
        raw = ref.read_bytes(); h.update(ref.name.encode()); h.update(raw)
        if len(references) < 2:
            references.append(raw.decode()[:3000])
    # Skill declarations never grant tools, change user scope or waive review gates.
    return {"id": frontmatter.name, "digest": h.hexdigest(), "content": content[:8000], "references": references}
