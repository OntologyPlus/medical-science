"""Regulatory core file tree service."""
from __future__ import annotations

import hashlib
import os
import uuid
from typing import Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.models.regulatory import RegulatorySubmission, eCTDModule
from app.models.regulatory_files import RegCoreFile, RegFileVersion


class RegulatoryFileService:
    def __init__(self):
        self.upload_dir = os.path.join(os.path.abspath(settings.upload_dir), "regulatory")
        os.makedirs(self.upload_dir, exist_ok=True)

    def _build_path(self, parent_path: str, name: str) -> str:
        if not parent_path or parent_path == "/":
            return f"/{name}"
        return f"{parent_path.rstrip('/')}/{name}"

    def get_tree(self, db: Session, submission_id: int) -> list[RegCoreFile]:
        return (
            db.query(RegCoreFile)
            .filter(RegCoreFile.submission_id == submission_id, RegCoreFile.deleted == False)
            .order_by(RegCoreFile.parent_id, RegCoreFile.order_num, RegCoreFile.id)
            .all()
        )

    def create_node(
        self,
        db: Session,
        submission_id: int,
        name: str,
        object_type: str,
        parent_id: int = 0,
        ctd_module: Optional[str] = None,
        created_by: Optional[int] = None,
    ) -> RegCoreFile:
        submission = db.query(RegulatorySubmission).filter(RegulatorySubmission.id == submission_id).first()
        if not submission:
            raise ValueError("Submission not found")
        parent_path = "/"
        if parent_id:
            parent = db.query(RegCoreFile).filter(RegCoreFile.id == parent_id).first()
            if not parent:
                raise ValueError("Parent not found")
            parent_path = parent.path
        node = RegCoreFile(
            submission_id=submission_id,
            parent_id=parent_id,
            name=name,
            path=self._build_path(parent_path, name),
            object_type=object_type,
            ctd_module=ctd_module,
            created_by=created_by,
        )
        db.add(node)
        db.flush()
        return node

    def upload_version(
        self,
        db: Session,
        file_id: int,
        file_content: bytes,
        filename: str,
        change_type: str = "UPDATE",
        description: Optional[str] = None,
        created_by: Optional[int] = None,
    ) -> RegFileVersion:
        node = db.query(RegCoreFile).filter(RegCoreFile.id == file_id, RegCoreFile.deleted == False).first()
        if not node or node.object_type != "file":
            raise ValueError("File node not found")

        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
        unique_name = f"{uuid.uuid4().hex}_{filename}"
        resource_path = os.path.join(self.upload_dir, str(node.submission_id), unique_name)
        os.makedirs(os.path.dirname(resource_path), exist_ok=True)
        with open(resource_path, "wb") as f:
            f.write(file_content)

        content_hash = hashlib.sha256(file_content).hexdigest()
        last_ver = (
            db.query(RegFileVersion)
            .filter(RegFileVersion.file_id == file_id, RegFileVersion.deleted == False)
            .order_by(RegFileVersion.version_seq.desc())
            .first()
        )
        version_seq = (last_ver.version_seq + 1) if last_ver else 1

        db.query(RegFileVersion).filter(
            RegFileVersion.file_id == file_id, RegFileVersion.is_current_version == True
        ).update({"is_current_version": False})

        version = RegFileVersion(
            submission_id=node.submission_id,
            file_id=file_id,
            version_seq=version_seq,
            resource_path=resource_path,
            file_size=len(file_content),
            file_type=ext,
            content_hash=content_hash,
            file_name=filename,
            change_type=change_type,
            description=description,
            is_current_version=True,
            created_by=created_by,
        )
        db.add(version)
        db.flush()
        return version

    def list_versions(self, db: Session, file_id: int) -> list[RegFileVersion]:
        return (
            db.query(RegFileVersion)
            .filter(RegFileVersion.file_id == file_id, RegFileVersion.deleted == False)
            .order_by(RegFileVersion.version_seq.desc())
            .all()
        )

    def migrate_ectd_modules(self, db: Session, submission_id: int) -> int:
        modules = db.query(eCTDModule).filter(
            eCTDModule.submission_id == submission_id,
            eCTDModule.migrated_file_id.is_(None),
        ).all()
        count = 0
        for mod in modules:
            node = RegCoreFile(
                submission_id=submission_id,
                parent_id=0,
                name=mod.file_name or mod.section,
                path=f"/{mod.section}/{mod.file_name or mod.section}",
                object_type="file",
                ctd_module=mod.section[:2] if mod.section else None,
                status=0,
                created_by=mod.created_by,
            )
            db.add(node)
            db.flush()
            if mod.file_path:
                ver = RegFileVersion(
                    submission_id=submission_id,
                    file_id=node.id,
                    version_seq=1,
                    resource_path=mod.file_path,
                    file_name=mod.file_name,
                    change_type="NEW",
                    is_current_version=True,
                    created_by=mod.created_by,
                )
                db.add(ver)
            mod.migrated_file_id = node.id
            count += 1
        db.flush()
        return count


regulatory_file_service = RegulatoryFileService()
