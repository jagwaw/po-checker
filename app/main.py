from decimal import Decimal
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from supabase import Client

from app import db

app = FastAPI(title="po-checker")
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")


def format_money(amount: Decimal) -> str:
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


templates.env.filters["money"] = format_money

Database = Annotated[Client, Depends(db.get_client)]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def jobs_page(request: Request, client: Database):
    return templates.TemplateResponse(request, "jobs.html", {"jobs": db.list_jobs(client)})


@app.get("/jobs/{job_id}", response_class=HTMLResponse)
def job_page(request: Request, job_id: UUID, client: Database):
    job = db.get_job(client, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return templates.TemplateResponse(
        request, "job.html", {"job": job, "budget": db.get_budget(client, job_id)}
    )
