"""
ClinicalTrials.gov 数据采集 API 路由
实现需求文档 2.3: 竞品调研全部功能
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.ctgov_crawler import ctgov_crawler

router = APIRouter(prefix="/api/competitor", tags=["ctgov-crawler"])


@router.get(
    "/search-trials",
    summary="搜索 ClinicalTrials.gov 试验",
)
def search_trials(
    condition: str = Query(..., description="疾病条件"),
    intervention: Optional[str] = Query(None, description="干预药物"),
    phase: Optional[str] = Query(None, description="试验阶段"),
    location: Optional[str] = Query(None, description="地区"),
    db: Session = Depends(get_db),
):
    """搜索 ClinicalTrials.gov 上的临床试验"""
    try:
        results = ctgov_crawler.search_trials(
            condition=condition,
            intervention=intervention,
            phase=phase,
            location=location,
        )
        return {
            "message": "搜索完成",
            "total_results": len(results),
            "trials": results,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"搜索失败: {str(e)}")


@router.get(
    "/trial/{nct_id}",
    summary="获取试验详情",
)
def get_trial_detail(
    nct_id: str,
    db: Session = Depends(get_db),
):
    """获取指定 NCT ID 的试验详细信息"""
    try:
        detail = ctgov_crawler.fetch_trial_detail(nct_id)
        return {"message": "获取成功", "trial": detail}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取试验详情失败: {str(e)}")


@router.get(
    "/trial/{nct_id}/results",
    summary="获取试验结果",
)
def get_trial_results(
    nct_id: str,
    db: Session = Depends(get_db),
):
    """提取指定试验的结果数据"""
    try:
        results = ctgov_crawler.extract_trial_results(nct_id)
        return {"message": "提取成功", "results": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"提取试验结果失败: {str(e)}")


@router.post(
    "/trials/compare-results",
    summary="跨试验描述性结果对照",
)
def compare_trial_results(
    body: dict,
    db: Session = Depends(get_db),
):
    """按 NCT 列表拉取 ClinicalTrials.gov 结果并生成描述性对照表。"""
    from app.services.competitor_compare import compare_trial_results as build_compare

    nct_ids = body.get("nct_ids") or body.get("ncts") or []
    try:
        return build_compare(nct_ids)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"对照失败: {str(e)}")


@router.get(
    "/trial/{nct_id}/documents",
    summary="获取试验文档链接",
)
def get_trial_documents(
    nct_id: str,
    db: Session = Depends(get_db),
):
    """获取试验的 Protocol 和 SAP 文档链接"""
    try:
        docs = ctgov_crawler.download_protocol_sap(nct_id)
        return {"message": "获取成功", "documents": docs}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取文档链接失败: {str(e)}")


@router.post(
    "/trial/{nct_id}/save",
    summary="保存试验到数据库",
)
def save_trial(
    nct_id: str,
    db: Session = Depends(get_db),
):
    """获取试验详情并保存到数据库"""
    try:
        detail = ctgov_crawler.fetch_trial_detail(nct_id)
        trial_id = ctgov_crawler.save_to_database(db, detail)
        return {
            "message": "保存成功",
            "trial_id": trial_id,
            "nct_id": nct_id,
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"保存试验失败: {str(e)}")


@router.get(
    "/competitor/{disease_area}/{drug_name}",
    summary="获取或创建竞品药物",
)
def get_or_create_competitor(
    disease_area: str,
    drug_name: str,
    db: Session = Depends(get_db),
):
    """获取或创建竞品药物记录"""
    try:
        competitor_id = ctgov_crawler.get_or_create_competitor(
            db, disease_area, drug_name
        )
        return {
            "message": "获取/创建成功",
            "competitor_id": competitor_id,
            "disease_area": disease_area,
            "drug_name": drug_name,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"操作失败: {str(e)}")
