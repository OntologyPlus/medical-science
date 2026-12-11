import os
import logging
import traceback
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import SQLAlchemyError
from pydantic import ValidationError

from app.config import settings
from app.database import engine, Base
from app.elasticsearch_client import es_client

# Import routers
from app.routers import notebook_router, document_router, chat_router, ai_router, annotation_router, handover_router, completeness_router, literature_router, wiki_router, competitor_router, monitoring_router, audio_router, writing_router, audit_router, search_router, runtime_router
from app.routers.dashboard import router as dashboard_router
from app.routers.auth import router as auth_router
from app.routers.esig import router as esig_router
from app.routers.diff import router as diff_router
from app.routers.notification import router as notification_router
from app.routers.link import router as link_router
from app.routers.ontology import router as ontology_router
from app.routers.action import router as action_router
from app.routers.efficacy import router as efficacy_router
from app.routers.safety import router as safety_router
from app.routers.laboratory import router as laboratory_router
from app.routers.patient_profile import router as patient_profile_router
from app.routers.ctgov import router as ctgov_router
from app.routers.eln import router as eln_router
from app.routers.ctms import router as ctms_router
from app.routers.pharmacovigilance import router as pv_router
from app.routers.rdms import router as rdms_router
from app.routers.qms import router as qms_router
from app.routers.etmf import router as etmf_router
from app.routers.lims import router as lims_router
from app.routers.sdms import router as sdms_router
from app.routers.plm import router as plm_router
from app.routers.regulatory import router as regulatory_router
from app.routers.regulatory_files import router as regulatory_files_router
from app.routers.compliance_audit import router as compliance_audit_router
from app.routers.triage import router as triage_router
from app.routers.inventory import router as inventory_router
from app.routers.equipment import router as equipment_router
from app.routers.protected_files import router as protected_files_router
from app.routers.clinical_dictionary import router as clinical_dictionary_router
from app.routers.governance import router as governance_router
from app.routers.agent_runtime import router as agent_runtime_router

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Starting application...")

    # Apply Alembic migrations (preferred)
    if settings.db_auto_migrate:
        from app.database_migrate import run_migrations
        migrated = run_migrations()
        if not migrated:
            raise RuntimeError("Database migration failed; refusing to start with an unknown schema")
        else:
            logger.info("Database schema up to date via Alembic")
    elif settings.db_use_create_all_fallback:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created via create_all")

    # Ensure Elasticsearch index exists
    try:
        es_client.ensure_index()
        logger.info("Elasticsearch index ready")
    except Exception as e:
        logger.warning(f"Elasticsearch initialization failed: {e}")

    # Create upload directory
    os.makedirs(settings.upload_dir, exist_ok=True)
    logger.info(f"Upload directory ready: {settings.upload_dir}")

    yield

    # Shutdown
    logger.info("Shutting down application...")


from fastapi import Depends
from app.services.security_scope import enforce_request_scope
from app.middleware.authenticated_blinding import AuthenticatedBlindingMiddleware

app = FastAPI(
    title=settings.app_name,
    description="NotebookLM式医学知识平台 API",
    version="1.0.0",
    lifespan=lifespan,
    dependencies=[Depends(enforce_request_scope)],
)

# CORS — 限制允许的来源，避免 allow_origins=["*"] 带来的安全风险
# 开发环境允许 localhost/127.0.0.1，生产环境应配置具体域名
ALLOWED_ORIGINS = [
    "http://localhost:5173",    # Vite dev server
    "http://localhost:3000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# Blind Data Isolation (must be after CORS but before routers process requests)
app.add_middleware(AuthenticatedBlindingMiddleware)

# Uploaded documents and generated audio previously served via anonymous
# StaticFiles mounts (anyone who guessed a filename could download PHI/clinical
# files with no auth). They are now served through protected_files_router,
# which requires a valid session and blocks path traversal.
os.makedirs(settings.upload_dir, exist_ok=True)
os.makedirs(os.path.abspath("./audio_overviews"), exist_ok=True)
app.include_router(protected_files_router)

# Include routers
app.include_router(auth_router)
app.include_router(esig_router)
app.include_router(diff_router)
app.include_router(notification_router)
app.include_router(notebook_router)
app.include_router(document_router)
app.include_router(chat_router)
app.include_router(ai_router)
app.include_router(annotation_router)
app.include_router(handover_router)
app.include_router(completeness_router)
app.include_router(literature_router)
app.include_router(wiki_router)
app.include_router(competitor_router)
app.include_router(monitoring_router)
app.include_router(audio_router)
app.include_router(writing_router)
app.include_router(audit_router)
app.include_router(search_router)
app.include_router(runtime_router)
app.include_router(dashboard_router)
app.include_router(link_router)
app.include_router(ontology_router)
app.include_router(action_router)
app.include_router(efficacy_router)
app.include_router(safety_router)
app.include_router(laboratory_router)
app.include_router(patient_profile_router)
app.include_router(ctgov_router)
app.include_router(eln_router)
app.include_router(ctms_router)
app.include_router(pv_router)
app.include_router(rdms_router)
app.include_router(qms_router)
app.include_router(etmf_router)
app.include_router(lims_router)
app.include_router(sdms_router)
app.include_router(plm_router)
app.include_router(regulatory_router)
app.include_router(regulatory_files_router)
app.include_router(compliance_audit_router)
app.include_router(triage_router)
app.include_router(inventory_router)
app.include_router(equipment_router)
app.include_router(clinical_dictionary_router)
app.include_router(governance_router)
app.include_router(agent_runtime_router)


# Global exception handlers

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """统一验证错误响应格式"""
    errors = []
    for error in exc.errors():
        errors.append({
            "field": ".".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"],
        })
    return JSONResponse(
        status_code=422,
        content={
            "error": "validation_error",
            "message": "请求参数验证失败",
            "details": errors,
        },
    )


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
    """数据库异常处理"""
    logger.error(f"Database error: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "database_error",
            "message": "数据库操作失败",
            "detail": str(exc.orig) if hasattr(exc, "orig") else str(exc),
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """兜底异常处理"""
    if settings.debug:
        tb = traceback.format_exc()
        logger.error(f"Unhandled exception: {exc}\n{tb}")
    else:
        logger.error(f"Unhandled exception: {exc}")

    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_error",
            "message": "服务器内部错误",
            "detail": str(exc) if settings.debug else "请联系管理员",
        },
    )


@app.get("/health")
async def health_check():
    db_ok = True
    es_ok = es_client.ping()
    try:
        from sqlalchemy import text as _sql_text

        from app.database import SessionLocal
        db = SessionLocal()
        db.execute(_sql_text("SELECT 1"))
        db.close()
    except Exception:
        db_ok = False
    return {
        "status": "healthy" if (db_ok and es_ok) else "degraded",
        "database": "connected" if db_ok else "disconnected",
        "elasticsearch": "connected" if es_ok else "disconnected"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=settings.debug)
