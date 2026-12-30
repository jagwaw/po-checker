import os
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from uuid import UUID

from dotenv import load_dotenv
from supabase import Client, create_client


@dataclass(frozen=True)
class BudgetLine:
    cost_code: str
    description: str
    budget: Decimal
    approved: Decimal
    remaining: Decimal


@lru_cache
def get_client() -> Client:
    # Connects on first use, so /health works even when Supabase is down.
    load_dotenv()
    return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])


def list_jobs(client: Client) -> list[dict]:
    return client.table("jobs").select("id, name, client_name").order("name").execute().data


def get_job(client: Client, job_id: UUID) -> dict | None:
    rows = (
        client.table("jobs").select("id, name, client_name").eq("id", str(job_id)).execute().data
    )
    return rows[0] if rows else None


def get_budget(client: Client, job_id: UUID) -> list[BudgetLine]:
    # ::text keeps money out of JSON numbers, which Python would read as floats.
    rows = (
        client.table("job_budget")
        .select(
            "cost_code, description, "
            "budget_amount::text, approved_amount::text, remaining_amount::text"
        )
        .eq("job_id", str(job_id))
        .order("cost_code")
        .execute()
        .data
    )
    return [
        BudgetLine(
            cost_code=row["cost_code"],
            description=row["description"],
            budget=Decimal(row["budget_amount"]),
            approved=Decimal(row["approved_amount"]),
            remaining=Decimal(row["remaining_amount"]),
        )
        for row in rows
    ]
