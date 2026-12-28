"""Tests run offline against their own databases, so they never touch demo data."""

import os

import psycopg
import pytest

ADMIN_URL = os.environ.get("POSTGRES_URL", "postgresql://repair:repair@127.0.0.1:55432/repair")
TEST_DB = os.environ.get("TEST_DB", "repair_test")  # set it to run test files side by side
os.environ["POSTGRES_URL"] = ADMIN_URL.rsplit("/", 1)[0] + f"/{TEST_DB}"
os.environ["MONGO_DB"] = TEST_DB
os.environ["LLM_MODEL"] = ""
os.environ["LANGSMITH_TRACING"] = "false"

from repair_agent.__main__ import make_context, reset  # noqa: E402
from repair_agent.graph import build_graph, run_call  # noqa: E402
from repair_agent.line import ScriptedLine  # noqa: E402


@pytest.fixture(scope="session")
def shared_context():
    with psycopg.connect(ADMIN_URL, autocommit=True) as db:
        if not db.execute("SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DB,)).fetchone():
            db.execute(f'CREATE DATABASE "{TEST_DB}"')
    return make_context()


@pytest.fixture
def ctx(shared_context):
    reset(shared_context)
    return shared_context


@pytest.fixture
def call(ctx):
    """call("V01", menu=["1"], replies=[...]) runs one call and returns the final state."""
    graph = build_graph()

    def run(visit_id, menu, replies=()):
        visit = next(v for v in ctx.bookings.visits_to_call() if v["id"] == visit_id)
        ctx.line = ScriptedLine({"menu": menu, "replies": list(replies)})
        return run_call(graph, visit, ctx)

    return run
