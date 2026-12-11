from sqlalchemy.orm import Session
from app.models.audit import AuditLog


class AuditService:
    def log_action(
        self,
        db: Session,
        user_id: int,
        notebook_id: int,
        action: str,
        resource_type: str,
        resource_id: int = None,
        detail: dict = None,
        ip_address: str = None,
    ) -> AuditLog:
        """记录审计日志"""
        log = AuditLog(
            user_id=user_id,
            notebook_id=notebook_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            detail=detail,
            ip_address=ip_address,
        )
        db.add(log)
        db.commit()
        return log

    def get_logs(
        self,
        db: Session,
        notebook_id: int = None,
        resource_type: str = None,
        user_id: int = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[AuditLog], int]:
        """查询审计日志（所有参数可选）"""
        query = db.query(AuditLog)
        if notebook_id is not None:
            query = query.filter(AuditLog.notebook_id == notebook_id)
        if resource_type:
            query = query.filter(AuditLog.resource_type == resource_type)
        if user_id:
            query = query.filter(AuditLog.user_id == user_id)
        total = query.count()
        logs = query.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
        return logs, total

    def log_data_change(
        self,
        db: Session,
        user_id: int,
        notebook_id: int,
        action: str,
        resource_type: str,
        resource_id: int = None,
        old_value: dict = None,
        new_value: dict = None,
        ip_address: str = None,
    ) -> AuditLog:
        """记录审计日志（含变更前/后值）"""
        detail = {
            "old_value": old_value,
            "new_value": new_value,
        }
        log = AuditLog(
            user_id=user_id,
            notebook_id=notebook_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            detail=detail,
            ip_address=ip_address,
        )
        db.add(log)
        db.commit()
        return log

    def query_logs(
        self,
        db: Session,
        notebook_id: int,
        resource_type: str = None,
        user_id: int = None,
        start_date=None,
        end_date=None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[AuditLog], int]:
        """查询审计日志"""
        query = db.query(AuditLog).filter(AuditLog.notebook_id == notebook_id)
        if resource_type:
            query = query.filter(AuditLog.resource_type == resource_type)
        if user_id:
            query = query.filter(AuditLog.user_id == user_id)
        if start_date:
            query = query.filter(AuditLog.created_at >= start_date)
        if end_date:
            query = query.filter(AuditLog.created_at <= end_date)
        total = query.count()
        logs = query.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
        return logs, total


audit_service = AuditService()
