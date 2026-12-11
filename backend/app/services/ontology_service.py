from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.services.ontology_registry import ontology_registry
from app.services.link_service import LinkService
from app.services.llm_service import llm_service

logger = logging.getLogger(__name__)

OBJECT_TYPE_LABELS = {
    "study": "临床研究",
    "subject": "受试者",
    "adverse_event": "不良事件",
    "drug": "药物",
    "clinical_trial": "临床试验",
    "document": "文档",
    "literature": "文献",
    "wiki_page": "Wiki页面",
    "notebook": "知识库",
    "protocol": "方案",
    "csr": "CSR",
    "user": "用户",
}


class OntologyService:
    def __init__(self, db: Session):
        self.db = db
        self.link_service = LinkService(db)

    def _load_object(self, object_type: str, object_id: int) -> Optional[Dict[str, Any]]:
        type_def = ontology_registry.get(object_type)
        if not type_def or not type_def.model_class:
            return None
        model = type_def.model_class
        obj = self.db.query(model).filter(model.id == object_id).first()
        if not obj:
            return None
        result = {}
        for col in model.__table__.columns:
            val = getattr(obj, col.key, None)
            if val is not None:
                result[col.key] = val.isoformat() if hasattr(val, 'isoformat') else val
        return result

    def get_object_context(self, object_type: str, object_id: int) -> Dict[str, Any]:
        obj = self._load_object(object_type, object_id)
        if not obj:
            return {}
        links = self.link_service.get_links(object_type, object_id)
        linked_objects = []
        for link in links[:20]:
            if link["direction"] == "outgoing":
                peer_type = link["target_type"]
                peer_id = link["target_id"]
            else:
                peer_type = link["source_type"]
                peer_id = link["source_id"]
            peer_obj = self._load_object(peer_type, peer_id)
            if peer_obj:
                linked_objects.append({
                    "type": peer_type,
                    "id": peer_id,
                    "link_type": link["link_type"],
                    "direction": link["direction"],
                    "summary": {k: v for k, v in list(peer_obj.items())[:5]},
                })
        return {
            "object": obj,
            "links": links,
            "linked_objects": linked_objects,
        }

    def resolve_query_to_objects(self, query: str) -> List[Dict[str, Any]]:
        prompt = f"""分析以下用户查询，提取其中引用的业务对象。

已知对象类型：{', '.join(f'{k}({v})' for k, v in OBJECT_TYPE_LABELS.items())}

用户查询：{query}

请返回 JSON 数组，每个元素包含 type（对象类型名）和可选的 filter（属性过滤条件）。
如果没有明确的对象引用，返回空数组。
只返回 JSON，不要其他文字。

示例：
查询："Study 1 的安全性如何"
结果：[{{"type": "study", "filter": {{"id": 1}}}}]

查询："肿瘤领域有哪些竞品药物"
结果：[{{"type": "drug", "filter": {{"indications": "肿瘤"}}}}]"""

        try:
            response = llm_service.extract_json(prompt)
            if isinstance(response, list):
                return response
            return []
        except Exception as e:
            logger.warning(f"Failed to resolve query to objects: {e}")
            return []

    def _search_objects(self, type_name: str, filters: Dict[str, Any]) -> List[Dict[str, Any]]:
        type_def = ontology_registry.get(type_name)
        if not type_def or not type_def.model_class:
            return []
        model = type_def.model_class
        query = self.db.query(model)
        for key, value in filters.items():
            if hasattr(model, key):
                col = getattr(model, key)
                if isinstance(value, (int, float)):
                    query = query.filter(col == value)
                elif isinstance(value, str):
                    query = query.filter(col.contains(value))
        results = query.limit(10).all()
        objects = []
        for obj in results:
            obj_dict = {}
            for col in model.__table__.columns:
                val = getattr(obj, col.key, None)
                if val is not None:
                    obj_dict[col.key] = val.isoformat() if hasattr(val, 'isoformat') else val
            objects.append(obj_dict)
        return objects

    def build_ontology_context(self, query: str, max_objects: int = 5) -> str:
        object_refs = self.resolve_query_to_objects(query)
        if not object_refs:
            return ""
        context_parts = []
        count = 0
        for ref in object_refs:
            if count >= max_objects:
                break
            type_name = ref.get("type", "")
            filters = ref.get("filter", {})
            if "id" in filters:
                ctx = self.get_object_context(type_name, filters["id"])
                if ctx:
                    context_parts.append(self._format_context(type_name, ctx))
                    count += 1
            else:
                objects = self._search_objects(type_name, filters)
                for obj in objects[:3]:
                    obj_id = obj.get("id")
                    if obj_id:
                        ctx = self.get_object_context(type_name, obj_id)
                        if ctx:
                            context_parts.append(self._format_context(type_name, ctx))
                            count += 1
                            if count >= max_objects:
                                break
        return "\n\n".join(context_parts) if context_parts else ""

    def _format_context(self, type_name: str, ctx: Dict[str, Any]) -> str:
        label = OBJECT_TYPE_LABELS.get(type_name, type_name)
        obj = ctx.get("object", {})
        obj_str = json.dumps(obj, ensure_ascii=False, default=str)
        linked = ctx.get("linked_objects", [])
        linked_str = ""
        if linked:
            parts = []
            for lo in linked:
                peer_label = OBJECT_TYPE_LABELS.get(lo["type"], lo["type"])
                parts.append(f"  - [{lo['link_type']}] → {peer_label} #{lo['id']}")
            linked_str = "\n关联对象:\n" + "\n".join(parts)
        return f"## {label} #{obj.get('id', '?')}\n属性: {obj_str}{linked_str}"
