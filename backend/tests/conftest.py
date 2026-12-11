import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))

import pytest
from sqlalchemy import create_engine, BigInteger
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker


@compiles(BigInteger, "sqlite")
def sqlite_bigint(type_, compiler, **kw):
    return "INTEGER"


@compiles(LONGTEXT, "sqlite")
def sqlite_longtext(type_, compiler, **kw):
    return "TEXT"


@pytest.fixture
def environment(tmp_path, monkeypatch):
    from app.main import app
    from app.database import Base, get_db
    from app.config import settings
    from app.models.user import User, RoleEnum
    from app.models.notebook import Notebook, NotebookMember, MemberRole
    from app.models.monitoring import Study, BlindStatus
    from app.services.auth_service import auth_service
    from app.services.security_scope import current_scope
    import importlib
    engine = create_engine(f"sqlite:///{tmp_path}/test.db", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    for module in [importlib.import_module("app.services."+name) for name in ("agent_runtime", "controlled_tools", "model_gateway", "rag_service")]:
        monkeypatch.setattr(module, "SessionLocal", factory)
    import app.routers.agent_runtime as router_module
    monkeypatch.setattr(router_module, "SessionLocal", factory)
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    Path(settings.upload_dir).mkdir()
    token = current_scope.set(None)
    with factory() as db:
        users = [User(id=1, username="monitor", role=RoleEnum.medical_monitor, is_active=True, password_hash=auth_service.hash_password("test-password")),
                 User(id=2, username="reviewer", role=RoleEnum.admin, is_active=True, password_hash=auth_service.hash_password("test-password")),
                 User(id=3, username="outsider", role=RoleEnum.writer, is_active=True, password_hash=auth_service.hash_password("test-password"))]
        db.add_all(users)
        db.add_all([Notebook(id=1, name="Owned", created_by=1), Notebook(id=2, name="Other", created_by=3)])
        db.add_all([NotebookMember(id=1, notebook_id=1, user_id=1, role=MemberRole.owner), NotebookMember(id=2, notebook_id=2, user_id=3, role=MemberRole.owner)])
        db.add_all([Study(id=1, name="A", created_by=1, blind_status=BlindStatus.blinded), Study(id=2, name="B", created_by=3, blind_status=BlindStatus.blinded)])
        db.commit()
        tokens = {u.id: auth_service.create_access_token(u) for u in users}
    def get_test_db():
        with factory() as db:
            yield db
    app.dependency_overrides[get_db] = get_test_db
    from fastapi.testclient import TestClient
    client = TestClient(app, raise_server_exceptions=True)
    yield client, factory, tokens, tmp_path
    app.dependency_overrides.clear()
    current_scope.reset(token)
    engine.dispose()


def auth(tokens, user=1):
    return {"Authorization": "Bearer "+tokens[user]}
