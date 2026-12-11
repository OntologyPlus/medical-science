"""Authenticated file serving.

Previously /uploads and /audio_overviews were mounted as plain StaticFiles,
meaning anyone who guessed or intercepted a file path could download
uploaded clinical documents or generated audio with zero authentication.
This replaces that mount with routes that require a valid session and
reject path traversal attempts.
"""
from __future__ import annotations

import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.document import Document
from app.services.security_scope import assert_scope_object

from app.config import settings
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(tags=["files"])


def _safe_resolve(base_dir: str, relative_path: str) -> str:
    base_dir = os.path.realpath(base_dir)
    target = os.path.realpath(os.path.join(base_dir, relative_path))
    if os.path.commonpath([base_dir, target]) != base_dir:
        raise HTTPException(status_code=400, detail="Invalid file path")
    if not os.path.isfile(target):
        raise HTTPException(status_code=404, detail="File not found")
    return target


@router.get("/uploads/{file_path:path}", summary="下载上传文件（需登录）")
def get_upload(file_path: str, user: User = Depends(_get_current_user), db: Session = Depends(get_db)):
    target = _safe_resolve(settings.upload_dir, file_path)
    documents = db.query(Document).all()
    document = next((d for d in documents if d.file_path and os.path.realpath(d.file_path) == target), None)
    if document is None:
        raise HTTPException(403, detail="No authorized source record for this file")
    assert_scope_object("notebook", document.notebook_id)
    return FileResponse(target)


@router.get("/audio_overviews/{file_path:path}", summary="下载音频概览（需登录）")
def get_audio_overview(file_path: str, user: User = Depends(_get_current_user)):
    import re
    match = re.fullmatch(r"audio_(\d+)_[a-f0-9]+\.mp3", file_path)
    if not match:
        raise HTTPException(403, detail="Unscoped audio file")
    assert_scope_object("notebook", int(match.group(1)))
    target = _safe_resolve(os.path.abspath("./audio_overviews"), file_path)
    return FileResponse(target)
