import os
import io
import logging
from typing import Optional
from openai import OpenAI

from app.config import settings
from app.services.llm_service import llm_service
from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)


class EnrollmentCheckService:
    """入组标准检查服务：OCR + RAG + LLM"""

    def upload_documents(self, db, study_id: int, files: list) -> dict:
        """
        上传入组相关文件（PDF/图片/Word）

        Args:
            files: list of (filename, file_content) tuples

        Returns:
            {"file_paths": [...], "count": int}
        """
        import tempfile
        from app.models.monitoring import Study

        study = db.query(Study).filter(Study.id == study_id).first()
        if not study:
            raise ValueError(f"Study not found: id={study_id}")

        file_paths = []
        for filename, file_content in files:
            ext = os.path.splitext(filename)[1].lower()
            if ext not in (".pdf", ".png", ".jpg", ".jpeg", ".doc", ".docx"):
                logger.warning(f"Unsupported file type: {ext}")
                continue

            with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
                tmp.write(file_content)
                file_paths.append(tmp.name)

        return {"file_paths": file_paths, "count": len(file_paths)}

    def parse_documents(self, file_paths: list[str]) -> list[dict]:
        """
        解析文档（OCR 用于 PDF/图片，直接文本用于 Word）

        Returns:
            [{"file_path": str, "text": str, "pages": [{"page_num": int, "text": str}]}]
        """
        results = []

        for file_path in file_paths:
            ext = os.path.splitext(file_path)[1].lower()

            if ext in (".pdf",):
                parsed = self._parse_pdf(file_path)
            elif ext in (".png", ".jpg", ".jpeg"):
                parsed = self._parse_image(file_path)
            elif ext in (".doc", ".docx"):
                parsed = self._parse_word(file_path)
            else:
                logger.warning(f"Skipping unsupported file: {file_path}")
                continue

            if parsed:
                results.append(parsed)

        return results

    def check_enrollment(
        self,
        db,
        study_id: int,
        file_paths: list[str],
    ) -> dict:
        """
        完整入组标准检查流程

        1. 解析文档（OCR for PDF/image, 直接文本 for Word）
        2. 使用 RAG 检索方案中的入组标准
        3. LLM 比较受试者数据与标准
        4. 返回检查结果

        Returns:
            {
                "criteria": [
                    {"criterion": "...", "status": "met/not_met/pending", "reason": "...", "source_page": 1}
                ],
                "overall_status": "eligible/ineligible/pending",
                "summary": "..."
            }
        """
        parsed_docs = self.parse_documents(file_paths)
        has_text = any((doc.get("text") or "").strip() for doc in parsed_docs)
        if not parsed_docs or not has_text:
            from app.services.virtual_sources import VIRTUAL_OCR_NOTICE, virtual_ocr_document
            from app.services.enrollment_listing import check_from_listing
            parsed_docs = [virtual_ocr_document(p) for p in (file_paths or ["virtual-ocr"])]
            listing = check_from_listing(db, study_id)
            listing["virtual"] = True
            listing["method"] = "virtual_ocr_plus_listing"
            listing["summary"] = VIRTUAL_OCR_NOTICE + " " + (listing.get("summary") or "")
            for c in listing.get("criteria") or []:
                c["source_page"] = 1
                c["evidence"] = "虚拟OCR：未识别上传文件文字，结论来自已导入 Listing"
            listing["parsed_docs"] = [
                {"file_path": d.get("file_path"), "virtual": True, "pages": d.get("pages")}
                for d in parsed_docs
            ]
            return listing

        all_text = "\n\n".join(doc.get("text", "") for doc in parsed_docs)
        subject_data = self._extract_subject_data(all_text)
        criteria_text = self._retrieve_criteria(db, study_id)
        result = self._compare_criteria(subject_data, criteria_text)

        # 5. 计算总体状态
        statuses = [c["status"] for c in result.get("criteria", [])]
        if "not_met" in statuses:
            result["overall_status"] = "ineligible"
        elif all(s == "met" for s in statuses):
            result["overall_status"] = "eligible"
        else:
            result["overall_status"] = "pending"

        return result

    def check_completeness(
        self,
        db,
        study_id: int,
        file_paths: list[str],
    ) -> dict:
        """
        检查是否已上传所有必需的访视文档

        Returns:
            {
                "required_visits": [...],
                "uploaded_visits": [...],
                "missing_visits": [...],
                "complete": bool
            }
        """
        # 解析上传的文件
        parsed_docs = self.parse_documents(file_paths)

        # 使用 LLM 识别已上传的访视类型
        visit_names = []
        for doc in parsed_docs:
            text = doc.get("text", "")[:5000]
            visit_info = llm_service.extract_json(
                prompt=f"从以下文档中识别访视类型（如基线/V1/筛选期/治疗期等）：\n{text[:2000]}\n\n只返回 JSON: {{\"visits\": [\"V1\", \"V2\"]}}",
                system_prompt="你是一个临床试验数据提取助手。只返回JSON。",
            )
            if visit_info and "visits" in visit_info:
                visit_names.extend(visit_info["visits"])

        # 标准访视模板
        required_visits = [
            {"visit_name": "筛选期", "description": "筛选访视"},
            {"visit_name": "基线", "description": "基线访视（V1）"},
            {"visit_name": "治疗期", "description": "治疗期访视"},
            {"visit_name": "随访", "description": "随访访视"},
            {"visit_name": "结束", "description": "研究结束访视"},
        ]

        # 匹配已上传的访视
        uploaded_visits = list(set(visit_names))
        missing_visits = []
        for rv in required_visits:
            if not any(rv["visit_name"] in uv or rv["description"].split("（")[0] in uv for uv in uploaded_visits):
                missing_visits.append(rv["visit_name"])

        return {
            "required_visits": required_visits,
            "uploaded_visits": uploaded_visits,
            "missing_visits": missing_visits,
            "complete": len(missing_visits) == 0,
        }

    def _parse_pdf(self, file_path: str) -> Optional[dict]:
        """解析 PDF 文件（使用 vision model 进行 OCR）"""
        try:
            import pdfplumber
        except ImportError:
            logger.error("pdfplumber not available")
            return None

        pages_text = []
        full_text = ""

        try:
            with pdfplumber.open(file_path) as pdf:
                for i, page in enumerate(pdf.pages):
                    text = page.extract_text() or ""
                    pages_text.append({"page_num": i + 1, "text": text})
                    full_text += text + "\n"
        except Exception as e:
            logger.error(f"pdfplumber parsing failed: {e}")
            # 降级使用 vision model OCR
            return self._ocr_vision(file_path)

        if not full_text.strip():
            # 如果 pdfplumber 提取不到文本，使用 vision model
            return self._ocr_vision(file_path)

        return {"file_path": file_path, "text": full_text, "pages": pages_text}

    def _parse_image(self, file_path: str) -> Optional[dict]:
        """解析图片文件（使用 vision model OCR）"""
        return self._ocr_vision(file_path)

    def _parse_word(self, file_path: str) -> Optional[dict]:
        """解析 Word 文件"""
        try:
            from docx import Document
        except ImportError:
            logger.error("python-docx not available")
            return None

        try:
            doc = Document(file_path)
            full_text = "\n".join(p.text for p in doc.paragraphs)

            # 按段落分页
            pages = [{"page_num": 1, "text": full_text}]

            return {"file_path": file_path, "text": full_text, "pages": pages}
        except Exception as e:
            logger.error(f"Word parsing failed: {e}")
            return None

    def _ocr_vision(self, file_path: str) -> Optional[dict]:
        """使用 vision model 进行 OCR 识别"""
        if not settings.vision_api_key or not settings.vision_base_url:
            logger.warning("Vision model not configured, skipping OCR")
            return None

        try:
            client = OpenAI(
                api_key=settings.vision_api_key,
                base_url=settings.vision_base_url,
                timeout=120.0,
            )

            with open(file_path, "rb") as f:
                import base64
                file_content = f.read()

            # 如果是 PDF，先转为图片（简化处理：只处理第一页）
            ext = os.path.splitext(file_path)[1].lower()
            if ext == ".pdf":
                try:
                    import pdf2image
                    images = pdf2image.convert_from_path(file_path, first_page=1, last_page=1)
                    img_bytes = io.BytesIO()
                    images[0].save(img_bytes, format="JPEG")
                    img_bytes.seek(0)
                    file_content = img_bytes.read()
                except ImportError:
                    logger.warning("pdf2image not available, skipping PDF OCR")
                    return None

            import base64
            encoded = base64.b64encode(file_content).decode("utf-8")
            mime_type = "image/jpeg" if ext in (".pdf", ".jpg", ".jpeg") else "image/png"

            response = client.chat.completions.create(
                model=settings.vision_model or "Qwen2.5-VL-32B",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": "请对这份医疗文档进行 OCR 识别，提取所有文字内容。保持原文的段落结构。",
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:{mime_type};base64,{encoded}",
                                },
                            },
                        ],
                    }
                ],
                max_tokens=4096,
            )

            text = response.choices[0].message.content or ""
            return {"file_path": file_path, "text": text, "pages": [{"page_num": 1, "text": text}]}
        except Exception as e:
            logger.error(f"Vision OCR failed: {e}")
            return None

    def _extract_subject_data(self, text: str) -> Optional[dict]:
        """使用 LLM 从文档文本中提取受试者数据"""
        result = llm_service.extract_json(
            prompt=f"从以下医疗文档中提取受试者基本信息。如果某个字段无法确定，设为 null。\n\n{text[:5000]}\n\n只返回 JSON，字段包括：age, gender, weight, height, diagnosis, medical_history, lab_results, medications, allergies, vital_signs",
            system_prompt="你是一个临床试验数据提取助手。只返回JSON格式。",
        )
        return result

    def _retrieve_criteria(self, db, study_id: int) -> str:
        """使用 RAG 检索方案中的入组标准"""
        from app.models.monitoring import Study

        study = db.query(Study).filter(Study.id == study_id).first()
        if not study:
            return ""

        # 搜索入组标准相关内容
        query = f"{study.name} {study.disease_area or ''} 入组标准 纳入标准 排除标准 inclusion exclusion criteria"
        results = rag_service.search(query, notebook_id=study_id or 1, top_k=10)

        # 组装上下文
        context_parts = []
        for r in results:
            source = r.get("_source", r)
            content = source.get("content", "")
            doc_name = source.get("filename", "")
            if content:
                context_parts.append(f"[{doc_name}]\n{content}")

        return "\n\n".join(context_parts) if context_parts else ""

    def _compare_criteria(self, subject_data: Optional[dict], criteria_text: str) -> dict:
        """使用 LLM 比较受试者数据与入组标准"""
        if not criteria_text:
            return {
                "criteria": [],
                "overall_status": "pending",
                "summary": "未找到入组标准信息",
            }

        subject_info = str(subject_data) if subject_data else "无受试者数据"

        result = llm_service.extract_json(
            prompt=f"""你是临床试验入组审核专家。请根据以下入组标准和受试者数据，逐条审核受试者是否符合入组条件。

入组标准：
{criteria_text[:8000]}

受试者数据：
{subject_info}

请返回 JSON 格式，包含以下字段：
{{
  "criteria": [
    {{
      "criterion": "标准原文",
      "status": "met 或 not_met 或 pending",
      "reason": "判断理由",
      "source_page": 页码数字或 null
    }}
  ],
  "summary": "总结性评价"
}}

只返回合法 JSON，不要包含其他文本。""",
            system_prompt="你是一个临床试验入组审核专家。请严格基于提供的标准进行评估。只返回JSON格式。",
            temperature=0.3,
        )

        if not result:
            return {
                "criteria": [],
                "overall_status": "pending",
                "summary": "LLM 解析失败",
            }

        return result


enrollment_check_service = EnrollmentCheckService()
