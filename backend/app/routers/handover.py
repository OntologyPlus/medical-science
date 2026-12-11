import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_db
from app.schemas.handover import (
    HandoverResponse,
    HandoverPackageResponse,
    HandoverPackageListResponse,
    OnboardingQuestionsResponse,
    OnboardingQuestion,
    RiskAssessmentResponse,
    RiskFactor,
    OnboardingPathResponse,
    OnboardingPathItem,
)
from app.services.notebook_service import notebook_service
from app.services.handover_service import handover_service

router = APIRouter(prefix="/api/notebooks/{notebook_id}", tags=["handover"])


class GenerateHandoverRequest(BaseModel):
    title: Optional[str] = None


@router.post(
    "/handover/generate",
    response_model=HandoverPackageResponse,
    status_code=201,
    summary="生成交接包",
)
def generate_handover(
    notebook_id: int,
    body: Optional[GenerateHandoverRequest] = None,
    db: Session = Depends(get_db),
):
    """生成笔记本交接包，包含项目摘要、上手路径、风险评估、文档和源文件"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    title = body.title if body else None
    package = handover_service.generate_handover(db, notebook_id, title=title)
    if not package:
        raise HTTPException(
            status_code=500,
            detail="Failed to generate handover package",
        )

    return _package_to_response(package)


@router.get(
    "/handover",
    response_model=HandoverPackageListResponse,
    summary="交接包列表",
)
def list_handovers(
    notebook_id: int,
    db: Session = Depends(get_db),
):
    """获取笔记本的所有交接包"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    packages = handover_service.get_handover_packages(db, notebook_id)
    return HandoverPackageListResponse(
        items=[_package_to_response(p) for p in packages],
        total=len(packages),
    )


@router.get(
    "/handover/{handover_id}",
    response_model=HandoverPackageResponse,
    summary="交接包详情",
)
def get_handover(
    notebook_id: int,
    handover_id: int,
    db: Session = Depends(get_db),
):
    """获取指定交接包的详细信息"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    package = handover_service.get_handover_package(db, handover_id)
    if not package or package.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Handover package not found")

    return _package_to_response(package)


@router.get(
    "/handover/{handover_id}/download",
    summary="下载交接包ZIP",
)
def download_handover(
    notebook_id: int,
    handover_id: int,
    db: Session = Depends(get_db),
):
    """下载交接包 ZIP 文件"""
    package = handover_service.get_handover_package(db, handover_id)
    if not package or package.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Handover package not found")

    if not package.zip_file_path or not os.path.exists(package.zip_file_path):
        raise HTTPException(status_code=404, detail="Handover ZIP file not found")

    filename = os.path.basename(package.zip_file_path)
    return FileResponse(
        path=package.zip_file_path,
        media_type="application/zip",
        filename=filename,
    )


@router.get(
    "/onboarding/questions",
    response_model=OnboardingQuestionsResponse,
    summary="获取引导问题（LLM动态生成）",
)
def get_onboarding_questions(
    notebook_id: int,
    db: Session = Depends(get_db),
):
    """基于文档内容LLM动态生成引导问题，帮助新成员快速了解项目"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    questions_data = handover_service.generate_onboarding_questions(db, notebook_id)

    if questions_data:
        questions = [
            OnboardingQuestion(
                question=q.get("question", ""),
                category=q.get("category", "general"),
                hint=q.get("hint"),
            )
            for q in questions_data
        ]
    else:
        # fallback：无法生成时返回基础问题
        questions = [
            OnboardingQuestion(
                question=f"这个笔记本「{notebook.name}」的主要研究目标是什么？",
                category="general",
                hint="查看笔记本描述和疾病领域信息",
            ),
            OnboardingQuestion(
                question="目前知识库中包含哪些类型的文档？",
                category="document",
                hint="浏览文档列表，按类别筛选",
            ),
        ]

    return OnboardingQuestionsResponse(questions=questions)


@router.post(
    "/handover/{handover_id}/summary",
    response_model=HandoverPackageResponse,
    summary="生成/重新生成项目摘要",
)
def regenerate_summary(
    notebook_id: int,
    handover_id: int,
    db: Session = Depends(get_db),
):
    """生成或重新生成项目要点摘要"""
    package = handover_service.get_handover_package(db, handover_id)
    if not package or package.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Handover package not found")

    summary = handover_service.generate_project_summary(db, notebook_id)
    if not summary:
        raise HTTPException(status_code=500, detail="Failed to generate project summary")

    package.summary = summary
    db.commit()
    db.refresh(package)

    return _package_to_response(package)


@router.post(
    "/handover/{handover_id}/risk",
    response_model=RiskAssessmentResponse,
    summary="执行风险评估",
)
def assess_risk(
    notebook_id: int,
    handover_id: int,
    db: Session = Depends(get_db),
):
    """执行动态风险评估"""
    package = handover_service.get_handover_package(db, handover_id)
    if not package or package.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Handover package not found")

    risk_result = handover_service.assess_risk(db, notebook_id)

    # 更新交接包的风险信息
    package.risk_level = risk_result["level"]
    package.risk_assessment = risk_result
    db.commit()

    return RiskAssessmentResponse(
        level=risk_result["level"],
        factors=[
            RiskFactor(
                name=f["name"],
                severity=f["severity"],
                description=f["description"],
            )
            for f in risk_result.get("factors", [])
        ],
    )


# ------------------------------------------------------------------
# Helper
# ------------------------------------------------------------------

def _package_to_response(package) -> HandoverPackageResponse:
    """将 HandoverPackage ORM 对象转为响应 schema"""
    return HandoverPackageResponse(
        id=package.id,
        notebook_id=package.notebook_id,
        title=package.title,
        status=package.status.value if hasattr(package.status, "value") else str(package.status),
        summary=package.summary,
        risk_level=package.risk_level,
        risk_assessment=package.risk_assessment,
        onboarding_path=package.onboarding_path,
        zip_file_path=package.zip_file_path,
        created_by=package.created_by,
        created_at=package.created_at,
        updated_at=package.updated_at,
    )
