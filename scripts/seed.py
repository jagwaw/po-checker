"""Load the demo job and its estimate. Safe to run again. Run: python -m scripts.seed"""

from supabase import Client

from app.db import get_client
from scripts.sample_data import ESTIMATE, JOB


def seed(client: Client) -> None:
    client.table("jobs").upsert(JOB, on_conflict="id").execute()
    client.table("estimate_lines").upsert(
        [
            {
                "job_id": JOB["id"],
                "cost_code": cost_code,
                "description": description,
                "budget_amount": str(budget),
            }
            for cost_code, description, budget in ESTIMATE
        ],
        on_conflict="job_id,cost_code",
    ).execute()


if __name__ == "__main__":
    seed(get_client())
    print(f"Seeded {JOB['name']} with {len(ESTIMATE)} cost codes.")
