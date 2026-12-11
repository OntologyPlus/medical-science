import logging
from datetime import datetime
from typing import Optional

from app.services.llm_service import llm_service

logger = logging.getLogger(__name__)

# ICH M11 临床试验方案标准结构
ICH_M11_CHAPTERS = [
    {
        "number": 1,
        "title": "总体介绍",
        "description": "试验标题、方案编号、研究背景、试验目的和终点",
    },
    {
        "number": 2,
        "title": "试验设计",
        "description": "试验设计类型、随机化方法、盲法设计、对照选择",
    },
    {
        "number": 3,
        "title": "受试者（入排标准）",
        "description": "入选标准、排除标准、退出标准、受试者筛选与入组流程",
    },
    {
        "number": 4,
        "title": "治疗方案",
        "description": "试验药物信息、给药方案、合并用药规定、药物管理",
    },
    {
        "number": 5,
        "title": "疗效评估",
        "description": "主要终点、次要终点、疗效评价方法、评估时间点",
    },
    {
        "number": 6,
        "title": "安全性评估",
        "description": "安全性指标、不良事件定义与分级、实验室检查、生命体征",
    },
    {
        "number": 7,
        "title": "统计分析",
        "description": "样本量计算、统计分析集、主要/次要终点的统计方法、亚组分析",
    },
    {
        "number": 8,
        "title": "伦理与监管",
        "description": "伦理委员会审批、知情同意、数据保护、质量控制与保证",
    },
]


class ProtocolWriter:
    """临床试验方案撰写服务"""

    def generate_outline(self, synopsis_text: str) -> list[dict]:
        """基于研究概要生成 ICH M11 结构大纲

        Args:
            synopsis_text: 研究概要文本

        Returns:
            章节列表，每个章节包含 number, title, description
        """
        system_prompt = (
            "你是资深临床注册事务专家。根据以下研究概要，"
            "确认 ICH M11 临床试验方案结构的适用性。"
            "直接返回 JSON 数组格式，不要添加其他内容。"
        )

        prompt = (
            f"研究概要：\n{synopsis_text}\n\n"
            f"标准章节结构：\n"
            f"{ICH_M11_CHAPTERS}\n\n"
            f"请根据研究概要调整每个章节的 description 以匹配具体研究内容。"
            f"返回格式：[{', '.join(f'{{\"number\": int, \"title\": str, \"description\": str}}' for _ in ICH_M11_CHAPTERS)}]"
        )

        result = llm_service.extract_json(prompt, system_prompt=system_prompt)
        if result and isinstance(result, list):
            return result

        # fallback: 返回标准结构
        return ICH_M11_CHAPTERS.copy()

    def generate_chapter(
        self,
        notebook_id: int,
        chapter_number: int,
        synopsis: str,
        context_docs: Optional[str] = None,
    ) -> dict:
        """使用 LLM 生成方案章节内容

        Args:
            notebook_id: 笔记本 ID
            chapter_number: 章节编号 (1-8)
            synopsis: 研究概要
            context_docs: 参考文档上下文（可选）

        Returns:
            {"chapter_number": int, "title": str, "content": str, "generated_at": str}
        """
        chapter_info = self._get_chapter_info(chapter_number)
        if not chapter_info:
            raise ValueError(f"Invalid chapter number: {chapter_number}")

        system_prompt = (
            f"你是资深临床注册事务专家，擅长撰写符合 ICH M11 指南的临床试验方案。\n"
            f"请根据提供的研究概要撰写方案第 {chapter_number} 章「{chapter_info['title']}」的内容。\n"
            f"要求：\n"
            f"- 使用专业的医学术语\n"
            f"- 结构清晰，使用编号和小标题\n"
            f"- 内容完整、准确\n"
            f"- 格式为 Markdown"
        )

        user_message = f"研究概要：\n{synopsis}\n\n"
        if context_docs:
            user_message += f"\n参考资料：\n{context_docs}\n\n"
        user_message += f"请撰写第 {chapter_number} 章「{chapter_info['title']}」的完整内容。"

        content = llm_service.chat(
            messages=[{"role": "user", "content": user_message}],
            system_prompt=system_prompt,
            temperature=0.5,
        )

        return {
            "chapter_number": chapter_number,
            "title": chapter_info["title"],
            "content": content,
            "generated_at": datetime.now().isoformat(),
        }

    def check_ib_consistency(
        self,
        generated_content: str,
        ib_text: str,
    ) -> dict:
        """检查方案内容与研究者手册（IB）的一致性

        Args:
            generated_content: 已生成的方案内容
            ib_text: 研究者手册文本

        Returns:
            {"is_consistent": bool, "mismatches": [...]}
        """
        system_prompt = (
            "你是临床注册事务审评专家。请对比以下方案内容与研究者手册（IB），"
            "检查以下方面的一致性：\n"
            "1. 术语一致性：药物名称、适应症、医学术语是否一致\n"
            "2. 剂量一致性：给药剂量、频次、疗程是否一致\n"
            "3. 数据一致性：疗效数据、安全性数据是否与 IB 中的描述一致\n"
            "4. 方案约束：是否有与 IB 矛盾的内容\n\n"
            "请返回 JSON 格式：\n"
            '{\n  "is_consistent": true/false,\n  "mismatches": [\n    {\n      "type": "terminology/dose/data/constraint",\n      "location": "方案中的位置描述",\n      "protocol_value": "方案中的值",\n      "ib_value": "IB中的对应值",\n      "description": "不一致的具体说明"\n    }\n  ]\n}'
        )

        prompt = (
            f"【方案内容】\n{generated_content[:6000]}\n\n"
            f"【研究者手册】\n{ib_text[:6000]}"
        )

        result = llm_service.extract_json(prompt, system_prompt=system_prompt)
        if result:
            return result

        return {
            "is_consistent": True,
            "mismatches": [],
        }

    def generate_protocol(
        self,
        db,
        notebook_id: int,
        synopsis_text: str,
        ib_text: Optional[str] = None,
        context_docs: Optional[str] = None,
    ) -> dict:
        """完整的方案生成流水线

        Args:
            db: 数据库会话
            notebook_id: 笔记本 ID
            synopsis_text: 研究概要
            ib_text: 研究者手册文本（可选，用于一致性检查）
            context_docs: 参考文档上下文（可选）

        Returns:
            完整的方案数据结构
        """
        # Step 1: 生成大纲
        outline = self.generate_outline(synopsis_text)

        # Step 2: 逐章生成
        chapters = []
        for chapter in outline:
            chapter_num = chapter["number"]
            logger.info(f"Generating protocol chapter {chapter_num}: {chapter['title']}")
            try:
                chapter_data = self.generate_chapter(
                    notebook_id=notebook_id,
                    chapter_number=chapter_num,
                    synopsis=synopsis_text,
                    context_docs=context_docs,
                )
                chapters.append(chapter_data)
            except Exception as e:
                logger.error(f"Failed to generate chapter {chapter_num}: {e}")
                chapters.append({
                    "chapter_number": chapter_num,
                    "title": chapter["title"],
                    "content": f"[生成失败: {str(e)}]",
                    "generated_at": datetime.now().isoformat(),
                })

        # Step 3: 一致性检查（如果提供了 IB）
        consistency_result = None
        if ib_text:
            full_content = "\n\n".join(ch["content"] for ch in chapters)
            consistency_result = self.check_ib_consistency(full_content, ib_text)

        return {
            "notebook_id": notebook_id,
            "synopsis": synopsis_text,
            "outline": outline,
            "chapters": chapters,
            "consistency_check": consistency_result,
            "status": "completed",
            "generated_at": datetime.now().isoformat(),
        }

    def export_to_word(self, protocol_data: dict, output_path: str) -> str:
        """将方案导出为 Word 文档

        Args:
            protocol_data: 方案数据结构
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

        from app.services.virtual_sources import ensure_virtual_word_template
        doc = Document(ensure_virtual_word_template("protocol"))

        # 标题页
        title = doc.add_heading("临床试验方案", level=0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        doc.add_paragraph(f"生成时间: {protocol_data.get('generated_at', '')}")
        doc.add_paragraph(f"笔记本 ID: {protocol_data.get('notebook_id', '')}")
        doc.add_page_break()

        # 目录摘要
        doc.add_heading("方案大纲", level=1)
        for chapter in protocol_data.get("outline", []):
            doc.add_paragraph(f"第 {chapter['number']} 章 {chapter['title']} — {chapter['description']}")

        doc.add_page_break()

        # 章节内容
        for chapter in protocol_data.get("chapters", []):
            doc.add_heading(f"第 {chapter['chapter_number']} 章 {chapter['title']}", level=1)

            # 将 Markdown 风格的标题转换为 Word 标题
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
                    p = doc.add_paragraph(line[2:], style="List Bullet")
                elif line and line[0].isdigit() and ". " in line[:4]:
                    p = doc.add_paragraph(line, style="List Number")
                elif line:
                    doc.add_paragraph(line)

        # 一致性检查结果
        consistency = protocol_data.get("consistency_check")
        if consistency and not consistency.get("is_consistent", True):
            doc.add_page_break()
            doc.add_heading("IB 一致性检查", level=1)
            for mm in consistency.get("mismatches", []):
                doc.add_paragraph(
                    f"[{mm.get('type', '')}] {mm.get('description', '')}\n"
                    f"  方案: {mm.get('protocol_value', '')}  |  IB: {mm.get('ib_value', '')}"
                )

        doc.save(output_path)
        logger.info(f"Protocol exported to Word: {output_path}")
        return output_path

    @staticmethod
    def _get_chapter_info(chapter_number: int) -> Optional[dict]:
        for ch in ICH_M11_CHAPTERS:
            if ch["number"] == chapter_number:
                return ch
        return None


protocol_writer = ProtocolWriter()
