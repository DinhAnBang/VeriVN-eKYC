from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.db.session import engine
from app.main import app


def test_health_endpoint() -> None:
    """Verify /health reports ok with PostgreSQL and pgvector active."""
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"
    assert payload["pgvector"] is True


def test_core_tables_created() -> None:
    """Verify all four core tables exist after app initialization."""
    with TestClient(app):
        tables = set(inspect(engine).get_table_names())

    expected_tables = {"ekyc_sessions", "audit_logs", "review_tickets", "policy_chunks"}
    assert expected_tables.issubset(tables)
