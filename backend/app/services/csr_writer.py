import logging
import os
import re
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.writing import TFLDocument
from app.services.tfl_parser import annotate_csr_with_tfl, tfl_parser, map_tfl_to_csr

logger = logging.getLogger(__name__)

# ICH E3 正文结构（通用，非公司 Word 套壳）
CSR_CHAPTERS = [
    {"number": "2", "title": "摘要（Synopsis）", "description": "试验概况与主要结论"},
    {"number": "8", "title": "试验目的", "description": "主要、次要、探索性终点"},
    {"number": "9", "title": "试验设计", "description": "设计、入排、治疗方案"},
    {"number": "10", "title": "研究受试者", "description": "入组、脱落、方案偏离"},
    {"number": "11", "title": "疗效评价", "description": "主要/次要终点"},
    {"number": "12", "title": "安全性评价", "description": "AE/SAE/实验室检查"},
    {"number": "13", "title": "讨论与结论", "description": "结果解读与局限性"},
    {"number": "14", "title": "正文后表格", "description": "ICH E3 第14章表格"},
    {"number": "15", "title": "图", "description": "ICH E3 第15章图"},
    {"number": "16", "title": "列表", "description": "ICH E3 第16章列表"},
]

# TFL 类型默认写入的正文叙述章节（编号映射见 map_tfl_to_csr）
TFL_TO_CSR_MAP = {
    "table": ["11", "12", "14"],
    "figure": ["11", "12", "15"],
    "listing": ["10", "12", "16"],
}


class CSRWriter:
    """临床研究总结（CSR）撰写服务"""

    def parse_tfls(
        self,
        db,
        notebook_id: int,
        tfl_files: list[dict],
    ) -> list[dict]:
        """解析 TFL 文件并映射到 CSR 章节

        Args:
            db: 数据库会话
            notebook_id: 笔记本 ID
            tfl_files: TFL 文件列表，每项包含 {"file_path": str, "tfl_type": str}

        Returns:
            解析后的 TFL 数据列表，包含 CSR 章节映射
        """
        parsed_tfls = []
        for tfl_file in tfl_files:
            file_path = tfl_file["file_path"]
            tfl_type = tfl_file.get("tfl_type", "table")

            try:
                parsed = tfl_parser.parse_file(file_path, tfl_type=tfl_type)
                mapping = map_tfl_to_csr(parsed)
                parsed["csr_chapter"] = mapping.get("csr_chapter")
                parsed["csr_title"] = mapping.get("csr_title")
                parsed["csr_mapped"] = mapping.get("mapped")
                csr_chapters = [mapping["csr_chapter"]] if mapping.get("csr_chapter") else TFL_TO_CSR_MAP.get(tfl_type, ["11"])
                parsed["csr_chapters"] = csr_chapters
                parsed["notebook_id"] = notebook_id
                parsed_tfls.append(parsed)
                logger.info(f"Parsed TFL: {parsed.get('tfl_number')} -> chapters {csr_chapters}")
            except Exception as e:
                logger.error(f"Failed to parse TFL file {file_path}: {e}")

        return parsed_tfls

    def generate_description(self, tfl_data: dict) -> str:
        """用 TFL 单元格数字生成可核对的叙述，不调用 LLM。"""
        tfl_number = tfl_data.get("tfl_number") or "（未编号）"
        title = tfl_data.get("title") or ""
        headers = tfl_data.get("headers") or []
        data = tfl_data.get("data") or []
        mapping = map_tfl_to_csr(tfl_data)
        chapter = mapping.get("csr_chapter") or "11"

        lines = [
            f"依据 {tfl_number}{('（' + title + '）') if title else ''}，"
            f"对应 ICH E3 第 {chapter} 章。本表共 {len(data)} 行。"
        ]
        if headers:
            lines.append("列名：" + "、".join(str(h) for h in headers[:12]) + ("…" if len(headers) > 12 else "") + "。")

        numeric_hits = []
        for row in data[:8]:
            if not isinstance(row, dict):
                continue
            parts = []
            for k, v in row.items():
                if isinstance(v, (int, float)):
                    parts.append(f"{k}={v}")
                    numeric_hits.append(v)
            if parts:
                lines.append("；".join(parts[:8]) + "。")
        if not numeric_hits and not data:
            lines.append("该 TFL 无数据行，正文中不得编造发生率或例数。")
        lines.append(f"正文引用时请使用编号 {tfl_number}，并与原表逐字核对。")
        return "".join(lines) if len(lines) == 1 else "\n".join(lines)

    def validate_data_consistency(
        self,
        csr_text: str,
        tfl_data: list[dict],
    ) -> dict:
        """验证 CSR 文本中的数字与 TFL 数据是否一致（单元格可追溯）。"""
        report = annotate_csr_with_tfl(tfl_data or [], csr_text)
        return {
            "is_consistent": report["is_consistent"],
            "mismatches": report["mismatches"][:50],
            "citations": report.get("citations", [])[:100],
            "checked_numbers": report.get("checked_numbers", 0),
        }

    def chapter_workspace(
        self,
        db: Session,
        notebook_id: int,
        chapter: str,
        csr_text: str,
        tfl_ids: Optional[list[int]] = None,
    ) -> dict:
        """单章节工作台：章节信息、映射 TFL、单元格级数字核对。"""
        chapter_meta = next((c for c in CSR_CHAPTERS if c["number"] == chapter), None)
        if not chapter_meta:
            raise ValueError(f"未知 CSR 章节: {chapter}")

        query = db.query(TFLDocument).filter(TFLDocument.notebook_id == notebook_id)
        if tfl_ids:
            query = query.filter(TFLDocument.id.in_(tfl_ids))
        records = query.all()
        mapped = []
        tfl_payload = []
        for record in records:
            parsed = record.parsed_json or {}
            mapping = map_tfl_to_csr(parsed)
            chapters = parsed.get("csr_chapters") or (
                [mapping["csr_chapter"]] if mapping.get("csr_chapter") else []
            )
            if chapter not in {str(c) for c in chapters} and str(mapping.get("csr_chapter") or "") != chapter:
                continue
            item = {
                "id": record.id,
                "tfl_number": parsed.get("tfl_number") or record.tfl_number,
                "title": parsed.get("title") or record.tfl_number,
                "tfl_type": parsed.get("tfl_type") or (record.tfl_type.value if record.tfl_type else None),
                "csr_chapter": mapping.get("csr_chapter") or record.csr_chapter_ref,
                "csr_title": mapping.get("csr_title"),
                "row_count": len(parsed.get("data") or []),
            }
            mapped.append(item)
            tfl_payload.append(parsed)

        report = annotate_csr_with_tfl(tfl_payload, csr_text or "")
        return {
            "chapter": chapter_meta,
            "tfl_sources": mapped,
            "is_consistent": report["is_consistent"],
            "mismatches": report["mismatches"][:50],
            "citations": report.get("citations", [])[:100],
            "checked_numbers": report.get("checked_numbers", 0),
        }

    def validate_tfl_references(
        self,
        csr_text: str,
        available_tfls: list[dict],
    ) -> dict:
        """验证 CSR 中对 TFL 编号的引用是否有效

        Args:
            csr_text: CSR 文本内容
            available_tfls: 可用的 TFL 列表

        Returns:
            {"valid_references": [...], "invalid_references": [...]}
        """
        available_numbers = set()
        for tfl in available_tfls:
            available_numbers.add(tfl.get("tfl_number", ""))
            # 也添加常见变体
            tfl_num = tfl.get("tfl_number", "")
            if "Table" in tfl_num:
                available_numbers.add(tfl_num.replace("Table", "表"))
                available_numbers.add(tfl_num.replace("Table", "Table"))
            if "Figure" in tfl_num:
                available_numbers.add(tfl_num.replace("Figure", "图"))

        # 查找 CSR 中引用的 TFL 编号
        ref_pattern = r'(?:Table|Figure|Listing|表|图|列表)\s*[\d.]+'
        found_refs = re.findall(ref_pattern, csr_text)

        valid_refs = []
        invalid_refs = []

        for ref in found_refs:
            # 规范化引用编号
            normalized = ref.strip()
            # 尝试匹配
            found = False
            for avail in available_numbers:
                if avail and (normalized in avail or avail in normalized):
                    found = True
                    valid_refs.append({"reference": ref, "matched_tfl": avail})
                    break
            if not found:
                invalid_refs.append({"reference": ref, "reason": "未找到匹配的 TFL 文件"})

        return {
            "valid_references": valid_refs,
            "invalid_references": invalid_refs,
        }

    def generate_csr(
        self,
        db: Session,
        notebook_id: int,
        synopsis_text: Optional[str] = None,
        tfl_ids: Optional[list[int]] = None,
        extra_tfls: Optional[list[dict]] = None,
        study_title: Optional[str] = None,
    ) -> dict:
        """按 ICH E3 通用结构生成 CSR 初稿：数字只来自 TFL，不调用 LLM。"""
        tfl_data: list[dict] = list(extra_tfls or [])
        if db is not None:
            if tfl_ids:
                tfl_docs = db.query(TFLDocument).filter(TFLDocument.id.in_(tfl_ids)).all()
            elif not tfl_data and notebook_id:
                tfl_docs = db.query(TFLDocument).filter(TFLDocument.notebook_id == notebook_id).all()
            else:
                tfl_docs = []
            for tfl_doc in tfl_docs:
                if tfl_doc.parsed_json:
                    tfl_data.append(tfl_doc.parsed_json)
                elif tfl_doc.file_path:
                    try:
                        parsed = tfl_parser.parse_file(tfl_doc.file_path, tfl_type=tfl_doc.tfl_type or "table")
                        tfl_data.append(parsed)
                    except Exception as e:
                        logger.warning(f"Failed to parse TFL file {tfl_doc.file_path}: {e}")

        by_chapter: dict[str, list[str]] = {c["number"]: [] for c in CSR_CHAPTERS}
        catalog_lines = []
        for tfl in tfl_data:
            mapping = map_tfl_to_csr(tfl)
            desc = self.generate_description(tfl)
            tfl["csr_chapter"] = mapping.get("csr_chapter")
            ch = str(mapping.get("csr_chapter") or "11")
            if ch not in by_chapter:
                by_chapter[ch] = []
            by_chapter[ch].append(desc)
            # 疗效/安全性叙述章也挂一段
            kind = mapping.get("tfl_kind")
            if kind == "table" and ch == "14":
                by_chapter.setdefault("11", []).append(desc)
            if kind in ("table", "listing") and ch in ("14", "16"):
                by_chapter.setdefault("12", []).append(desc)
            catalog_lines.append(
                f"- {tfl.get('tfl_number') or '未编号'} → 第 {ch} 章（{mapping.get('csr_title') or ''}）"
                f"{' 已映射' if mapping.get('mapped') else ' 未识别编号'}"
            )

        title = study_title or "临床研究报告初稿"
        chapters = []
        content_parts = [f"# {title}", "", "本初稿使用 ICH E3 通用章节结构，**不是**公司受控 Word 模板。", ""]
        if synopsis_text:
            content_parts += ["## 研究概要（输入）", synopsis_text.strip(), ""]
        content_parts += ["## TFL 目录", *(catalog_lines or ["- 未提供 TFL，以下章节仅有结构，无数据叙述。"]), ""]

        for spec in CSR_CHAPTERS:
            num, ch_title = spec["number"], spec["title"]
            paras = by_chapter.get(num) or []
            if num == "2" and synopsis_text:
                body = synopsis_text.strip()
            elif paras:
                body = "\n\n".join(paras)
            else:
                body = f"本章暂无对应 TFL。{spec['description']}。请在获得统计输出后补入，禁止编造例数或百分比。"
            chapters.append({"number": num, "title": ch_title, "content": body})
            content_parts.append(f"## {num} {ch_title}")
            content_parts.append(body)
            content_parts.append("")

        full_content = "\n".join(content_parts)
        return {
            "notebook_id": notebook_id,
            "title": title,
            "synopsis": synopsis_text,
            "tfl_data": tfl_data,
            "chapters": chapters,
            "full_content": full_content,
            "status": "completed",
            "generated_at": datetime.now().isoformat(),
            "template_note": "ICH E3 generic structure; company Word template not applied",
        }

    def export_to_word(
        self,
        csr_data: dict,
        template_path: Optional[str] = None,
        output_path: Optional[str] = None,
    ) -> str:
        """将 CSR 导出为 Word 文档

        Args:
            csr_data: CSR 数据结构
            template_path: 公司模板文件路径（可选）
            output_path: 输出文件路径

        Returns:
            输出文件路径
        """
        try:
            from docx import Document
            from docx.shared import Pt, Inches
            from docx.enum.text import WD_ALIGN_PARAGRAPH
        except ImportError:
            raise RuntimeError("python-docx is required for Word export. Install with: pip install python-docx")

        if template_path and os.path.isfile(template_path):
            doc = Document(template_path)
        else:
            from app.services.virtual_sources import VIRTUAL_TEMPLATE_NOTICE, ensure_virtual_word_template
            virtual_path = ensure_virtual_word_template("csr")
            doc = Document(virtual_path)
            csr_data = dict(csr_data)
            csr_data["template_note"] = VIRTUAL_TEMPLATE_NOTICE

        title = doc.add_heading(csr_data.get("title") or "临床研究报告", level=0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        doc.add_paragraph(f"笔记本 ID: {csr_data.get('notebook_id', '')}")
        doc.add_paragraph(f"生成时间: {csr_data.get('generated_at', '')}")
        doc.add_page_break()

        # 章节内容
        chapters = csr_data.get("chapters", [])
        if not chapters and csr_data.get("full_content"):
            chapters = self._parse_csr_chapters(csr_data["full_content"])

        for chapter in chapters:
            doc.add_heading(
                f"{chapter.get('number', '')} {chapter.get('title', '')}",
                level=1,
            )

            content = chapter.get("content", "")
            for line in content.split("\n"):
                line = line.strip()
                if line.startswith("### "):
                    doc.add_heading(line[4:], level=3)
                elif line.startswith("## "):
                    doc.add_heading(line[3:], level=2)
                elif line.startswith("# "):
                    doc.add_heading(line[2:], level=1)
                elif line.startswith("- ") or line.startswith("* "):
                    doc.add_paragraph(line[2:], style="List Bullet")
                elif line and line[0].isdigit() and ". " in line[:4]:
                    doc.add_paragraph(line, style="List Number")
                elif line:
                    doc.add_paragraph(line)

        out_path = output_path or f"CSR_{csr_data.get('notebook_id', 'unknown')}_{datetime.now().strftime('%Y%m%d')}.docx"
        doc.save(out_path)
        logger.info(f"CSR exported to Word: {out_path}")
        return out_path

    @staticmethod
    def _extract_numbers(text: str) -> list[dict]:
        """从文本中提取数字及其上下文"""
        results = []
        # 匹配数字和百分比
        pattern = r'(\d+\.?\d*)\s*%?'
        for match in re.finditer(pattern, text):
            start = max(0, match.start() - 50)
            end = min(len(text), match.end() + 50)
            context = text[start:end].strip()
            results.append({
                "value": match.group(1),
                "context": context,
                "position": match.start(),
            })
        return results

    @staticmethod
    def _parse_csr_chapters(content: str) -> list[dict]:
        """将 CSR 全文解析为章节结构"""
        chapters = []
        current_chapter = None
        current_content = []

        for line in content.split("\n"):
            # 检测章节标题 (## 11.1 或 ### 11.1 等)
            match = re.match(r'^(#+)\s*(\d+\.?\d*)\s*(.*)', line)
            if match:
                if current_chapter:
                    current_chapter["content"] = "\n".join(current_content)
                    chapters.append(current_chapter)
                current_chapter = {
                    "number": match.group(2),
                    "title": match.group(3),
                    "content": "",
                }
                current_content = []
            else:
                current_content.append(line)

        if current_chapter:
            current_chapter["content"] = "\n".join(current_content)
            chapters.append(current_chapter)

        return chapters


csr_writer = CSRWriter()
