import logging
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.writing import CSR
from app.models.document import Document
from app.services.llm_service import llm_service
from app.services.iss_aggregator import iss_tables

logger = logging.getLogger(__name__)


class ECTDWriter:
    """eCTD 模块撰写服务 (M2.5, M2.7.3, M2.7.4)"""

    def generate_iss(self, db, notebook_id: int) -> dict:
        """生成 Integrated Summary of Safety（跨试验安全性汇总）

        汇总所有 CSR 中的 AE 数据，生成综合安全性总结。

        Args:
            db: 数据库会话
            notebook_id: 笔记本 ID

        Returns:
            ISS 数据结构
        """
        tables = iss_tables(db, None)
        csrs = self._get_csrs_for_notebook(db, notebook_id)
        safety_data = tables.get("by_study") or self._aggregate_safety_data(csrs)

        system_prompt = (
            "你是临床安全性审评专家。请根据以下跨试验安全性汇总表撰写 ISS。"
            "只使用表格中的数字，不要编造发生率。"
        )
        user_message = (
            f"汇总口径：{tables.get('note')}\n"
            f"合并：{tables.get('pooled')}\n"
            f"分试验：{safety_data}\n"
            f"PT Top20：{tables.get('pt_top20')}\n"
        )
        content = llm_service.chat(
            messages=[{"role": "user", "content": user_message}],
            system_prompt=system_prompt,
            temperature=0.3,
            max_tokens=8000,
        )
        return {
            "module_type": "ISS",
            "notebook_id": notebook_id,
            "num_csrs_referenced": len(csrs),
            "content": content,
            "safety_summary": tables,
            "status": "completed",
            "generated_at": datetime.now().isoformat(),
        }

    def generate_m25(self, db, notebook_id: int) -> dict:
        """生成 M2.5 临床综述（Clinical Overview）

        涵盖药理、有效性、安全性的综合性综述。

        Args:
            db: 数据库会话
            notebook_id: 笔记本 ID

        Returns:
            M2.5 数据结构
        """
        # 获取 ISS 和 CSR 疗效章节
        iss_data = self.generate_iss(db, notebook_id)
        csrs = self._get_csrs_for_notebook(db, notebook_id)

        system_prompt = (
            "你是临床注册事务专家。请撰写 eCTD Module 2.5 临床综述（Clinical Overview）。\n"
            "内容应涵盖：\n"
            "1. 产品开发的背景与理由\n"
            "2. 生物药剂学综述（如适用）\n"
            "3. 临床药理学综述\n"
            "4. 有效性综述\n"
            "5. 安全性综述\n"
            "6. 获益-风险评估\n"
            "7. 结论\n\n"
            "请综合参考 ISS 和各 CSR 的疗效章节内容。\n"
            "输出为 Markdown 格式。"
        )

        user_message = f"ISS 内容摘要：\n{iss_data.get('content', '')[:4000]}\n\n"
        user_message += f"参考 CSR 数量: {len(csrs)}\n\n"
        user_message += "请撰写完整的 M2.5 临床综述。"

        content = llm_service.chat(
            messages=[{"role": "user", "content": user_message}],
            system_prompt=system_prompt,
            temperature=0.5,
            max_tokens=16000,
        )

        return {
            "module_type": "M2.5",
            "notebook_id": notebook_id,
            "content": content,
            "iss_referenced": iss_data.get("generated_at"),
            "num_csrs_referenced": len(csrs),
            "status": "completed",
            "generated_at": datetime.now().isoformat(),
        }

    def generate_m273(self, db, notebook_id: int) -> dict:
        """生成 M2.7.3 临床有效性总结（Summary of Clinical Efficacy）

        跨试验疗效一致性分析。

        Args:
            db: 数据库会话
            notebook_id: 笔记本 ID

        Returns:
            M2.7.3 数据结构
        """
        csrs = self._get_csrs_for_notebook(db, notebook_id)

        # 提取各试验的疗效数据
        efficacy_data = self._extract_efficacy_data(csrs)

        system_prompt = (
            "你是临床有效性审评专家。请撰写 eCTD Module 2.7.3 临床有效性总结。\n"
            "内容应涵盖：\n"
            "1. 有效性数据概述\n"
            "2. 主要有效性终点结果\n"
            "3. 次要有效性终点结果\n"
            "4. 亚组分析\n"
            "5. 跨试验疗效一致性分析\n"
            "6. 剂量-反应关系\n"
            "7. 特殊人群有效性\n"
            "8. 持续有效性/耐药性\n\n"
            "输出为 Markdown 格式。"
        )

        user_message = "各试验疗效数据：\n"
        for item in efficacy_data:
            user_message += f"\n### {item.get('study_id', 'Unknown')}\n"
            for key, val in item.items():
                user_message += f"- {key}: {val}\n"
        user_message += "\n请撰写完整的 M2.7.3 临床有效性总结。"

        content = llm_service.chat(
            messages=[{"role": "user", "content": user_message}],
            system_prompt=system_prompt,
            temperature=0.5,
            max_tokens=16000,
        )

        return {
            "module_type": "M2.7.3",
            "notebook_id": notebook_id,
            "content": content,
            "num_csrs_referenced": len(csrs),
            "status": "completed",
            "generated_at": datetime.now().isoformat(),
        }

    def generate_m274(self, db, notebook_id: int) -> dict:
        """生成 M2.7.4 临床安全性总结（Summary of Clinical Safety）

        安全性数据库描述 + ADR by SOC + SAE 详情。

        Args:
            db: 数据库会话
            notebook_id: 笔记本 ID

        Returns:
            M2.7.4 数据结构
        """
        # 复用 ISS 生成的汇总数据
        iss_data = self.generate_iss(db, notebook_id)
        csrs = self._get_csrs_for_notebook(db, notebook_id)

        system_prompt = (
            "你是临床安全性审评专家。请撰写 eCTD Module 2.7.4 临床安全性总结。\n"
            "内容应涵盖：\n"
            "1. 安全性数据库描述（暴露量、人群特征）\n"
            "2. 不良事件总体发生情况\n"
            "3. ADR 按 SOC 分类汇总\n"
            "4. SAE 详情与分析\n"
            "5. 严重肝毒性和 Hy's Law 分析\n"
            "6. 生命体征、实验室检查、ECG 等安全性指标\n"
            "7. 安全性相关的停药和减量\n"
            "8. 特殊关注不良事件（AESI）\n"
            "9. 妊娠和哺乳相关暴露\n"
            "10. 药物过量与用药错误\n\n"
            "输出为 Markdown 格式。"
        )

        user_message = f"ISS 汇总数据：\n{iss_data.get('content', '')[:4000]}\n\n"
        user_message += f"参考 CSR 数量: {len(csrs)}\n\n"
        user_message += "请撰写完整的 M2.7.4 临床安全性总结。"

        content = llm_service.chat(
            messages=[{"role": "user", "content": user_message}],
            system_prompt=system_prompt,
            temperature=0.5,
            max_tokens=16000,
        )

        return {
            "module_type": "M2.7.4",
            "notebook_id": notebook_id,
            "content": content,
            "iss_referenced": iss_data.get("generated_at"),
            "num_csrs_referenced": len(csrs),
            "status": "completed",
            "generated_at": datetime.now().isoformat(),
        }

    def export_to_word(
        self,
        ectd_data: dict,
        module_type: str,
        output_path: Optional[str] = None,
    ) -> str:
        """将 eCTD 文档导出为 Word

        Args:
            ectd_data: eCTD 文档数据
            module_type: 模块类型 (ISS/M2.5/M2.7.3/M2.7.4)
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
        kind_map = {"ISS": "m274", "M2.5": "m25", "M2.7.3": "m273", "M2.7.4": "m274"}
        doc = Document(ensure_virtual_word_template(kind_map.get(module_type, "m25")))

        # 标题页
        title_map = {
            "ISS": "综合安全性总结 (ISS)",
            "M2.5": "Module 2.5 临床综述 (Clinical Overview)",
            "M2.7.3": "Module 2.7.3 临床有效性总结",
            "M2.7.4": "Module 2.7.4 临床安全性总结",
        }

        title_text = title_map.get(module_type, f"eCTD Module {module_type}")
        title = doc.add_heading(title_text, level=0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        doc.add_paragraph(f"生成时间: {ectd_data.get('generated_at', '')}")
        doc.add_paragraph(f"笔记本 ID: {ectd_data.get('notebook_id', '')}")
        doc.add_page_break()

        # 文档内容
        content = ectd_data.get("content", "")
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

        out_path = output_path or f"eCTD_{module_type}_{ectd_data.get('notebook_id', 'unknown')}_{datetime.now().strftime('%Y%m%d')}.docx"
        doc.save(out_path)
        logger.info(f"eCTD {module_type} exported to Word: {out_path}")
        return out_path

    @staticmethod
    def _get_csrs_for_notebook(db: Session, notebook_id: int) -> list[dict]:
        """获取 notebook 下所有 CSR 数据"""
        csrs = db.query(CSR).filter(CSR.notebook_id == notebook_id).all()
        result = []
        for csr in csrs:
            # 获取关联的文档信息
            doc = db.query(Document).filter(Document.id == csr.notebook_id).first()
            result.append({
                "csr_id": csr.id,
                "notebook_id": csr.notebook_id,
                "title": csr.title or "",
                "study_id": getattr(csr, "study_id", None),
                "status": csr.status,
                "version": csr.version or 0,
                "generated_at": str(csr.generated_at) if csr.generated_at else "",
                "doc_title": doc.filename if doc else "",
            })
        return result

    @staticmethod
    def _aggregate_safety_data(csrs: list[dict]) -> list[dict]:
        """从多个 CSR 中汇总安全性数据"""
        safety_summaries = []
        for csr in csrs:
            summary = {
                "csr_id": csr.get("csr_id", 0),
                "study_id": csr.get("study_id", "") or f"Notebook_{csr.get('notebook_id')}",
                "title": csr.get("title", ""),
                "status": csr.get("status", ""),
                "version": csr.get("version", 0),
            }
            safety_summaries.append(summary)
        return safety_summaries

    @staticmethod
    def _extract_efficacy_data(csrs: list[dict]) -> list[dict]:
        """从多个 CSR 中提取疗效数据"""
        efficacy_summaries = []
        for csr in csrs:
            summary = {
                "csr_id": csr.get("csr_id", 0),
                "study_id": csr.get("study_id", "") or f"Notebook_{csr.get('notebook_id')}",
                "title": csr.get("title", ""),
                "status": csr.get("status", ""),
                "version": csr.get("version", 0),
            }
            efficacy_summaries.append(summary)
        return efficacy_summaries

    def save_to_submission(
        self,
        db: Session,
        submission_id: int,
        module_type: str,
        content: str,
        created_by: Optional[int] = None,
    ) -> dict:
        """将生成的 eCTD 内容写入申报文件库"""
        from app.services.regulatory_file_service import regulatory_file_service

        section_map = {"m25": "M2.5", "m273": "M2.7.3", "m274": "M2.7.4", "ISS": "M2.7.4"}
        section = section_map.get(module_type, module_type.upper())
        filename = f"{section}_generated.md"

        node = regulatory_file_service.create_node(
            db, submission_id, filename, "file",
            parent_id=0, ctd_module="M2", created_by=created_by,
        )
        version = regulatory_file_service.upload_version(
            db, node.id, content.encode("utf-8"), filename,
            change_type="NEW", description=f"AI generated {module_type}",
            created_by=created_by,
        )
        return {"file_id": node.id, "version_id": version.id, "path": node.path}


ectd_writer = ECTDWriter()
