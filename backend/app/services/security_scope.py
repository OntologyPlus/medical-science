"""Server-authenticated scope, shared by HTTP requests and durable workers."""
from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime
from typing import FrozenSet

from fastapi import Depends, HTTPException, Request
from sqlalchemy import event, or_, select
from sqlalchemy.orm import Session, with_loader_criteria

from app.database import Base, get_db
from app.models.access_control import ObjectACL
from app.models.notebook import Notebook, NotebookMember, MemberRole
from app.models.monitoring import Study, Subject
from app.models.user import User, RoleEnum


@dataclass(frozen=True)
class AccessScope:
    user_id: int
    admin: bool
    permissions: FrozenSet[str]
    notebooks: FrozenSet[int]
    writable_notebooks: FrozenSet[int]
    studies: FrozenSet[int]
    writable_studies: FrozenSet[int]
    unblinded_studies: FrozenSet[int]


current_scope: ContextVar[AccessScope | None] = ContextVar("medical_access_scope", default=None)
ai_source_mode: ContextVar[bool] = ContextVar("medical_ai_source_mode", default=False)


def build_scope(db: Session, user: User) -> AccessScope:
    """Use live database grants; JWT claims and client headers grant no access."""
    admin = user.role == RoleEnum.admin
    acls = db.query(ObjectACL).filter(
        ObjectACL.object_type == "study",
        or_(ObjectACL.user_id == user.id, ObjectACL.role == user.role.value),
        or_(ObjectACL.expires_at.is_(None), ObjectACL.expires_at > datetime.utcnow()),
    ).all()
    # Unknown ABAC conditions deny access, rather than silently ignoring them.
    acls = [a for a in acls if not a.conditions]
    memberships = db.query(NotebookMember).filter(NotebookMember.user_id == user.id).all()
    owned_books = {x[0] for x in db.query(Notebook.id).filter(Notebook.created_by == user.id, Notebook.is_deleted.is_(False))}
    books = owned_books | {m.notebook_id for m in memberships}
    writes = owned_books | {m.notebook_id for m in memberships if m.role in (MemberRole.owner, MemberRole.member)}
    owned_studies = {x[0] for x in db.query(Study.id).filter(Study.created_by == user.id)}
    studies = owned_studies | {a.object_id for a in acls if a.permission in ("read", "write", "unblind")}
    study_writes = owned_studies | {a.object_id for a in acls if a.permission == "write"}
    if admin:
        books = {x[0] for x in db.query(Notebook.id).filter(Notebook.is_deleted.is_(False))}
        writes = books
        studies = {x[0] for x in db.query(Study.id)}
        study_writes = studies
    if "study:write" not in user.permissions:
        study_writes = set()
    if "knowledge:write" not in user.permissions:
        writes = set()
    return AccessScope(user.id, admin, frozenset(user.permissions), frozenset(books),
                       frozenset(writes), frozenset(studies), frozenset(study_writes),
                       frozenset(a.object_id for a in acls if a.permission == "unblind"))


def require_scope() -> AccessScope:
    scope = current_scope.get()
    if scope is None:
        raise HTTPException(403, "Explicit authenticated execution scope required")
    return scope


def assert_scope_object(kind: str, identifier: int, write: bool = False) -> None:
    scope = require_scope()
    allowed = (scope.writable_notebooks if write else scope.notebooks) if kind == "notebook" else (
        scope.writable_studies if write else scope.studies)
    if identifier not in allowed:
        raise HTTPException(403, f"Access denied to {kind}")


@event.listens_for(Session, "do_orm_execute")
def _restrict_reads(execute_state):
    """Apply object boundaries to legacy reads, counts and relationship loads too."""
    scope = current_scope.get()
    if scope is None or not execute_state.is_select or execute_state.execution_options.get("scope_bootstrap"):
        return
    from app.models.chat import ChatSession, ChatMessage
    from app.models.document import Document
    from app.models.writing import DocumentVersion, Protocol, CSR, TFLDocument, DocumentType
    from app.models.electronic_signature import ElectronicSignature
    protocols = select(Protocol.id).where(Protocol.notebook_id.in_(scope.notebooks))
    csrs = select(CSR.id).where(CSR.notebook_id.in_(scope.notebooks))
    tfls = select(TFLDocument.id).where(TFLDocument.notebook_id.in_(scope.notebooks))
    subject_ids = select(Subject.id).where(Subject.study_id.in_(scope.studies))
    sessions = select(ChatSession.id).where(ChatSession.notebook_id.in_(scope.notebooks))
    if not scope.admin:
        sessions = sessions.where(ChatSession.user_id == scope.user_id)
    statement = execute_state.statement
    for mapper in list(Base.registry.mappers):
        cls = mapper.class_
        if cls is Notebook:
            condition = cls.id.in_(scope.notebooks) & cls.is_deleted.is_(False)
        elif cls is Study:
            condition = cls.id.in_(scope.studies)
        elif cls is ChatMessage:
            condition = cls.session_id.in_(sessions)
        elif cls is ChatSession:
            condition = cls.notebook_id.in_(scope.notebooks)
            if not scope.admin:
                condition = condition & (cls.user_id == scope.user_id)
        elif cls is DocumentVersion:
            condition = or_((cls.document_type == DocumentType.protocol) & cls.document_id.in_(protocols),
                            (cls.document_type == DocumentType.csr) & cls.document_id.in_(csrs),
                            cls.document_type.in_([DocumentType.m25, DocumentType.m273, DocumentType.m274]) & cls.document_id.in_(scope.notebooks))
        elif cls is ElectronicSignature:
            condition = or_((cls.document_type == "protocol") & cls.document_id.in_(protocols),
                            (cls.document_type == "csr") & cls.document_id.in_(csrs),
                            (cls.document_type == "tfl") & cls.document_id.in_(tfls),
                            cls.document_type.in_(["m2.5", "m2.7.3", "m2.7.4", "m25", "m273", "m274"]) & cls.document_id.in_(scope.notebooks))
        elif cls is Document:
            condition = cls.notebook_id.in_(scope.notebooks) & cls.is_deleted.is_(False)
            condition = condition & or_(cls.classification != "clinical_unblinded", cls.study_id.in_(scope.unblinded_studies))
            condition = condition & or_(cls.study_id.is_(None), cls.study_id.in_(scope.studies))
            if ai_source_mode.get():
                condition = condition & cls.approved_for_ai.is_(True) & (cls.approved_content_hash == cls.content_hash)
        elif hasattr(cls, "notebook_id"):
            condition = cls.notebook_id.in_(scope.notebooks)
        elif hasattr(cls, "subject_id"):
            condition = cls.subject_id.in_(subject_ids)
        elif hasattr(cls, "study_id"):
            condition = cls.study_id.in_(scope.studies)
        else:
            continue
        statement = statement.options(with_loader_criteria(cls, condition, include_aliases=True))
    execute_state.statement = statement


async def enforce_request_scope(request: Request, db: Session = Depends(get_db)):
    if request.url.path in ("/health", "/api/auth/login", "/api/auth/refresh"):
        yield
        return
    from app.routers.auth import _get_current_user
    user = _get_current_user(request.headers.get("Authorization"), db)
    scope = build_scope(db, user)
    request.state.access_scope = scope
    token = current_scope.set(scope)
    ai_token = ai_source_mode.set(any(p in request.url.path for p in ("/ai/", "/generate", "/summary", "/distill", "/enrollment")))
    try:
        write = request.method not in ("GET", "HEAD", "OPTIONS")
        path = request.url.path
        # Read-only generation/search is allowed without granting source mutation.
        readonly_action = any(p in path for p in ("/chats", "/ai/", "/search"))
        params = dict(request.query_params)
        params.update(request.path_params)
        if request.headers.get("content-type", "").startswith("application/json"):
            try:
                body = await request.json()
                if isinstance(body, dict):
                    params.update({k: v for k, v in body.items() if k not in params})
            except ValueError:
                pass  # The endpoint's schema reports malformed input.
        for key, kind in (("notebook_id", "notebook"), ("study_id", "study")):
            if params.get(key) is not None:
                try:
                    identifier = int(params[key])
                except (ValueError, TypeError):
                    raise HTTPException(422, f"Invalid {key}")
                assert_scope_object(kind, identifier, write and not readonly_action)
        if params.get("subject_id") is not None:
            subject = db.query(Subject).filter_by(id=int(params["subject_id"])).first()
            if subject is None or (params.get("study_id") is not None and subject.study_id != int(params["study_id"])):
                raise HTTPException(404, "Subject does not belong to the authorized study")
        if params.get("doc_id") is not None and params.get("notebook_id") is not None:
            from app.models.document import Document
            if not db.query(Document.id).filter_by(id=int(params["doc_id"]), notebook_id=int(params["notebook_id"])).first():
                raise HTTPException(404, "Document does not belong to this notebook")
        if write and path == "/api/notebooks" and "knowledge:write" not in scope.permissions:
            raise HTTPException(403, "knowledge:write required")
        for prefix, permission in (("/api/competitor", "competitor"), ("/api/writing", "writing"), ("/api/studies", "study")):
            if path.startswith(prefix) and f"{permission}:{'write' if write else 'read'}" not in scope.permissions:
                raise HTTPException(403, f"{permission} permission required")
        yield
    finally:
        ai_source_mode.reset(ai_token)
        current_scope.reset(token)

