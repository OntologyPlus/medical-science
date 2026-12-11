"""Initialize a genuinely empty database at the current schema; refuse existing data."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--empty-database", action="store_true", required=True)
    parser.parse_args()
    from sqlalchemy import inspect
    from app.main import app
    from app.database import Base, engine
    from alembic.config import Config
    from alembic import command
    if inspect(engine).get_table_names():
        raise RuntimeError("Database is not empty; use reviewed Alembic upgrades")
    Base.metadata.create_all(engine)
    cfg = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).parents[1] / "alembic"))
    command.stamp(cfg, "a1agent011")
    print("Empty database initialized at a1agent011")


if __name__ == "__main__":
    main()
