import re
import logging
from typing import Optional
from datetime import datetime
from sqlalchemy.orm import Session

from app.models.document import Document
from app.services.llm_service import llm_service
from app.services.document_service import DocumentService

logger = logging.getLogger(__name__)


class TimelineService:
    """从文档中提取时间线事件的服务"""

    def __init__(self):
        self.document_service = DocumentService()

    def extract_timeline(
        self,
        db: Session,
        document_id: int,
    ) -> list[dict]:
        """
        从文档中提取时间线事件

        Returns:
            [{"date": str, "event": str, "context": str}, ...]
        """
        document = self.document_service.get_document(db, document_id)
        if not document:
            logger.warning(f"Document not found: id={document_id}")
            return []

        text = self.document_service.get_document_text(db, document_id)
        if not text:
            return []

        # 截取文本
        truncated_text = text[:15000]

        return self._extract_timeline_from_text(truncated_text, document.filename)

    def extract_timeline_from_notebook(
        self,
        db: Session,
        notebook_id: int,
        doc_category: Optional[str] = None,
    ) -> list[dict]:
        """
        从笔记本中所有文档提取并合并时间线

        Returns:
            按日期排序的时间线事件列表
        """
        documents, _ = self.document_service.list_documents(
            db,
            notebook_id=notebook_id,
            doc_category=doc_category,
            page_size=100,
        )

        all_events = []
        for doc in documents:
            text = self.document_service.get_document_text(db, doc.id)
            if not text:
                continue

            events = self._extract_timeline_from_text(
                text[:10000], doc.filename
            )
            all_events.extend(events)

        # 按日期排序
        sorted_events = self._sort_events(all_events)

        # 合并相似事件
        merged_events = self._merge_similar_events(sorted_events)

        return merged_events

    def _extract_timeline_from_text(
        self,
        text: str,
        source_filename: str,
    ) -> list[dict]:
        """从文本中提取时间线事件"""
        prompt = (
            "请从以下文档中提取所有包含时间信息的重要事件。\n"
            "以 JSON 数组格式返回，每个事件包含：\n"
            "- date: 日期字符串 (如 '2024-03-15' 或 '2024年3月' 或 'Q1 2024')\n"
            "- event: 事件简述 (50字以内)\n"
            "- context: 事件上下文或详情 (100字以内)\n\n"
            "只提取明确包含时间的事件。按时间先后排序。\n"
            "只输出 JSON 数组，不要其他文字。\n\n"
            f"文档: {source_filename}\n\n"
            f"{text[:12000]}"
        )

        result = llm_service.extract_json(prompt)

        if result and isinstance(result, list):
            events = []
            for item in result:
                if isinstance(item, dict) and "date" in item and "event" in item:
                    events.append({
                        "date": item["date"],
                        "event": item.get("event", ""),
                        "context": item.get("context", ""),
                        "source": source_filename,
                    })
            return events

        return []

    def _sort_events(self, events: list[dict]) -> list[dict]:
        """按日期对事件排序"""
        def parse_date_key(event: dict):
            date_str = event.get("date", "")
            # 尝试标准化日期
            normalized = self._normalize_date(date_str)
            return normalized or date_str

        return sorted(events, key=parse_date_key)

    def _normalize_date(self, date_str: str) -> Optional[str]:
        """尝试将日期字符串标准化为 YYYY-MM-DD 格式"""
        if not date_str:
            return None

        # YYYY-MM-DD
        match = re.match(r'(\d{4})-(\d{1,2})-(\d{1,2})', date_str)
        if match:
            return f"{match.group(1)}-{match.group(2).zfill(2)}-{match.group(3).zfill(2)}"

        # YYYY/MM/DD
        match = re.match(r'(\d{4})/(\d{1,2})/(\d{1,2})', date_str)
        if match:
            return f"{match.group(1)}-{match.group(2).zfill(2)}-{match.group(3).zfill(2)}"

        # YYYY年M月D日
        match = re.match(r'(\d{4})年(\d{1,2})月(\d{1,2})日', date_str)
        if match:
            return f"{match.group(1)}-{match.group(2).zfill(2)}-{match.group(3).zfill(2)}"

        # YYYY年M月
        match = re.match(r'(\d{4})年(\d{1,2})月', date_str)
        if match:
            return f"{match.group(1)}-{match.group(2).zfill(2)}"

        # Q1/Q2/Q3/Q4 YYYY
        match = re.match(r'Q([1-4])\s*(\d{4})', date_str)
        if match:
            quarter_month = {"1": "01", "2": "04", "3": "07", "4": "10"}
            return f"{match.group(2)}-{quarter_month[match.group(1)]}"

        return date_str

    def _merge_similar_events(self, events: list[dict]) -> list[dict]:
        """合并相同日期的相似事件"""
        if not events:
            return []

        merged = []
        current_group = [events[0]]

        for event in events[1:]:
            if event.get("date") == current_group[0].get("date"):
                current_group.append(event)
            else:
                merged.append(self._merge_group(current_group))
                current_group = [event]

        merged.append(self._merge_group(current_group))
        return merged

    def _merge_group(self, group: list[dict]) -> dict:
        """合并一组相同日期的事件"""
        if len(group) == 1:
            return group[0]

        merged_event = {
            "date": group[0]["date"],
            "event": group[0]["event"],
            "context": "\n".join(
                f"- {e['event']}" for e in group
            ),
            "source": ", ".join(
                sorted(set(e.get("source", "") for e in group))
            ),
        }
        return merged_event


timeline_service = TimelineService()
