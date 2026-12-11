from __future__ import annotations

from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.link import Link, LinkType
from app.database import get_db


DEFAULT_LINK_TYPES = [
    {"name": "study_drug", "source_type": "study", "target_type": "drug", "description": "研究使用的药物", "is_bidirectional": True},
    {"name": "study_protocol", "source_type": "study", "target_type": "protocol", "description": "研究的方案文档", "is_bidirectional": True},
    {"name": "study_csr", "source_type": "study", "target_type": "csr", "description": "研究的临床研究报告", "is_bidirectional": True},
    {"name": "study_document", "source_type": "study", "target_type": "document", "description": "研究的参考文档", "is_bidirectional": True},
    {"name": "drug_competitor", "source_type": "drug", "target_type": "drug", "description": "竞品关系", "is_bidirectional": True},
    {"name": "subject_treatment", "source_type": "subject", "target_type": "drug", "description": "受试者接受的治疗", "is_bidirectional": False},
    {"name": "document_cited_by", "source_type": "document", "target_type": "literature", "description": "文献引用关系", "is_bidirectional": True},
    {"name": "wiki_source", "source_type": "wiki_page", "target_type": "document", "description": "Wiki 页面的来源文档", "is_bidirectional": False},
    {"name": "protocol_derived_from", "source_type": "protocol", "target_type": "document", "description": "方案衍生的源文档", "is_bidirectional": False},
    {"name": "ae_related_drug", "source_type": "adverse_event", "target_type": "drug", "description": "AE 关联的药物", "is_bidirectional": False},
]


class LinkService:
    def __init__(self, db: Session):
        self.db = db

    def ensure_default_link_types(self) -> None:
        for lt_def in DEFAULT_LINK_TYPES:
            existing = self.db.query(LinkType).filter(LinkType.name == lt_def["name"]).first()
            if not existing:
                lt = LinkType(**lt_def)
                self.db.add(lt)
        self.db.commit()

    def create_link(
        self,
        type_name: str,
        source_type: str,
        source_id: int,
        target_type: str,
        target_id: int,
        properties: Optional[Dict[str, Any]] = None,
        created_by: Optional[int] = None,
    ) -> Link:
        lt = self.db.query(LinkType).filter(LinkType.name == type_name).first()
        if not lt:
            raise ValueError(f"Link type '{type_name}' not found")
        existing = (
            self.db.query(Link)
            .filter(
                Link.link_type_id == lt.id,
                Link.source_type == source_type,
                Link.source_id == source_id,
                Link.target_type == target_type,
                Link.target_id == target_id,
            )
            .first()
        )
        if existing:
            return existing
        link = Link(
            link_type_id=lt.id,
            source_type=source_type,
            source_id=source_id,
            target_type=target_type,
            target_id=target_id,
            properties=properties,
            created_by=created_by,
        )
        self.db.add(link)
        self.db.commit()
        self.db.refresh(link)
        return link

    def delete_link(self, link_id: int) -> bool:
        link = self.db.query(Link).filter(Link.id == link_id).first()
        if not link:
            return False
        self.db.delete(link)
        self.db.commit()
        return True

    def get_links(
        self,
        object_type: str,
        object_id: int,
        direction: str = "both",
        link_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        query = self.db.query(Link)
        if direction in ("outgoing", "both"):
            query = query.filter(
                Link.source_type == object_type, Link.source_id == object_id
            )
        elif direction in ("incoming", "both"):
            query = query.filter(
                Link.target_type == object_type, Link.target_id == object_id
            )

        if direction == "both":
            from sqlalchemy import or_
            query = self.db.query(Link).filter(
                or_(
                    (Link.source_type == object_type) & (Link.source_id == object_id),
                    (Link.target_type == object_type) & (Link.target_id == object_id),
                )
            )

        if link_type:
            lt = self.db.query(LinkType).filter(LinkType.name == link_type).first()
            if lt:
                query = query.filter(Link.link_type_id == lt.id)

        links = query.all()
        result = []
        for link in links:
            lt = self.db.query(LinkType).filter(LinkType.id == link.link_type_id).first()
            is_outgoing = link.source_type == object_type and link.source_id == object_id
            result.append({
                "id": link.id,
                "link_type": lt.name if lt else None,
                "source_type": link.source_type,
                "source_id": link.source_id,
                "target_type": link.target_type,
                "target_id": link.target_id,
                "properties": link.properties,
                "created_by": link.created_by,
                "created_at": link.created_at.isoformat() if link.created_at else None,
                "direction": "outgoing" if is_outgoing else "incoming",
            })
        return result

    def get_linked_objects(
        self,
        object_type: str,
        object_id: int,
        link_type: Optional[str] = None,
        direction: str = "both",
    ) -> List[Dict[str, Any]]:
        links = self.get_links(object_type, object_id, direction, link_type)
        objects = []
        for link in links:
            if link["direction"] == "outgoing":
                obj_type = link["target_type"]
                obj_id = link["target_id"]
            else:
                obj_type = link["source_type"]
                obj_id = link["source_id"]
            objects.append({
                "object_type": obj_type,
                "object_id": obj_id,
                "link_type": link["link_type"],
                "link_id": link["id"],
                "direction": link["direction"],
                "properties": link.get("properties"),
            })
        return objects

    def list_link_types(self) -> List[Dict[str, Any]]:
        types = self.db.query(LinkType).all()
        return [
            {
                "name": lt.name,
                "source_type": lt.source_type,
                "target_type": lt.target_type,
                "description": lt.description,
                "is_bidirectional": lt.is_bidirectional,
                "properties_schema": lt.properties_schema,
            }
            for lt in types
        ]

    def bulk_create_links(
        self,
        links: List[Dict[str, Any]],
        created_by: Optional[int] = None,
    ) -> List[Link]:
        created = []
        for link_def in links:
            link = self.create_link(
                type_name=link_def["link_type"],
                source_type=link_def["source_type"],
                source_id=link_def["source_id"],
                target_type=link_def["target_type"],
                target_id=link_def["target_id"],
                properties=link_def.get("properties"),
                created_by=created_by,
            )
            created.append(link)
        return created
