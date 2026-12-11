from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.rdms import (
    RDProjectCreate, RDProjectUpdate, RDProjectResponse, RDProjectListResponse,
    RDTaskCreate, RDTaskUpdate, RDTaskResponse,
    RDMilestoneCreate, RDMilestoneResponse,
    GateReviewCreate, GateReviewResponse,
    RDResourceCreate, RDResourceResponse,
    RDBudgetCreate, RDBudgetItemCreate, RDBudgetResponse, RDBudgetItemResponse,
    RDProgressReportCreate, RDProgressReportResponse,
    RDProjectDashboardResponse,
)
from app.services.rdms_service import rdms_service
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(prefix="/api/rdms", tags=["RDMS"])


# ── 研发项目 ──────────────────────────────────────────

@router.get("/projects", response_model=list[RDProjectListResponse], summary="研发项目列表")
def list_projects(
    status: Optional[str] = None,
    therapeutic_area: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results = rdms_service.list_projects(
        db, status=status, therapeutic_area=therapeutic_area,
        page=page, page_size=page_size,
    )
    return [RDProjectListResponse(**r) for r in results]


@router.get("/projects/{project_id}", response_model=RDProjectResponse, summary="研发项目详情")
def get_project(project_id: int, db: Session = Depends(get_db)):
    result = rdms_service.get_project(db, project_id)
    if not result:
        raise HTTPException(status_code=404, detail="Project not found")
    return RDProjectResponse(**result)


@router.post("/projects", response_model=RDProjectResponse, status_code=201, summary="创建研发项目")
def create_project(data: RDProjectCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = rdms_service.create_project(db, data.model_dump(), user_id=user.id)
    return RDProjectResponse(**result)


@router.put("/projects/{project_id}", response_model=RDProjectResponse, summary="更新研发项目")
def update_project(project_id: int, data: RDProjectUpdate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = rdms_service.update_project(db, project_id, data.model_dump(exclude_unset=True), user_id=user.id)
    if not result:
        raise HTTPException(status_code=404, detail="Project not found")
    return RDProjectResponse(**result)


# ── 任务 (WBS) ──────────────────────────────────────────

@router.get("/projects/{project_id}/tasks", response_model=list[RDTaskResponse], summary="项目任务列表")
def list_tasks(
    project_id: int,
    parent_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    project = rdms_service.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    results = rdms_service.list_tasks(db, project_id, parent_id=parent_id)
    return [RDTaskResponse(**r) for r in results]


@router.post("/projects/{project_id}/tasks", response_model=RDTaskResponse, status_code=201, summary="创建任务")
def create_task(project_id: int, data: RDTaskCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    project = rdms_service.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    data_dict = data.model_dump()
    data_dict["project_id"] = project_id
    result = rdms_service.create_task(db, data_dict, user_id=user.id)
    return RDTaskResponse(**result)


@router.put("/tasks/{task_id}", response_model=RDTaskResponse, summary="更新任务")
def update_task(task_id: int, data: RDTaskUpdate, db: Session = Depends(get_db)):
    result = rdms_service.update_task(db, task_id, data.model_dump(exclude_unset=True))
    if not result:
        raise HTTPException(status_code=404, detail="Task not found")
    return RDTaskResponse(**result)


# ── 里程碑 ──────────────────────────────────────────

@router.get("/projects/{project_id}/milestones", response_model=list[RDMilestoneResponse], summary="项目里程碑列表")
def list_milestones(project_id: int, db: Session = Depends(get_db)):
    project = rdms_service.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    results = rdms_service.list_milestones(db, project_id)
    return [RDMilestoneResponse(**r) for r in results]


@router.post("/projects/{project_id}/milestones", response_model=RDMilestoneResponse, status_code=201, summary="创建里程碑")
def create_milestone(project_id: int, data: RDMilestoneCreate, db: Session = Depends(get_db)):
    project = rdms_service.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    data_dict = data.model_dump()
    data_dict["project_id"] = project_id
    result = rdms_service.create_milestone(db, data_dict)
    return RDMilestoneResponse(**result)


# ── 阶段门控 ──────────────────────────────────────────

@router.get("/projects/{project_id}/gate-reviews", response_model=list[GateReviewResponse], summary="项目阶段门控列表")
def list_gate_reviews(project_id: int, db: Session = Depends(get_db)):
    project = rdms_service.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    results = rdms_service.list_gate_reviews(db, project_id)
    return [GateReviewResponse(**r) for r in results]


@router.post("/projects/{project_id}/gate-reviews", response_model=GateReviewResponse, status_code=201, summary="创建阶段门控评审")
def create_gate_review(project_id: int, data: GateReviewCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    project = rdms_service.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    data_dict = data.model_dump()
    data_dict["project_id"] = project_id
    result = rdms_service.create_gate_review(db, data_dict, user_id=user.id)
    return GateReviewResponse(**result)


# ── 资源分配 ──────────────────────────────────────────

@router.get("/projects/{project_id}/resources", response_model=list[RDResourceResponse], summary="项目资源列表")
def list_resources(project_id: int, db: Session = Depends(get_db)):
    project = rdms_service.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    results = rdms_service.list_resources(db, project_id)
    return [RDResourceResponse(**r) for r in results]


@router.post("/projects/{project_id}/resources", response_model=RDResourceResponse, status_code=201, summary="创建资源分配")
def create_resource(project_id: int, data: RDResourceCreate, db: Session = Depends(get_db)):
    project = rdms_service.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    data_dict = data.model_dump()
    data_dict["project_id"] = project_id
    result = rdms_service.create_resource(db, data_dict)
    return RDResourceResponse(**result)


# ── 预算 ──────────────────────────────────────────

@router.get("/projects/{project_id}/budgets", response_model=list[RDBudgetResponse], summary="项目预算列表")
def list_budgets(project_id: int, db: Session = Depends(get_db)):
    project = rdms_service.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    results = rdms_service.list_budgets(db, project_id)
    return [RDBudgetResponse(**r) for r in results]


@router.post("/projects/{project_id}/budgets", response_model=RDBudgetResponse, status_code=201, summary="创建项目预算")
def create_budget(project_id: int, data: RDBudgetCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    project = rdms_service.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    data_dict = data.model_dump()
    data_dict["project_id"] = project_id
    result = rdms_service.create_budget(db, data_dict, user_id=user.id)
    return RDBudgetResponse(**result)


@router.get("/budgets/{budget_id}", response_model=RDBudgetResponse, summary="预算详情")
def get_budget(budget_id: int, db: Session = Depends(get_db)):
    result = rdms_service.get_budget(db, budget_id)
    if not result:
        raise HTTPException(status_code=404, detail="Budget not found")
    return RDBudgetResponse(**result)


# ── 进度报告 ──────────────────────────────────────────

@router.post("/projects/{project_id}/progress-reports", response_model=RDProgressReportResponse, status_code=201, summary="创建进度报告")
def create_progress_report(project_id: int, data: RDProgressReportCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    project = rdms_service.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    data_dict = data.model_dump()
    data_dict["project_id"] = project_id
    result = rdms_service.create_progress_report(db, data_dict, user_id=user.id)
    return RDProgressReportResponse(**result)


# ── RDMS 仪表盘 ──────────────────────────────────────────

@router.get("/dashboard", response_model=RDProjectDashboardResponse, summary="RDMS仪表盘")
def get_dashboard(db: Session = Depends(get_db)):
    return rdms_service.get_dashboard(db)
