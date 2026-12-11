"""
Document Diff & Track Changes Service.

Provides:
- Text diff between two document versions
- Track Changes generation (insertions/deletions)
- Diff summary statistics
"""
from __future__ import annotations

import difflib
import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.models.writing import DocumentVersion, DocumentType

logger = logging.getLogger(__name__)


class DiffService:
    """文档版本对比服务"""

    def compute_diff(
        self,
        old_text: str,
        new_text: str,
        context_lines: int = 3,
    ) -> dict:
        """
        计算两个文本版本的差异。

        Returns:
            {
                "unified_diff": str,
                "changes": [
                    {"type": "insert"|"delete"|"equal", "lines": [...], "line_start": int}
                ],
                "stats": {
                    "additions": int,
                    "deletions": int,
                    "unchanged": int,
                    "change_ratio": float
                }
            }
        """
        old_lines = old_text.splitlines(keepends=True)
        new_lines = new_text.splitlines(keepends=True)

        sm = difflib.SequenceMatcher(None, old_lines, new_lines)
        changes = []
        additions = 0
        deletions = 0
        unchanged = 0

        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "equal":
                unchanged += (i2 - i1)
                changes.append({
                    "type": "equal",
                    "old_start": i1 + 1,
                    "old_end": i2,
                    "new_start": j1 + 1,
                    "new_end": j2,
                    "lines": old_lines[i1:i2],
                })
            elif op == "insert":
                additions += (j2 - j1)
                changes.append({
                    "type": "insert",
                    "new_start": j1 + 1,
                    "new_end": j2,
                    "lines": new_lines[j1:j2],
                })
            elif op == "delete":
                deletions += (i2 - i1)
                changes.append({
                    "type": "delete",
                    "old_start": i1 + 1,
                    "old_end": i2,
                    "lines": old_lines[i1:i2],
                })
            elif op == "replace":
                deletions += (i2 - i1)
                additions += (j2 - j1)
                changes.append({
                    "type": "replace",
                    "old_start": i1 + 1,
                    "old_end": i2,
                    "new_start": j1 + 1,
                    "new_end": j2,
                    "old_lines": old_lines[i1:i2],
                    "new_lines": new_lines[j1:j2],
                })

        total = additions + deletions + unchanged
        change_ratio = (additions + deletions) / total if total > 0 else 0.0

        unified = difflib.unified_diff(
            old_lines, new_lines,
            fromfile="old_version",
            tofile="new_version",
            n=context_lines,
        )

        return {
            "unified_diff": "".join(unified),
            "changes": changes,
            "stats": {
                "additions": additions,
                "deletions": deletions,
                "unchanged": unchanged,
                "change_ratio": round(change_ratio, 4),
            },
        }

    def diff_versions(
        self,
        db: Session,
        document_type: DocumentType,
        document_id: int,
        old_version: int,
        new_version: int,
    ) -> dict:
        """对比两个版本的文档内容。"""
        old_doc = db.query(DocumentVersion).filter(
            DocumentVersion.document_type == document_type,
            DocumentVersion.document_id == document_id,
            DocumentVersion.version_number == old_version,
        ).first()

        new_doc = db.query(DocumentVersion).filter(
            DocumentVersion.document_type == document_type,
            DocumentVersion.document_id == document_id,
            DocumentVersion.version_number == new_version,
        ).first()

        if not old_doc:
            raise ValueError(f"Version {old_version} not found")
        if not new_doc:
            raise ValueError(f"Version {new_version} not found")

        old_text = old_doc.content or ""
        new_text = new_doc.content or ""

        result = self.compute_diff(old_text, new_text)
        result["old_version"] = old_version
        result["new_version"] = new_version
        result["document_type"] = document_type.value if isinstance(document_type, DocumentType) else document_type
        result["document_id"] = document_id

        return result

    def generate_track_changes_html(
        self,
        old_text: str,
        new_text: str,
    ) -> str:
        """
        生成 Track Changes HTML（插入用绿色下划线，删除用红色删除线）。
        """
        old_lines = old_text.splitlines(keepends=True)
        new_lines = new_text.splitlines(keepends=True)

        sm = difflib.SequenceMatcher(None, old_lines, new_lines)
        html_parts = []

        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "equal":
                for line in old_lines[i1:i2]:
                    html_parts.append(f"<span>{_escape_html(line)}</span>")
            elif op == "insert":
                for line in new_lines[j1:j2]:
                    html_parts.append(
                        f'<span style="color:#22863a;text-decoration:underline;background:#e6ffed">'
                        f"{_escape_html(line)}</span>"
                    )
            elif op == "delete":
                for line in old_lines[i1:i2]:
                    html_parts.append(
                        f'<span style="color:#cb2431;text-decoration:line-through;background:#ffeef0">'
                        f"{_escape_html(line)}</span>"
                    )
            elif op == "replace":
                for line in old_lines[i1:i2]:
                    html_parts.append(
                        f'<span style="color:#cb2431;text-decoration:line-through;background:#ffeef0">'
                        f"{_escape_html(line)}</span>"
                    )
                for line in new_lines[j1:j2]:
                    html_parts.append(
                        f'<span style="color:#22863a;text-decoration:underline;background:#e6ffed">'
                        f"{_escape_html(line)}</span>"
                    )

        return "".join(html_parts)


def _escape_html(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


diff_service = DiffService()
