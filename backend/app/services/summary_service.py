import logging
from typing import Optional
from sqlalchemy.orm import Session

from app.models.document import Document
from app.services.llm_service import llm_service
from app.services.document_service import DocumentService

logger = logging.getLogger(__name__)


class SummaryService:
    """文档和笔记本摘要生成服务"""

    def __init__(self):
        self.document_service = DocumentService()

    def generate_document_summary(
        self,
        db: Session,
        document_id: int,
        max_length: int = 500,
        custom_prompt: Optional[str] = None,
    ) -> Optional[str]:
        """
        为单个文档生成摘要

        Returns:
            摘要文本，失败返回 None
        """
        document = self.document_service.get_document(db, document_id)
        if not document:
            logger.warning(f"Document not found: id={document_id}")
            return None

        if not document.approved_for_ai or document.approved_content_hash != document.content_hash:
            raise ValueError("Source must be classified and approved before AI processing")

        # 获取文档文本
        text = self.document_service.get_document_text(db, document_id)
        if not text:
            logger.warning(f"Document has no text content: id={document_id}")
            return None

        # 截取文本（避免超出上下文窗口）
        truncated_text = text[:12000]

        prompt = custom_prompt or (
            "你是一位医学专家。请对以下医疗文档进行摘要，提取以下关键信息：\n"
            "1. 研究目的/背景\n"
            "2. 关键方法/设计\n"
            "3. 主要发现/结果\n"
            "4. 结论/意义\n"
            f"摘要不超过{max_length}字，使用简洁的专业语言。"
        )

        try:
            summary = llm_service.summarize_text(
                text=truncated_text,
                max_length=max_length,
                prompt=prompt,
            )

            # 更新数据库
            document.summary = summary
            db.commit()
            logger.info(f"Summary generated for document: id={document_id}")
            return summary
        except Exception as e:
            logger.error(f"Summary generation failed for document {document_id}: {e}")
            return None

    def generate_notebook_summary(
        self,
        db: Session,
        notebook_id: int,
        max_length: int = 1000,
    ) -> Optional[str]:
        """
        为整个笔记本生成综合摘要

        Returns:
            笔记本级别的综合摘要
        """
        documents, _ = self.document_service.list_documents(
            db, notebook_id=notebook_id, page_size=50
        )

        if not documents:
            return None

        # 收集每个文档的摘要或文件名
        doc_info_list = []
        for doc in documents:
            info = {
                "filename": doc.filename,
                "category": doc.doc_category,
                "summary": doc.summary,
            }
            doc_info_list.append(info)

        # 构建笔记本摘要的输入
        notebook_context = self._build_notebook_context(doc_info_list)

        prompt = (
            "以下是一个医疗知识库笔记本中包含的文档列表及其摘要。\n"
            "请为该笔记本生成一个综合摘要，概括整体内容和关键信息。\n"
            f"摘要不超过{max_length}字。\n\n"
            f"{notebook_context}"
        )

        try:
            summary = llm_service.chat(
                messages=[{"role": "user", "content": prompt}],
                system_prompt="你是一个医疗知识库摘要助手。",
                temperature=0.3,
                max_tokens=max_length * 2,
            )
            logger.info(f"Notebook summary generated: notebook_id={notebook_id}")
            return summary
        except Exception as e:
            logger.error(f"Notebook summary generation failed: {e}")
            return None

    def batch_generate_summaries(
        self,
        db: Session,
        notebook_id: int,
        document_ids: Optional[list[int]] = None,
    ) -> dict:
        """
        批量生成文档摘要

        Returns:
            {"success": int, "failed": int, "results": dict}
        """
        if document_ids:
            documents = [
                self.document_service.get_document(db, doc_id)
                for doc_id in document_ids
                if self.document_service.get_document(db, doc_id)
            ]
        else:
            documents, _ = self.document_service.list_documents(
                db, notebook_id=notebook_id, page_size=100
            )

        success_count = 0
        failed_count = 0
        results = {}

        for doc in documents:
            summary = self.generate_document_summary(db, doc.id)
            if summary:
                success_count += 1
                results[doc.id] = {"status": "success", "summary": summary}
            else:
                failed_count += 1
                results[doc.id] = {"status": "failed"}

        return {
            "success": success_count,
            "failed": failed_count,
            "results": results,
        }

    def _build_notebook_context(self, doc_info_list: list[dict]) -> str:
        """构建笔记本上下文文本"""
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


summary_service = SummaryService()
