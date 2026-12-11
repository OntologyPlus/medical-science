import os
import zipfile
import logging
import json
from typing import Optional
from datetime import datetime
from sqlalchemy.orm import Session

from app.models.notebook import Notebook
from app.models.document import Document
from app.models.handover import HandoverPackage, HandoverStatus
from app.services.notebook_service import notebook_service
from app.services.document_service import DocumentService
from app.services.summary_service import summary_service
from app.services.timeline_service import timeline_service
from app.services.completeness_service import completeness_service
from app.services.llm_service import llm_service

logger = logging.getLogger(__name__)


class HandoverService:
    """生成笔记本交接包服务"""

    def __init__(self):
        self.document_service = DocumentService()

    # ------------------------------------------------------------------
    # 2.4.3 新增方法
    # ------------------------------------------------------------------

    def generate_project_summary(self, db: Session, notebook_id: int) -> Optional[str]:
        """AI生成项目要点摘要：研究概述/入排概要/疗效安全性概要/当前状态"""
        notebook = notebook_service.get_notebook(db, notebook_id)
        if not notebook:
            return None

        documents, _ = self.document_service.list_documents(
            db, notebook_id=notebook_id, page_size=500
        )

        doc_info_list = []
        for doc in documents:
            summary = doc.summary
            if not summary:
                summary = summary_service.generate_document_summary(db, doc.id) or "(暂无摘要)"
            doc_info_list.append({
                "filename": doc.filename,
                "category": doc.doc_category or "未分类",
                "summary": summary,
            })

        context = self._build_doc_context(doc_info_list)

        prompt = (
            "你是一位资深临床研究专家。请基于以下项目文档信息，生成一份项目要点摘要，"
            "包含以下四个部分：\n\n"
            "1. **研究概述**：适应症、分期、研究设计（如随机/双盲/对照等）\n"
            "2. **主要入排标准概要**：关键纳入和排除条件\n"
            "3. **主要疗效/安全性结果概要**：终点指标、疗效数据、SAE/AE 概况\n"
            "4. **项目当前状态与待办事项**：项目所处阶段、待解决问题\n\n"
            "请使用专业简洁的中文，每个部分200-400字。\n\n"
            f"项目名称：{notebook.name}\n"
            f"疾病领域：{notebook.disease_area or '未指定'}\n\n"
            f"文档信息：\n{context}"
        )

        try:
            summary = llm_service.chat(
                messages=[{"role": "user", "content": prompt}],
                system_prompt="你是一个临床研究项目交接助手，擅长提炼项目核心要点。",
                temperature=0.3,
                max_tokens=3000,
            )
            return summary
        except Exception as e:
            logger.error(f"Project summary generation failed: {e}")
            return None

    def generate_onboarding_path(self, db: Session, notebook_id: int) -> Optional[list[dict]]:
        """AI生成新人上手路径：按重要性排序文档学习顺序"""
        documents, _ = self.document_service.list_documents(
            db, notebook_id=notebook_id, page_size=500
        )

        if not documents:
            return []

        doc_info_list = []
        for doc in documents:
            summary = doc.summary or "(暂无摘要)"
            doc_info_list.append({
                "document_id": doc.id,
                "filename": doc.filename,
                "category": doc.doc_category or "未分类",
                "summary": summary,
            })

        context = json.dumps(doc_info_list, ensure_ascii=False, indent=2)

        prompt = (
            "你是一位临床研究培训专家。以下是一个临床研究知识库中的文档列表（含分类和摘要）。\n"
            "请为新人制定一个按重要性排序的文档学习路径，返回 JSON 数组格式，每个元素包含：\n"
            '- "order": 学习顺序（从1开始）\n'
            '- "document_id": 文档ID\n'
            '- "filename": 文件名\n'
            '- "reason": 推荐理由（为什么新人应该先看这个文档）\n\n'
            "排序原则：\n"
            "1. 研究方案/IB等核心文档优先\n"
            "2. 摘要/概览性文档优先于详细数据\n"
            "3. CSR等总结性文档放在中间\n"
            "4. 文献/竞品分析放在后面\n\n"
            "只输出 JSON 数组，不要其他文字。\n\n"
            f"文档列表：\n{context}"
        )

        try:
            result = llm_service.extract_json(prompt, temperature=0.3)
            if result and isinstance(result, list):
                return result
            return None
        except Exception as e:
            logger.error(f"Onboarding path generation failed: {e}")
            return None

    def assess_risk(self, db: Session, notebook_id: int) -> dict:
        """动态风险评估：基于文档完整性/类别覆盖/数量 → 风险评级"""
        factors = []

        # 1. 基于文档完整性评分
        completeness = completeness_service.check_notebook_completeness(db, notebook_id)
        overall_score = completeness.get("overall_score", 0)

        if overall_score < 40:
            factors.append({
                "name": "文档完整性低",
                "severity": "high",
                "description": f"文档完整性评分仅 {overall_score} 分，大量文档缺少摘要或未索引",
            })
        elif overall_score < 70:
            factors.append({
                "name": "文档完整性中等",
                "severity": "medium",
                "description": f"文档完整性评分 {overall_score} 分，部分文档信息不完整",
            })
        else:
            factors.append({
                "name": "文档完整性良好",
                "severity": "low",
                "description": f"文档完整性评分 {overall_score} 分",
            })

        # 2. 基于类别覆盖
        category_coverage = completeness.get("category_coverage", {})
        missing_critical = []
        for cat, info in category_coverage.items():
            if info.get("count", 0) == 0 and cat in ("方案", "IB", "CSR"):
                missing_critical.append(cat)

        if missing_critical:
            factors.append({
                "name": "关键文档类别缺失",
                "severity": "high",
                "description": f"缺少以下关键类别文档: {', '.join(missing_critical)}",
            })

        # 3. 基于文档数量
        doc_count = completeness.get("document_count", 0)
        if doc_count == 0:
            factors.append({
                "name": "无文档",
                "severity": "high",
                "description": "笔记本中没有任何文档",
            })
        elif doc_count < 3:
            factors.append({
                "name": "文档数量不足",
                "severity": "medium",
                "description": f"仅有 {doc_count} 个文档，信息覆盖可能不充分",
            })

        # 4. 摘要覆盖率
        suggestions = completeness.get("suggestions", [])
        if any("摘要" in s for s in suggestions):
            factors.append({
                "name": "摘要覆盖率低",
                "severity": "medium",
                "description": "大量文档缺少摘要，影响信息快速获取",
            })

        # 综合评定风险等级
        high_count = sum(1 for f in factors if f["severity"] == "high")
        medium_count = sum(1 for f in factors if f["severity"] == "medium")

        if high_count >= 2 or high_count >= 1 and medium_count >= 2:
            level = "high"
        elif high_count >= 1 or medium_count >= 2:
            level = "medium"
        else:
            level = "low"

        return {"level": level, "factors": factors}

    def generate_onboarding_questions(self, db: Session, notebook_id: int) -> list[dict]:
        """基于文档内容LLM动态生成引导问题"""
        notebook = notebook_service.get_notebook(db, notebook_id)
        if not notebook:
            return []

        documents, _ = self.document_service.list_documents(
            db, notebook_id=notebook_id, page_size=50
        )

        if not documents:
            return []

        # 收集文档摘要作为上下文
        doc_info_list = []
        for doc in documents:
            summary = doc.summary or "(暂无摘要)"
            doc_info_list.append({
                "filename": doc.filename,
                "category": doc.doc_category or "未分类",
                "summary": summary[:300],  # 截取避免过长
            })

        context = json.dumps(doc_info_list, ensure_ascii=False, indent=2)

        prompt = (
            "你是一位临床研究培训专家。基于以下项目文档信息，请生成5-8个引导问题，"
            "帮助新人快速了解项目关键信息。\n\n"
            "要求：\n"
            "- 问题应涵盖研究设计、入排标准、疗效/安全性、项目状态等关键方面\n"
            "- 每个问题附带简短提示(hint)，指引新人去哪里找答案\n"
            "- 返回 JSON 数组格式，每个元素包含：\n"
            '  - "question": 问题内容\n'
            '  - "category": 分类 (general/disease/document)\n'
            '  - "hint": 查找提示\n\n'
            "只输出 JSON 数组，不要其他文字。\n\n"
            f"项目名称：{notebook.name}\n"
            f"疾病领域：{notebook.disease_area or '未指定'}\n\n"
            f"文档信息：\n{context}"
        )

        try:
            result = llm_service.extract_json(prompt, temperature=0.5)
            if result and isinstance(result, list):
                return result
            return []
        except Exception as e:
            logger.error(f"Onboarding questions generation failed: {e}")
            return []

    # ------------------------------------------------------------------
    # 原有方法（增强为使用数据库模型）
    # ------------------------------------------------------------------

    def generate_handover(
        self,
        db: Session,
        notebook_id: int,
        title: Optional[str] = None,
        output_dir: Optional[str] = None,
    ) -> Optional[HandoverPackage]:
        """
        生成笔记本交接包，包含：
        1. 项目要点摘要（AI生成）
        2. 新人上手路径（AI生成）
        3. 动态风险评估
        4. 笔记本元信息、文档列表及摘要、时间线
        5. 所有源文件（压缩包）

        Returns:
            HandoverPackage 数据库记录，失败返回 None
        """
        notebook = notebook_service.get_notebook(db, notebook_id)
        if not notebook:
            logger.warning(f"Notebook not found: id={notebook_id}")
            return None

        # 创建数据库记录
        package = HandoverPackage(
            notebook_id=notebook_id,
            title=title or f"{notebook.name} - 交接包",
            status=HandoverStatus.draft,
            created_by=2,
        )
        db.add(package)
        db.commit()
        db.refresh(package)

        # 生成项目摘要
        try:
            summary = self.generate_project_summary(db, notebook_id)
            package.summary = summary
        except Exception as e:
            logger.error(f"Summary generation failed: {e}")

        # 生成新人上手路径
        try:
            onboarding_path = self.generate_onboarding_path(db, notebook_id)
            package.onboarding_path = onboarding_path
        except Exception as e:
            logger.error(f"Onboarding path generation failed: {e}")

        # 风险评估
        try:
            risk_result = self.assess_risk(db, notebook_id)
            package.risk_level = risk_result["level"]
            package.risk_assessment = risk_result
        except Exception as e:
            logger.error(f"Risk assessment failed: {e}")

        # 准备交接包数据
        handover_data = self._prepare_handover_data(db, notebook)

        # 确定输出目录
        if output_dir is None:
            output_dir = os.path.join(
                os.path.abspath("./handovers"),
                f"handover_{notebook_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            )
        os.makedirs(output_dir, exist_ok=True)

        zip_path = os.path.join(output_dir, f"handover_{notebook_id}.zip")

        try:
            self._create_zip_package(db, output_dir, zip_path, handover_data, notebook)
            package.zip_file_path = zip_path
            package.status = HandoverStatus.ready
            logger.info(f"Handover package created: {zip_path}")
        except Exception as e:
            logger.error(f"Handover generation failed: {e}")
            package.status = HandoverStatus.draft

        db.commit()
        db.refresh(package)
        return package

    def get_handover_packages(self, db: Session, notebook_id: int) -> list[HandoverPackage]:
        """获取笔记本的所有交接包"""
        return (
            db.query(HandoverPackage)
            .filter(HandoverPackage.notebook_id == notebook_id)
            .order_by(HandoverPackage.created_at.desc())
            .all()
        )

    def get_handover_package(self, db: Session, package_id: int) -> Optional[HandoverPackage]:
        """获取单个交接包"""
        return db.query(HandoverPackage).filter(HandoverPackage.id == package_id).first()

    def _prepare_handover_data(self, db: Session, notebook: Notebook) -> dict:
        """准备交接包所需的数据"""
        # 获取文档列表
        documents, _ = self.document_service.list_documents(
            db, notebook_id=notebook.id, page_size=500
        )

        # 文档摘要
        doc_summaries = []
        for doc in documents:
            summary = doc.summary
            if not summary:
                summary = summary_service.generate_document_summary(db, doc.id)

            doc_summaries.append({
                "id": doc.id,
                "filename": doc.filename,
                "file_type": doc.file_type,
                "category": doc.doc_category,
                "page_count": doc.page_count,
                "summary": summary,
                "uploaded_at": doc.created_at.isoformat() if doc.created_at else None,
            })

        # 时间线
        timeline = timeline_service.extract_timeline_from_notebook(db, notebook.id)

        # 成员信息
        members = notebook_service.get_members(db, notebook.id)
        member_list = [
            {
                "user_id": m.user_id,
                "role": m.role.value if hasattr(m.role, "value") else str(m.role),
                "joined_at": m.joined_at.isoformat() if m.joined_at else None,
            }
            for m in members
        ]

        # 统计信息
        stats = notebook_service.get_notebook_stats(db, notebook.id)

        return {
            "notebook": {
                "id": notebook.id,
                "name": notebook.name,
                "description": notebook.description,
                "disease_area": notebook.disease_area,
                "created_by": notebook.created_by,
                "created_at": notebook.created_at.isoformat() if notebook.created_at else None,
                "updated_at": notebook.updated_at.isoformat() if notebook.updated_at else None,
            },
            "members": member_list,
            "stats": stats,
            "documents": doc_summaries,
            "timeline": timeline,
            "generated_at": datetime.now().isoformat(),
        }

    def _create_zip_package(
        self,
        db: Session,
        output_dir: str,
        zip_path: str,
        handover_data: dict,
        notebook: Notebook,
    ):
        """创建交接包 ZIP 文件"""
        # 写入元数据 JSON
        metadata_path = os.path.join(output_dir, "metadata.json")
        with open(metadata_path, "w", encoding="utf-8") as f:
            json.dump(handover_data, f, ensure_ascii=False, indent=2)

        # 写入摘要报告
        report_path = os.path.join(output_dir, "summary_report.md")
        self._write_summary_report(report_path, handover_data)

        # 复制源文件到临时目录
        source_files_dir = os.path.join(output_dir, "source_files")
        os.makedirs(source_files_dir, exist_ok=True)
        self._copy_source_files(db, source_files_dir, handover_data["documents"])

        # 打包为 ZIP
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(output_dir):
                for file in files:
                    if file == f"handover_{notebook.id}.zip":
                        continue
                    file_path = os.path.join(root, file)
                    arcname = os.path.relpath(file_path, output_dir)
                    zf.write(file_path, arcname)

    def _write_summary_report(self, report_path: str, data: dict):
        """生成 Markdown 格式的摘要报告"""
        notebook = data["notebook"]
        docs = data["documents"]
        timeline = data["timeline"]

        lines = [
            f"# {notebook['name']} - 交接报告",
            "",
            f"- **疾病领域**: {notebook.get('disease_area') or '未指定'}",
            f"- **文档数量**: {len(docs)}",
            f"- **生成时间**: {data['generated_at']}",
            "",
            "## 文档清单",
            "",
        ]

        for i, doc in enumerate(docs, 1):
            lines.append(f"### {i}. {doc['filename']}")
            if doc.get("category"):
                lines.append(f"- **类别**: {doc['category']}")
            if doc.get("page_count"):
                lines.append(f"- **页数**: {doc['page_count']}")
            if doc.get("summary"):
                lines.append(f"- **摘要**: {doc['summary']}")
            lines.append("")

        if timeline:
            lines.append("## 时间线")
            lines.append("")
            for event in timeline:
                lines.append(f"- **{event['date']}**: {event['event']}")
            lines.append("")

        with open(report_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    def _copy_source_files(self, db: Session, dest_dir: str, documents: list[dict]):
        """复制源文件到交接包"""
        for doc_info in documents:
            doc = self.document_service.get_document(db, document_id=doc_info["id"])
            if doc and doc.file_path and os.path.exists(doc.file_path):
                dest_path = os.path.join(dest_dir, doc.filename)
                # 处理文件名冲突
                if os.path.exists(dest_path):
                    base, ext = os.path.splitext(doc.filename)
                    dest_path = os.path.join(dest_dir, f"{base}_{doc.id}{ext}")
                try:
                    import shutil
                    shutil.copy2(doc.file_path, dest_path)
                except Exception as e:
                    logger.warning(f"Failed to copy file {doc.file_path}: {e}")

    def _build_doc_context(self, doc_info_list: list[dict]) -> str:
        """构建文档上下文文本"""
        parts = []
        for i, info in enumerate(doc_info_list):
            part = f"文档 {i+1}: {info['filename']}"
            if info.get("category"):
                part += f" [类别: {info['category']}]"
            if info.get("summary"):
                part += f"\n  摘要: {info['summary']}"
            else:
                part += "\n  摘要: (暂无)"
            parts.append(part)
        return "\n\n".join(parts)


handover_service = HandoverService()
