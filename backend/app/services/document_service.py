import os
import uuid
import hashlib
import logging
from pathlib import Path
from typing import Optional
from sqlalchemy.orm import Session

from app.models.document import Document, SourceType
from app.models.notebook import Notebook
from app.config import settings
from app.elasticsearch_client import es_client
from app.utils.pdf_parser import parse_pdf
from app.utils.docx_parser import parse_docx
from app.utils.chunking import chunk_text_hybrid

logger = logging.getLogger(__name__)

SUPPORTED_FILE_TYPES = {"pdf", "docx", "xlsx", "txt"}


class DocumentService:
    """文档上传、解析、分块和 ES 索引服务"""

    def __init__(self):
        self.upload_dir = os.path.abspath(settings.upload_dir)
        os.makedirs(self.upload_dir, exist_ok=True)

    def _compute_content_hash(self, content: str, notebook_id: int) -> str:
        """计算内容哈希，用于变更检测"""
        raw = content if isinstance(content, bytes) else content.encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def _compute_unique_identifier_hash(self, filename: str, notebook_id: int) -> str:
        """计算唯一标识哈希，用于去重"""
        return hashlib.sha256(f"document:{filename}:{notebook_id}".encode()).hexdigest()

    def upload_document(
        self,
        db: Session,
        notebook_id: int,
        filename: str,
        file_content: bytes,
        source_type: SourceType = SourceType.internal,
        doc_category: Optional[str] = None,
    ) -> Document:
        """上传并保存文档文件，支持去重和变更检测"""
        # 验证 notebook 存在
        notebook = db.query(Notebook).filter(Notebook.id == notebook_id).first()
        if not notebook:
            raise ValueError(f"Notebook {notebook_id} not found")

        # 确定文件类型
        file_type = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if file_type not in SUPPORTED_FILE_TYPES:
            raise ValueError(f"Unsupported file type: {file_type}")

        # 计算哈希
        content_str = file_content
        content_hash = self._compute_content_hash(content_str, notebook_id)
        unique_identifier_hash = self._compute_unique_identifier_hash(filename, notebook_id)

        # 去重检测：先查同 notebook 下相同 content_hash 的文档
        existing_by_content = (
            db.query(Document)
            .filter(Document.notebook_id == notebook_id, Document.content_hash == content_hash)
            .first()
        )
        if existing_by_content:
            # 内容完全相同，更新已有文档（重新解析+索引）
            logger.info(f"Document with same content found: id={existing_by_content.id}, re-processing")
            # 更新物理文件
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            file_path = os.path.join(self.upload_dir, unique_filename)
            with open(file_path, "wb") as f:
                f.write(file_content)
            if existing_by_content.file_path and os.path.exists(existing_by_content.file_path):
                os.remove(existing_by_content.file_path)
            existing_by_content.file_path = file_path
            existing_by_content.filename = filename
            existing_by_content.file_type = file_type
            existing_by_content.source_type = source_type
            existing_by_content.doc_category = doc_category
            existing_by_content.content_hash = content_hash
            existing_by_content.unique_identifier_hash = unique_identifier_hash
            try:
                self._process_document(db, existing_by_content)
            except Exception as e:
                logger.error(f"Document processing failed: id={existing_by_content.id}, error={e}")
                existing_by_content.summary = f"Processing failed: {str(e)}"
            db.commit()
            db.refresh(existing_by_content)
            return existing_by_content

        # 去重检测：同文件名但内容变了
        existing_by_identifier = (
            db.query(Document)
            .filter(Document.unique_identifier_hash == unique_identifier_hash)
            .first()
        )
        if existing_by_identifier:
            # 同文件名但内容变了，更新
            logger.info(f"Document with same identifier but different content: id={existing_by_identifier.id}, updating")
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            file_path = os.path.join(self.upload_dir, unique_filename)
            with open(file_path, "wb") as f:
                f.write(file_content)
            if existing_by_identifier.file_path and os.path.exists(existing_by_identifier.file_path):
                os.remove(existing_by_identifier.file_path)
            existing_by_identifier.file_path = file_path
            existing_by_identifier.filename = filename
            existing_by_identifier.file_type = file_type
            existing_by_identifier.source_type = source_type
            existing_by_identifier.doc_category = doc_category
            existing_by_identifier.content_hash = content_hash
            existing_by_identifier.unique_identifier_hash = unique_identifier_hash
            try:
                self._process_document(db, existing_by_identifier)
            except Exception as e:
                logger.error(f"Document processing failed: id={existing_by_identifier.id}, error={e}")
                existing_by_identifier.summary = f"Processing failed: {str(e)}"
            db.commit()
            db.refresh(existing_by_identifier)
            return existing_by_identifier

        # 全新文档：生成唯一文件名并保存
        unique_filename = f"{uuid.uuid4().hex}_{filename}"
        file_path = os.path.join(self.upload_dir, unique_filename)
        with open(file_path, "wb") as f:
            f.write(file_content)

        # 创建文档记录
        document = Document(
            notebook_id=notebook_id,
            filename=filename,
            file_type=file_type,
            source_type=source_type,
            doc_category=doc_category,
            file_path=file_path,
            content_hash=content_hash,
            unique_identifier_hash=unique_identifier_hash,
        )
        db.add(document)
        db.flush()

        # 解析并索引
        try:
            self._process_document(db, document)
        except Exception as e:
            logger.error(f"Document processing failed: id={document.id}, error={e}")
            # 不中断上传流程，标记为处理失败
            document.summary = f"Processing failed: {str(e)}"

        db.commit()
        db.refresh(document)
        logger.info(f"Document uploaded: id={document.id}, filename={filename}")
        return document

    def _process_document(self, db: Session, document: Document):
        """解析文档、分块并索引到 ES"""
        if not document.file_path or not os.path.exists(document.file_path):
            raise FileNotFoundError(f"Document file not found: {document.file_path}")

        # 解析文档
        parsed = self._parse_file(document.file_path, document.file_type)
        document.page_count = parsed.get("page_count", 0)

        full_text = parsed.get("text", "")
        if not full_text.strip():
            logger.warning(f"Document has no extractable text: id={document.id}")
            return

        # 分块
        metadata = {
            "notebook_id": document.notebook_id,
            "document_id": document.id,
            "filename": document.filename,
            "doc_category": document.doc_category,
            "document_hash": document.content_hash,
        }
        chunks = chunk_text_hybrid(
            text=full_text,
            metadata=metadata,
            max_tokens=1000,
            overlap_tokens=100,
        )

        # 生成 embedding 并索引到 ES
        from app.services.embedding_service import embedding_service, EmbeddingNotConfigured
        if not document.approved_for_ai or document.approved_content_hash != document.content_hash:
            # Unreviewed uploads stay inside local search storage.
            es_client.index_chunks_bulk(chunks)
            return
        try:
            embedding_service.index_chunks(chunks)
        except EmbeddingNotConfigured as e:
            logger.warning("跳过向量索引: %s", e)
            es_client.index_chunks_bulk(chunks)

    def _parse_file(self, file_path: str, file_type: str) -> dict:
        """根据文件类型解析文档"""
        parsers = {
            "pdf": parse_pdf,
            "docx": parse_docx,
        }
        parser = parsers.get(file_type)
        if parser:
            return parser(file_path)

        # txt 等纯文本文件直接读取
        if file_type == "txt":
            with open(file_path, "r", encoding="utf-8") as f:
                text = f.read()
            return {"text": text, "page_count": 0}

        # xlsx 等暂不支持解析内容
        return {"text": "", "page_count": 0}

    def get_document(self, db: Session, document_id: int) -> Optional[Document]:
        """获取文档详情"""
        return db.query(Document).filter(Document.id == document_id, Document.is_deleted.is_(False)).first()

    def list_documents(
        self,
        db: Session,
        notebook_id: Optional[int] = None,
        doc_category: Optional[str] = None,
        source_type: Optional[SourceType] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Document], int]:
        """获取文档列表"""
        query = db.query(Document)

        if notebook_id:
            query = query.filter(Document.notebook_id == notebook_id)
        if doc_category:
            query = query.filter(Document.doc_category == doc_category)
        if source_type:
            query = query.filter(Document.source_type == source_type)

        total = query.count()
        documents = (
            query.order_by(Document.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return documents, total

    def delete_document(self, db: Session, document_id: int) -> bool:
        """删除文档，同时清理 ES 中的 chunks"""
        document = db.query(Document).filter(Document.id == document_id).first()
        if not document:
            return False

        # 删除 ES 中的索引
        es_client.delete_by_document(document_id)

        # Retain the original source for evidence/audit retention.
        document.is_deleted = True
        document.approved_for_ai = False
        db.commit()
        logger.info(f"Document deleted: id={document_id}")
        return True

    def get_chunks(
        self,
        document_id: int,
        page: int = 1,
        page_size: int = 50,
    ) -> list[dict]:
        """获取文档的所有 chunks（从 ES 查询）"""
        # ES 不支持分页式获取所有 chunks，这里使用 scroll 或大 size 查询
        from app.elasticsearch_client import ElasticsearchClient

        try:
            response = es_client.client.search(
                index=settings.es_index_name,
                body={
                    "query": {"term": {"document_id": document_id}},
                    "sort": [{"chunk_index": {"order": "asc"}}],
                    "size": page_size,
                    "from": (page - 1) * page_size,
                    "_source": True,
                },
            )
            return [hit["_source"] for hit in response["hits"]["hits"]]
        except Exception as e:
            logger.error(f"Failed to get chunks for document {document_id}: {e}")
            return []

    def reindex_document(self, db: Session, document_id: int) -> bool:
        """重新索引文档到 ES"""
        document = db.query(Document).filter(Document.id == document_id).first()
        if not document or document.is_deleted or not document.file_path:
            return False

        try:
            # Approval is bound to the actual bytes, including legacy uploads.
            path = Path(document.file_path).resolve()
            if not path.is_relative_to(Path(settings.upload_dir).resolve()):
                raise ValueError("Document outside controlled storage")
            raw = path.read_bytes()
            content_hash = self._compute_content_hash(raw, document.notebook_id)
            if content_hash != document.content_hash:
                document.content_hash = content_hash
                document.approved_for_ai = False
                document.approved_content_hash = None
            # Persist revocation even if an external index operation fails.
            db.commit()
            es_client.delete_by_document(document_id)
            self._process_document(db, document)
            db.commit()
            logger.info(f"Document reindexed: id={document_id}")
            return True
        except Exception as e:
            db.rollback()
            logger.error(f"Reindex failed for document {document_id}: {e}")
            return False

    def get_document_text(self, db: Session, document_id: int) -> Optional[str]:
        """获取文档原始文本内容"""
        document = self.get_document(db, document_id)
        if not document or not document.file_path:
            return None

        if not os.path.exists(document.file_path):
            return None

        parsed = self._parse_file(document.file_path, document.file_type)
        return parsed.get("text")

    def find_approved_study_docs(
        self,
        db: Session,
        notebook_id: int,
        doc_kinds: Optional[list[str]] = None,
        quote: Optional[str] = None,
        study_id: Optional[int] = None,
        approved_only: bool = True,
    ) -> dict:
        """定位批准版方案/SAP：按分类与 AI 批准标记筛选，并可定位原文片段。"""
        kind_aliases = {
            "protocol": {"protocol", "方案", "protocol_sap", "ich_m11"},
            "sap": {"sap", "统计计划", "统计分析计划", "statistical_analysis_plan"},
        }
        requested = [k.lower() for k in (doc_kinds or ["protocol", "sap"])]
        allowed_categories = set()
        for kind in requested:
            allowed_categories |= kind_aliases.get(kind, {kind})

        query = db.query(Document).filter(
            Document.notebook_id == notebook_id,
            Document.is_deleted.is_(False),
        )
        if approved_only:
            query = query.filter(Document.approved_for_ai.is_(True))
        if study_id is not None:
            query = query.filter(Document.study_id == study_id)

        documents = query.order_by(Document.created_at.desc()).all()
        hits = []
        for doc in documents:
            category = (doc.doc_category or "").strip().lower()
            filename = doc.filename or ""
            filename_l = filename.lower()
            kind = None
            if category in kind_aliases["protocol"] or "protocol" in filename_l or "方案" in filename:
                kind = "protocol"
            elif category in kind_aliases["sap"] or filename_l.endswith(".sap") or " sap" in f" {filename_l}" or "统计分析计划" in filename or "统计计划" in filename:
                kind = "sap"
            elif category in allowed_categories:
                kind = category if category in requested else next(
                    (k for k, aliases in kind_aliases.items() if category in aliases),
                    category,
                )
            if not kind:
                continue
            if requested and kind not in requested and category not in allowed_categories:
                continue

            version_ok = bool(
                doc.approved_for_ai
                and doc.content_hash
                and doc.approved_content_hash
                and doc.content_hash == doc.approved_content_hash
            )
            excerpt = None
            page_number = None
            section_title = None
            if quote:
                needle = quote.strip()
                if needle:
                    for chunk in self.get_chunks(doc.id, page=1, page_size=200):
                        content = chunk.get("content") or ""
                        if needle.lower() in content.lower():
                            idx = content.lower().find(needle.lower())
                            start = max(0, idx - 40)
                            end = min(len(content), idx + len(needle) + 80)
                            excerpt = content[start:end]
                            page_number = chunk.get("page_number")
                            section_title = chunk.get("section_title")
                            break
                    if excerpt is None:
                        continue

            hits.append({
                "id": doc.id,
                "filename": doc.filename,
                "doc_category": doc.doc_category,
                "kind": kind or category or "unknown",
                "classification": doc.classification,
                "approved_for_ai": bool(doc.approved_for_ai),
                "version_confirmed": version_ok,
                "content_hash": doc.content_hash,
                "approved_content_hash": doc.approved_content_hash,
                "study_id": doc.study_id,
                "page_count": doc.page_count,
                "created_at": doc.created_at.isoformat() if doc.created_at else None,
                "quote_match": {
                    "page_number": page_number,
                    "section_title": section_title,
                    "excerpt": excerpt,
                } if quote else None,
            })

        return {
            "notebook_id": notebook_id,
            "requested_kinds": requested,
            "approved_only": approved_only,
            "quote": quote,
            "total": len(hits),
            "documents": hits,
            "note": "仅返回已标记批准（approved_for_ai）且内容哈希与批准时一致的版本视为 version_confirmed。",
        }


document_service = DocumentService()
