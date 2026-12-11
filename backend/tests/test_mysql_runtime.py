"""Real MySQL migration and SKIP LOCKED checks. CI supplies an isolated database."""
import os
from pathlib import Path
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
import uuid
import pytest


@pytest.mark.skipif(not os.environ.get("MEDICAL_TEST_DATABASE_URL"), reason="Isolated MySQL service not configured")
def test_mysql_incremental_migration_and_exclusive_claim(monkeypatch):
    from sqlalchemy import create_engine, inspect, text
    from sqlalchemy.engine import make_url
    from sqlalchemy.orm import sessionmaker
    from alembic.config import Config
    from alembic import command
    from app.main import app
    from app.database import Base
    from app.config import settings
    from app.models.agent_runtime import AgentRun
    from app.services import agent_runtime
    url = os.environ["MEDICAL_TEST_DATABASE_URL"]
    assert make_url(url).database.startswith("medical_agent_ci"), "Refuse destructive setup outside isolated CI database"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    removed = {
        "documents": ["study_id", "classification", "approved_for_ai", "approved_content_hash", "is_deleted"],
        "subjects": ["first_dose_date", "last_dose_date"],
        "adverse_events": ["worsened_at", "onset_precision"],
        "electronic_signatures": ["hash_scheme"], "approval_requests": ["consumed_at"],
        "ai_call_records": ["input_tokens", "output_tokens", "latency_ms", "cost", "cost_currency"],
    }
    with engine.begin() as connection:
        connection.execute(text("DROP INDEX ix_documents_study_id ON documents"))
        for table, columns in removed.items():
            for column in columns:
                connection.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))
        for table in ("agent_runs", "agent_events", "agent_tool_invocations", "agent_reviews", "clinical_rule_packages", "competitor_snapshots", "agent_schedules"):
            connection.execute(text(f"DROP TABLE {table}"))
    root = Path(__file__).parents[1]
    cfg = Config(str(root / "alembic.ini")); cfg.set_main_option("script_location", str(root / "alembic"))
    parsed = make_url(url)
    for key,value in {"db_host":parsed.host,"db_port":parsed.port or 3306,"db_user":parsed.username,"db_password":parsed.password,"db_name":parsed.database}.items():
        monkeypatch.setattr(settings,key,value)
    command.stamp(cfg,"a1ectd010p9")
    command.upgrade(cfg,"head")
    for table, columns in removed.items():
        assert set(columns).issubset({c['name'] for c in inspect(engine).get_columns(table)})
    factory=sessionmaker(bind=engine)
    monkeypatch.setattr(agent_runtime,"SessionLocal",factory)
    with factory() as db:
        db.add(AgentRun(id=str(uuid.uuid4()),actor_id=1,idempotency_key='mysql-test',request_hash='h'*64,kind='knowledge',scope_type='notebook',scope_id=1,input={},context={},checkpoint={},deadline=datetime.utcnow()+timedelta(minutes=10),status='QUEUED'));db.commit()
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(agent_runtime.claim_run,['worker-a','worker-b']))
    assert sum(r is not None for r in results)==1
    engine.dispose()
