"""C-23, the learning report of each Monday (IA-674). For the owner alone: a reader has no route."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Query

from fbi.api.contracts.intelligence.learning_report import LearningReport
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.services import learning_report

admin_router = APIRouter(tags=["admin: learning"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]


@admin_router.get("/intelligence/learning", response_model=Envelope[LearningReport])
def get_learning_report(conn: Db, week: Annotated[date | None, Query(description="The Monday of the report; the newest one without it.")] = None) -> Envelope[LearningReport]:
    """C-23, private projection: what the accounts of a week left to learn, five conclusions at most, each with the rung it stands on."""
    return learning_report.private_report(conn, week)
