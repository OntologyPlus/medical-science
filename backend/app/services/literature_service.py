import os
import uuid
import logging
from typing import Optional
from sqlalchemy.orm import Session

from app.models.literature import Literature, LiteratureAnnotation
from app.models.notebook import Notebook
from app.config import settings
from app.elasticsearch_client import es_client
from app.utils.pdf_parser import parse_pdf
from app.utils.chunking import chunk_document

logger = logging.getLogger(__name__)


class LiteratureService:
    """文献上传、解析、标注和检索服务"""

    def __init__(self):
        self.upload_dir = os.path.abspath(settings.upload_dir)
        os.makedirs(self.upload_dir, exist_ok=True)

    def upload_literature(
        self,
        db: Session,
        notebook_id: int,
        filename: str,
        file_content: bytes,
        disease_area: Optional[str] = None,
    ) -> Literature:
        """上传文献PDF → 解析提取元数据 → LLM生成PICO摘要 → 入ES索引"""
        # 验证 notebook 存在
        notebook = db.query(Notebook).filter(Notebook.id == notebook_id).first()
        if not notebook:
            raise ValueError(f"Notebook {notebook_id} not found")

        # 确定文件类型
        file_type = filename.rsplit(".", 1)[-1].lower() if "." in filename else "pdf"

        # 生成唯一文件名并保存
        unique_filename = f"{uuid.uuid4().hex}_{filename}"
        file_path = os.path.join(self.upload_dir, unique_filename)
        with open(file_path, "wb") as f:
            f.write(file_content)

        # 创建文献记录（初始标题用文件名）
        literature = Literature(
            notebook_id=notebook_id,
            title=filename,
            file_path=file_path,
            file_type=file_type,
            disease_area=disease_area,
        )
        db.add(literature)
        db.flush()

        # 解析并提取元数据
        try:
            self._process_literature(db, literature)
        except Exception as e:
            logger.error(f"Literature processing failed: id={literature.id}, error={e}")

        db.commit()
        db.refresh(literature)
        logger.info(f"Literature uploaded: id={literature.id}, filename={filename}")
        return literature

    def _process_literature(self, db: Session, literature: Literature):
        """解析PDF、提取元数据、生成PICO、分块索引到ES"""
        if not literature.file_path or not os.path.exists(literature.file_path):
            raise FileNotFoundError(f"Literature file not found: {literature.file_path}")

        # 解析PDF
        parsed = parse_pdf(literature.file_path)
        literature.page_count = parsed.get("page_count", 0)

        full_text = parsed.get("text", "")
        if not full_text.strip():
            logger.warning(f"Literature has no extractable text: id={literature.id}")
            return

        # 用LLM从PDF文本前2000字提取标题/作者/期刊/年份
        self._extract_metadata(db, literature, full_text)

        # 用LLM从abstract生成PICO结构化摘要
        if literature.abstract:
            self._generate_pico_from_abstract(db, literature)

        # 分块并索引到ES
        metadata = {
            "notebook_id": literature.notebook_id,
            "document_id": literature.id,
            "filename": literature.title,
            "doc_category": "literature",
        }
        chunks = chunk_document(
            content=full_text,
            metadata=metadata,
            max_tokens=1000,
            chunk_overlap=100,
        )

        from app.services.embedding_service import embedding_service, EmbeddingNotConfigured
        try:
            embedding_service.index_chunks(chunks)
        except EmbeddingNotConfigured:
            logger.warning("文献未写入向量索引：Embedding 未配置")

    def _extract_metadata(self, db: Session, literature: Literature, full_text: str):
        """用LLM从PDF文本前2000字提取标题/作者/期刊/年份"""
        from app.services.llm_service import llm_service

        text_preview = full_text[:2000]
        prompt = (
            "请从以下学术论文文本中提取元数据，返回JSON格式：\n"
            '{"title": "论文标题", "authors": ["作者1", "作者2"], '
            '"journal": "发表期刊", "publication_year": 年份, "abstract": "摘要"}\n\n'
            f"文本内容：\n{text_preview}"
        )

        result = llm_service.extract_json(prompt, temperature=0.1)
        if result:
            if result.get("title"):
                literature.title = result["title"]
            if result.get("authors"):
                literature.authors = result["authors"]
            if result.get("journal"):
                literature.journal = result["journal"]
            if result.get("publication_year"):
                try:
                    literature.publication_year = int(result["publication_year"])
                except (ValueError, TypeError):
                    pass
            if result.get("abstract"):
                literature.abstract = result["abstract"]

    def _generate_pico_from_abstract(self, db: Session, literature: Literature):
        """用LLM从abstract生成PICO结构化摘要"""
        from app.services.llm_service import llm_service

        prompt = (
            "请从以下医学文献摘要中提取PICO要素，返回JSON格式：\n"
            '{"population": "研究人群", "intervention": "干预措施", '
            '"comparison": "对照/比较", "outcome": "结局指标", '
            '"study_design": "研究设计"}\n\n'
            f"摘要内容：\n{literature.abstract}"
        )

        result = llm_service.extract_json(prompt, temperature=0.1)
        if result:
            literature.pico = result

    def get_literature(self, db: Session, literature_id: int) -> Optional[Literature]:
        """获取文献详情"""
        return db.query(Literature).filter(Literature.id == literature_id).first()

    def list_literature(
        self,
        db: Session,
        notebook_id: int,
        disease_area: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Literature], int]:
        """文献列表，支持病种筛选+搜索"""
        query = db.query(Literature).filter(Literature.notebook_id == notebook_id)

        if disease_area:
            query = query.filter(Literature.disease_area == disease_area)

        if search:
            search_pattern = f"%{search}%"
            query = query.filter(
                (Literature.title.ilike(search_pattern))
                | (Literature.abstract.ilike(search_pattern))
                | (Literature.journal.ilike(search_pattern))
            )

        total = query.count()
        items = (
            query.order_by(Literature.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return items, total

    def delete_literature(self, db: Session, literature_id: int) -> bool:
        """删除文献+清理ES+物理文件"""
        literature = db.query(Literature).filter(Literature.id == literature_id).first()
        if not literature:
            return False

        # 删除ES中的索引
        es_client.delete_by_document(literature_id)

        # 删除物理文件
        if literature.file_path and os.path.exists(literature.file_path):
            os.remove(literature.file_path)

        # 删除数据库记录（关联的标注会由外键级联或手动删除）
        db.query(LiteratureAnnotation).filter(
            LiteratureAnnotation.literature_id == literature_id
        ).delete()

        db.delete(literature)
        db.commit()
        logger.info(f"Literature deleted: id={literature_id}")
        return True

    def generate_pico(self, db: Session, literature_id: int) -> Optional[Literature]:
        """(重新)生成PICO摘要"""
        literature = db.query(Literature).filter(Literature.id == literature_id).first()
        if not literature:
            return None

        # 如果没有abstract，尝试从PDF提取
        if not literature.abstract and literature.file_path and os.path.exists(literature.file_path):
            parsed = parse_pdf(literature.file_path)
            full_text = parsed.get("text", "")
            if full_text.strip():
                self._extract_metadata(db, literature, full_text)

        if literature.abstract:
            self._generate_pico_from_abstract(db, literature)
            db.commit()
            db.refresh(literature)

        return literature

    def add_annotation(
        self,
        db: Session,
        literature_id: int,
        user_id: int,
        data: dict,
    ) -> LiteratureAnnotation:
        """添加标注"""
        annotation = LiteratureAnnotation(
            literature_id=literature_id,
            user_id=user_id,
            page_number=data.get("page_number"),
            highlighted_text=data.get("highlighted_text"),
            note=data.get("note"),
            color=data.get("color", "yellow"),
        )
        db.add(annotation)
        db.commit()
        db.refresh(annotation)
        return annotation

    def list_annotations(
        self, db: Session, literature_id: int
    ) -> list[LiteratureAnnotation]:
        """标注列表"""
        return (
            db.query(LiteratureAnnotation)
            .filter(LiteratureAnnotation.literature_id == literature_id)
            .order_by(LiteratureAnnotation.created_at.desc())
            .all()
        )

    def delete_annotation(self, db: Session, annotation_id: int) -> bool:
        """删除标注"""
        annotation = (
            db.query(LiteratureAnnotation)
            .filter(LiteratureAnnotation.id == annotation_id)
            .first()
        )
        if not annotation:
            return False
        db.delete(annotation)
        db.commit()
        return True

    def search_literature(
        self, db: Session, notebook_id: Optional[int], query: str, top_k: int = 10
    ) -> list[dict]:
        """跨文献语义检索（使用ES混合搜索）。notebook_id=None 时跨全部 notebook 检索。"""
        from app.services.embedding_service import embedding_service, EmbeddingNotConfigured
        from app.config import settings

        if embedding_service.is_configured():
            try:
                query_vector = embedding_service.embed_text(query)
                chunks = es_client.search_chunks(
                    query_vector=query_vector,
                    query_text=query,
                    notebook_id=notebook_id,
                    top_k=top_k,
                )
            except EmbeddingNotConfigured:
                chunks = []
        else:
            hits = es_client.keyword_search(
                index_name=settings.es_index_name,
                query_text=query,
                top_k=top_k,
                notebook_id=notebook_id,
            )
            chunks = [h.get("_source", {}) for h in hits]

        # 按 document_id 聚合，获取相关文献
        literature_scores: dict[int, dict] = {}
        for chunk in chunks:
            doc_id = chunk.get("document_id")
            if not doc_id:
                continue
            if doc_id not in literature_scores:
                literature_scores[doc_id] = {
                    "score": 0.0,
                    "matched_texts": [],
                }
            literature_scores[doc_id]["matched_texts"].append(
                chunk.get("content", "")[:200]
            )

        # 查询文献详情
        results = []
        for doc_id, info in literature_scores.items():
            literature = db.query(Literature).filter(Literature.id == doc_id).first()
            if literature:
                results.append({
                    "literature": literature,
                    "relevance_score": info["score"],
                    "matched_text": "\n---\n".join(info["matched_texts"][:3]),
                })

        return results


literature_service = LiteratureService()
