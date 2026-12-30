from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app, format_money

JOB = {"id": str(uuid4()), "name": "Test Job", "client_name": "Test Client"}


@pytest.fixture
def client(monkeypatch):
    # No test may reach the real Supabase project.
    app.dependency_overrides[db.get_client] = lambda: None
    monkeypatch.setattr(db, "list_jobs", lambda _: [JOB])
    monkeypatch.setattr(db, "get_job", lambda _, job_id: JOB if str(job_id) == JOB["id"] else None)
    monkeypatch.setattr(
        db,
        "get_budget",
        lambda *_: [
            db.BudgetLine("A", "Under", Decimal("5000"), Decimal("1200.50"), Decimal("3799.50")),
            db.BudgetLine("B", "Over", Decimal("6500"), Decimal("8340"), Decimal("-1840")),
        ],
    )
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_job_list_links_to_the_job(client):
    assert f'href="/jobs/{JOB["id"]}"' in client.get("/").text


def test_job_page_shows_budget_approved_and_remaining(client):
    page = client.get(f"/jobs/{JOB['id']}").text

    assert all(amount in page for amount in ["$5,000.00", "$1,200.50", "$3,799.50"])
    assert "$1,840.00 over budget" in page


def test_unknown_job_is_404(client):
    assert client.get(f"/jobs/{uuid4()}").status_code == 404


def test_format_money():
    assert format_money(Decimal("1234.5")) == "$1,234.50"
    assert format_money(Decimal("-2")) == "-$2.00"
