from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class PDRecord(BaseModel):
    """单条方案偏离记录"""
    id: int
    subject_id: int
    subject_number: Optional[str] = None
    pd_type: str
    pd_description: str
    visit_name: Optional[str] = None
    planned_date: Optional[datetime] = None
    actual_date: Optional[datetime] = None
    window_days: Optional[int] = None
    identified_at: datetime

    class Config:
        from_attributes = True


class PDTypeCount(BaseModel):
    """PD 类型计数"""
    pd_type: str
    count: int


class PDSiteSummary(BaseModel):
    """中心级别 PD 统计"""
    site_id: str
    site_name: str
    subject_count: int
    pd_count: int
    pd_rate_per_subject: float
    pd_by_type: dict = {}


class PDSummary(BaseModel):
    """人群 PD 汇总"""
    total_pds: int = 0
    pd_count_by_type: dict = {}
    pd_count_by_site: dict = {}
    top_pd_types: list[PDTypeCount] = []
    avg_pds_per_subject: float = 0.0
