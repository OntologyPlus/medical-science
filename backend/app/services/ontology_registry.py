from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Type


@dataclass
class ObjectTypeDefinition:
    name: str
    display_name: str
    model_class: Optional[Type] = None
    icon: str = ""
    key_fields: List[str] = field(default_factory=list)
    searchable_fields: List[str] = field(default_factory=list)
    api_prefix: str = ""
    description: str = ""


class ObjectTypeRegistry:
    _types: Dict[str, ObjectTypeDefinition] = {}
    _initialized: bool = False

    def register(self, type_def: ObjectTypeDefinition) -> None:
        self._types[type_def.name] = type_def

    def get(self, type_name: str) -> Optional[ObjectTypeDefinition]:
        return self._types.get(type_name)

    def list_types(self) -> List[ObjectTypeDefinition]:
        return list(self._types.values())

    def get_by_model_class(self, model_class: Type) -> Optional[ObjectTypeDefinition]:
        for type_def in self._types.values():
            if type_def.model_class is model_class:
                return type_def
        return None

    def initialize(self) -> None:
        if self._initialized:
            return
        from app.models.monitoring import Study, Subject, AdverseEvent
        from app.models.competitor import Drug, ClinicalTrial
        from app.models.document import Document
        from app.models.literature import Literature
        from app.models.wiki import WikiPage
        from app.models.notebook import Notebook
        from app.models.writing import Protocol, CSR
        from app.models.user import User

        self.register(ObjectTypeDefinition(
            name="study", display_name="临床研究", model_class=Study,
            icon="experiment", key_fields=["name", "disease_area"],
            searchable_fields=["name", "disease_area", "phase"],
            api_prefix="/api/monitoring",
            description="临床试验研究项目",
        ))
        self.register(ObjectTypeDefinition(
            name="subject", display_name="受试者", model_class=Subject,
            icon="user", key_fields=["subject_number"],
            searchable_fields=["subject_number", "arm_group"],
            api_prefix="/api/monitoring",
            description="临床试验受试者",
        ))
        self.register(ObjectTypeDefinition(
            name="adverse_event", display_name="不良事件", model_class=AdverseEvent,
            icon="warning", key_fields=["ae_name"],
            searchable_fields=["ae_name", "severity_grade"],
            api_prefix="/api/monitoring",
            description="临床试验不良事件",
        ))
        self.register(ObjectTypeDefinition(
            name="drug", display_name="药物", model_class=Drug,
            icon="medicine-box", key_fields=["name", "target"],
            searchable_fields=["name", "target", "phase"],
            api_prefix="/api/competitor",
            description="竞品药物",
        ))
        self.register(ObjectTypeDefinition(
            name="clinical_trial", display_name="临床试验", model_class=ClinicalTrial,
            icon="file-search", key_fields=["nct_number"],
            searchable_fields=["nct_number", "title"],
            api_prefix="/api/competitor",
            description="竞品临床试验",
        ))
        self.register(ObjectTypeDefinition(
            name="document", display_name="文档", model_class=Document,
            icon="file-text", key_fields=["filename"],
            searchable_fields=["filename", "doc_category"],
            api_prefix="/api/notebooks",
            description="知识库文档",
        ))
        self.register(ObjectTypeDefinition(
            name="literature", display_name="文献", model_class=Literature,
            icon="book", key_fields=["title", "doi"],
            searchable_fields=["title", "authors", "doi"],
            api_prefix="/api/notebooks",
            description="学术文献",
        ))
        self.register(ObjectTypeDefinition(
            name="wiki_page", display_name="Wiki页面", model_class=WikiPage,
            icon="read", key_fields=["title", "slug"],
            searchable_fields=["title", "tags"],
            api_prefix="/api/notebooks",
            description="知识库Wiki页面",
        ))
        self.register(ObjectTypeDefinition(
            name="notebook", display_name="知识库", model_class=Notebook,
            icon="folder", key_fields=["name", "disease_area"],
            searchable_fields=["name", "disease_area"],
            api_prefix="/api/notebooks",
            description="知识库笔记本",
        ))
        self.register(ObjectTypeDefinition(
            name="protocol", display_name="方案", model_class=Protocol,
            icon="file-done", key_fields=["title"],
            searchable_fields=["title", "status"],
            api_prefix="/api/writing",
            description="临床研究方案",
        ))
        self.register(ObjectTypeDefinition(
            name="csr", display_name="CSR", model_class=CSR,
            icon="file-protect", key_fields=["title"],
            searchable_fields=["title", "status"],
            api_prefix="/api/writing",
            description="临床研究报告",
        ))
        self.register(ObjectTypeDefinition(
            name="user", display_name="用户", model_class=User,
            icon="team", key_fields=["username"],
            searchable_fields=["username", "email"],
            api_prefix="/api/auth",
            description="系统用户",
        ))
        self._initialized = True


ontology_registry = ObjectTypeRegistry()
