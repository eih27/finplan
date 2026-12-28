"""Shared paths, rules and database connection."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv
from sqlalchemy import URL, Engine, create_engine

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"


@lru_cache
def rules() -> dict:
    return yaml.safe_load((ROOT / "config" / "data_rules.yaml").read_text())


def engine() -> Engine:
    load_dotenv(ROOT / ".env")
    env = os.environ
    url = URL.create(
        "mysql+pymysql", env["FINPLAN_DB_USER"], env["FINPLAN_DB_PASSWORD"],
        env["FINPLAN_DB_HOST"], int(env["FINPLAN_DB_PORT"]), env["FINPLAN_DB_NAME"],
        query={"charset": "utf8mb4"},
    )
    return create_engine(url, connect_args={"local_infile": True})
