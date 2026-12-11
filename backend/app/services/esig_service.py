"""
Electronic Signature Service — 21 CFR Part 11 Compliance.

Provides:
- Sign document (author/reviewer/approver)
- Reject document
- Withdraw signature (only pending)
- Query signature history
- Verify document signature chain
"""
from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.electronic_signature import (
    ElectronicSignature,
    SignatureType,
    SignatureStatus,
    DocumentReviewStatus,
)
from app.models.user import User
from app.services.auth_service import auth_service

logger = logging.getLogger(__name__)


class ElectronicSignatureService:
    """电子签名服务 — 21 CFR Part 11 合规"""

    def request_signature(
        self,
        db: Session,
        document_type: str,
        document_id: int,
        version_id: Optional[int],
        user_id: int,
        username: str,
        signature_type: SignatureType,
        reason: str,
        meaning: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> ElectronicSignature:
        """
        请求签名（创建待签记录）。

        Args:
            document_type: 文档类型（protocol/csr/m25/m273/m274/tfl）
            document_id: 文档 ID
            version_id: 版本 ID
            user_id: 签名人用户 ID
            username: 签名人用户名
            signature_type: 签名类型（author/reviewer/approver）
            reason: 签名原因（必填）
            meaning: 签名含义（如"我已审核此文档"）
        """
        if not reason.strip():
            raise ValueError("签名原因不能为空")

        actor = db.query(User).filter_by(id=user_id, is_active=True).first()
        required = ("writing:write", "study:write") if signature_type == SignatureType.author else ("writing:approve", "safety:approve")
        if actor is None or not any(actor.has_permission(p) for p in required):
            raise ValueError("Insufficient authority for this signature meaning")

        document_hash = self.compute_document_hash(document_type, document_id, version_id, db)

        sig = ElectronicSignature(
            document_type=document_type,
            document_id=document_id,
            version_id=version_id,
            user_id=user_id,
            username=username,
            signature_type=signature_type,
            status=SignatureStatus.pending,
            reason=reason,
            meaning=meaning,
            ip_address=ip_address,
            user_agent=user_agent,
            document_hash=document_hash,
            locked=False,
        )
        db.add(sig)
        db.flush()

        logger.info(
            f"Signature requested: doc={document_type}:{document_id}, "
            f"user={username}, type={signature_type.value}"
        )
        return sig

    def compute_document_hash(self, document_type: str, document_id: int, version_id: Optional[int], db: Session = None) -> str:
        from app.services.content_signatures import content_digest
        if db is None:
            raise ValueError("A database session is required to hash actual version content")
        return content_digest(db, document_type, document_id, version_id)

    def sign(
        self,
        db: Session,
        signature_id: int,
        user_id: int,
        password: str,
        reason: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> ElectronicSignature:
        """执行签名：必须再次输入密码；绑定文档哈希；签署后锁定。"""
        if not password:
            raise ValueError("电子签名必须重新输入密码")

        sig = db.query(ElectronicSignature).filter(
            and_(
                ElectronicSignature.id == signature_id,
                ElectronicSignature.user_id == user_id,
            )
        ).first()

        if not sig:
            raise ValueError("签名记录不存在或不属于当前用户")

        if sig.locked or sig.status == SignatureStatus.signed:
            raise ValueError("该签名已锁定，不能再次签署或修改")

        if sig.status != SignatureStatus.pending:
            raise ValueError(f"签名状态为 {sig.status.value}，无法签名")

        user = db.query(User).filter(User.id == user_id).first()
        if not user or not user.password_hash or not auth_service.verify_password(password, user.password_hash):
            raise ValueError("密码错误，拒绝签名")

        if sig.hash_scheme != "content-v1":
            raise ValueError("Legacy identifier-only signature; create a new content-bound request")
        current_hash = self.compute_document_hash(sig.document_type, sig.document_id, sig.version_id, db)
        if sig.document_hash and sig.document_hash != current_hash:
            raise ValueError("文档在待签之后已变更，必须重新发起签名")

        signed_at = datetime.now(timezone.utc)
        if reason:
            sig.reason = reason
        sig.status = SignatureStatus.signed
        sig.signed_at = signed_at
        if ip_address:
            sig.ip_address = ip_address
        sig.document_hash = current_hash
        sig.signature_hash = hashlib.sha256(
            f"{sig.user_id}|{current_hash}|{signed_at.isoformat()}|{sig.reason}|{sig.signature_type.value}".encode("utf-8")
        ).hexdigest()
        sig.locked = True

        db.flush()

        logger.info(
            f"Document signed: doc={sig.document_type}:{sig.document_id}, "
            f"user={sig.username}, type={sig.signature_type.value}, "
            f"signed_at={sig.signed_at.isoformat()}"
        )
        return sig

    def reject(
        self,
        db: Session,
        signature_id: int,
        user_id: int,
        reason: str,
    ) -> ElectronicSignature:
        """拒绝签名（审核不通过）。"""
        sig = db.query(ElectronicSignature).filter(
            and_(
                ElectronicSignature.id == signature_id,
                ElectronicSignature.user_id == user_id,
            )
        ).first()

        if not sig:
            raise ValueError("签名记录不存在或不属于当前用户")

        if sig.locked or sig.status == SignatureStatus.signed:
            raise ValueError("已签署记录不可修改")

        if sig.status != SignatureStatus.pending:
            raise ValueError(f"签名状态为 {sig.status.value}，无法拒绝")

        sig.status = SignatureStatus.rejected
        sig.reason = reason
        sig.signed_at = datetime.now(timezone.utc)

        db.flush()
        return sig

    def get_signatures(
        self,
        db: Session,
        document_type: str,
        document_id: int,
        version_id: Optional[int] = None,
    ) -> list[ElectronicSignature]:
        """获取文档的签名历史。"""
        query = db.query(ElectronicSignature).filter(
            and_(
                ElectronicSignature.document_type == document_type,
                ElectronicSignature.document_id == document_id,
            )
        )
        if version_id:
            query = query.filter(ElectronicSignature.version_id == version_id)

        return query.order_by(ElectronicSignature.created_at).all()

    def verify_signature_chain(
        self,
        db: Session,
        document_type: str,
        document_id: int,
        version_id: Optional[int] = None,
    ) -> dict:
        """
        验证文档签名链是否完整。

        完整签名链要求：
        - 至少有 author 签名
        - 至少有 reviewer 签名
        - 至少有 approver 签名
        - 所有签名状态为 signed
        """
        sigs = self.get_signatures(db, document_type, document_id, version_id)

        valid = []
        for sig in sigs:
            try:
                content_ok = sig.hash_scheme == "content-v1" and sig.document_hash == self.compute_document_hash(
                    sig.document_type, sig.document_id, sig.version_id, db)
                if sig.status == SignatureStatus.signed:
                    instant = sig.signed_at.replace(tzinfo=timezone.utc).isoformat() if sig.signed_at else ""
                    expected = hashlib.sha256(f"{sig.user_id}|{sig.document_hash}|{instant}|{sig.reason}|{sig.signature_type.value}".encode()).hexdigest()
                    content_ok = content_ok and sig.signature_hash == expected
                valid.append(content_ok)
            except ValueError:
                valid.append(False)
        signed = [s for s, ok in zip(sigs, valid) if ok and s.status == SignatureStatus.signed]
        rejected = [s for s in sigs if s.status == SignatureStatus.rejected]
        pending = [s for s in sigs if s.status == SignatureStatus.pending]

        has_author = any(s.signature_type == SignatureType.author for s in signed)
        has_reviewer = any(s.signature_type == SignatureType.reviewer for s in signed)
        has_approver = any(s.signature_type == SignatureType.approver for s in signed)

        from itertools import product
        roles = [{s.user_id for s in signed if s.signature_type == role} for role in (SignatureType.author, SignatureType.reviewer, SignatureType.approver)]
        independent = any(len(set(ids)) == 3 for ids in product(*roles))
        chain_complete = bool(version_id is not None and independent and not pending and not rejected)

        return {
            "document_type": document_type,
            "document_id": document_id,
            "version_id": version_id,
            "chain_complete": chain_complete,
            "content_integrity": bool(sigs) and all(valid),
            "legacy_signature_ids": [s.id for s in sigs if s.hash_scheme != "content-v1"],
            "review_status": DocumentReviewStatus.approved.value if chain_complete else DocumentReviewStatus.under_review.value,
            "has_author_signature": has_author,
            "has_reviewer_signature": has_reviewer,
            "has_approver_signature": has_approver,
            "total_signatures": len(sigs),
            "signed_count": len(signed),
            "rejected_count": len(rejected),
            "pending_count": len(pending),
            "signatures": [
                {
                    "id": s.id,
                    "username": s.username,
                    "type": s.signature_type.value,
                    "status": s.status.value,
                    "reason": s.reason,
                    "signed_at": s.signed_at.isoformat() if s.signed_at else None,
                }
                for s in sigs
            ],
        }


esig_service = ElectronicSignatureService()
