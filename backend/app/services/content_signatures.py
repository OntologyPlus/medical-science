"""Content-bound signatures and immutable signed versions."""
import hashlib
import json
from pathlib import Path

from sqlalchemy import event
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.models.writing import DocumentVersion, DocumentType, Protocol, CSR, TFLDocument
from app.models.electronic_signature import ElectronicSignature, SignatureStatus
from app.services.security_scope import current_scope, assert_scope_object


def content_digest(db, document_type, document_id, version_id):
    aliases = {"m25": "m2.5", "m273": "m2.7.3", "m274": "m2.7.4"}
    kind = aliases.get(document_type, document_type)
    if kind == "tfl":
        row = db.query(TFLDocument).filter(TFLDocument.id == document_id).first()
        if row is None:
            raise ValueError("TFL not found")
        notebook_id = row.notebook_id
        content = json.dumps(row.parsed_json, sort_keys=True, ensure_ascii=False)
    else:
        if version_id is None:
            raise ValueError("An explicit immutable version_id is required")
        row = db.query(DocumentVersion).filter(DocumentVersion.id == version_id,
            DocumentVersion.document_id == document_id, DocumentVersion.document_type == DocumentType(kind)).first()
        if row is None:
            raise ValueError("Document version not found or mismatched")
        parent_model = {"protocol": Protocol, "csr": CSR}.get(kind)
        parent = db.query(parent_model).filter(parent_model.id == document_id).first() if parent_model else None
        if parent_model and parent is None:
            raise ValueError("Document not found")
        notebook_id = parent.notebook_id if parent else document_id
        content = row.content
    if current_scope.get() is not None:
        assert_scope_object("notebook", notebook_id)
    file_hash = None
    if row.file_path:
        from app.config import settings
        path = Path(row.file_path).resolve()
        if not path.is_relative_to(Path(settings.upload_dir).resolve()):
            raise ValueError("Signature file must be in controlled storage")
        if not path.is_file():
            raise ValueError("Version file missing")
        file_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    if not content and not file_hash:
        raise ValueError("Cannot sign an empty document")
    payload = {"scheme": "content-v1", "type": kind, "id": document_id,
               "version": version_id, "content": content, "file_sha256": file_hash}
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@event.listens_for(Session, "before_flush")
def protect_signed_versions(db, flush_context, instances):
    for row in db.dirty.union(db.deleted):
        if isinstance(row, ElectronicSignature):
            history = inspect(row).attrs.locked.history
            if row in db.deleted or True in history.deleted or (row.locked and not history.has_changes()):
                raise ValueError("Signed signature history is immutable")
        if isinstance(row, DocumentVersion) and (row in db.deleted or db.is_modified(row)):
            signed = db.query(ElectronicSignature.id).filter(
                ElectronicSignature.version_id == row.id,
                ElectronicSignature.status == SignatureStatus.signed,
            ).first()
            if signed:
                raise ValueError("Signed versions are immutable; create a new version")

