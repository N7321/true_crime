from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import AwareDatetime, BaseModel
from sqlalchemy import text

from forensic.api_db import DB, Pagination, one, page
from forensic.db import SQL
from forensic.schemas import CaseStatus, EntityId, Examination, Page, ReviewStatus


router = APIRouter(prefix="/reports", tags=["Отчёты"])
District = Annotated[str | None, Query(min_length=1, max_length=160)]


class CaseOverview(BaseModel):
    id: EntityId
    case_number: str
    status: CaseStatus
    registered_on: date
    episode_count: int
    last_episode_at: datetime | None


class IndicatorBrief(BaseModel):
    id: EntityId
    name: str
    category: str


class EvidenceQueueItem(BaseModel):
    id: EntityId
    evidence_id: EntityId
    inventory_number: str
    kind: str
    due_on: date
    case_number: str
    episode_id: EntityId
    overdue_days: int


class PendingReview(BaseModel):
    id: EntityId
    opened_at: datetime
    episode_low_id: EntityId
    episode_high_id: EntityId
    rationale: str
    first_case_id: EntityId
    second_case_id: EntityId
    shared_count: int


class Match(BaseModel):
    episode_id: EntityId
    case_id: EntityId
    occurred_at: datetime
    category: str
    district: str
    shared_count: int
    rank: int
    shared_indicators: list[IndicatorBrief]
    review_id: EntityId | None
    review_status: ReviewStatus | None


class DistrictIndicator(BaseModel):
    district: str
    indicator_id: EntityId
    name: str
    category: str
    episode_count: int


class MonthlyDistrictActivity(BaseModel):
    month: date
    district: str
    episode_count: int
    case_count: int
    month_delta: int | None
    cumulative_episodes: int


class ReviewOutcome(BaseModel):
    month: date
    started: int
    pending: int
    closed: int
    confirmed: int
    rejected: int
    inconclusive: int
    cumulative_closed: int
    mean_hours_to_close: Decimal | None
    confirmed_percent: Decimal | None


class MonthlySummary(BaseModel):
    month: date
    district: str
    category: str
    episode_count: int


class ExaminationRegister(Examination):
    inventory_number: str
    episode_id: EntityId
    case_id: EntityId


@lru_cache
def sql_report(stem):
    return (SQL / "reports" / f"{stem}.sql").read_text(encoding="utf-8")


def check_range(start, stop):
    if start is not None and stop is not None and start >= stop:
        raise HTTPException(422, "Конец периода должен быть позже начала.")


@router.get("/case-overview", response_model=Page[CaseOverview])
def case_overview(conn: DB, paging: Pagination, registered_from: date = date(2000, 1, 1)):
    return page(conn, sql_report("01_case_overview"), {"registered_from": registered_from}, paging)


@router.get("/unused-indicators", response_model=Page[IndicatorBrief])
def unused_indicators(conn: DB, paging: Pagination):
    return page(conn, sql_report("02_unused_indicators"), {}, paging)


@router.get("/overdue-examinations", response_model=Page[EvidenceQueueItem])
def overdue_examinations(
    conn: DB, paging: Pagination, as_of: date,
    kind: Annotated[str, Query(min_length=1, max_length=160)],
):
    return page(conn, sql_report("03_evidence_queue"), {"as_of": as_of, "kind": kind}, paging)


@router.get("/pending-reviews", response_model=Page[PendingReview])
def pending_reviews(conn: DB, paging: Pagination, opened_before: AwareDatetime):
    return page(conn, sql_report("04_reviews_pending"), {"opened_before": opened_before}, paging)


@router.get("/matches/{episode_id}", response_model=Page[Match])
def matches(
    conn: DB, episode_id: EntityId, paging: Pagination, district: District = None,
    category: Annotated[str | None, Query(min_length=1, max_length=160)] = None,
    occurred_from: AwareDatetime | None = None, occurred_to: AwareDatetime | None = None,
    min_shared: Annotated[int, Query(ge=1, le=100)] = 1,
):
    check_range(occurred_from, occurred_to)
    one(conn, "SELECT id FROM forensic.episodes WHERE id=:id FOR KEY SHARE", {"id": episode_id})
    return page(conn, sql_report("05_matches"), {
        "episode": episode_id, "district": district, "category": category,
        "occurred_from": occurred_from, "occurred_to": occurred_to, "min_shared": min_shared,
    }, paging)


@router.get("/district-indicators", response_model=Page[DistrictIndicator])
def district_indicators(
    conn: DB, paging: Pagination, occurred_from: AwareDatetime, occurred_to: AwareDatetime,
    district: District = None, min_episodes: Annotated[int, Query(ge=1, le=2**31 - 1)] = 2,
):
    check_range(occurred_from, occurred_to)
    return page(conn, sql_report("06_district_indicators"), {
        "occurred_from": occurred_from, "occurred_to": occurred_to,
        "district": district, "min_episodes": min_episodes,
    }, paging)


@router.get("/monthly-district-activity", response_model=Page[MonthlyDistrictActivity])
def monthly_district_activity(
    conn: DB, paging: Pagination, from_month: date, until_month: date, district: District = None,
):
    check_range(from_month, until_month)
    months = (until_month.year - from_month.year) * 12 + until_month.month - from_month.month
    if from_month.day != 1 or until_month.day != 1 or months > 36:
        raise HTTPException(422, "Укажите первые числа месяцев и период не длиннее 36 месяцев.")
    return page(conn, sql_report("07_monthly_district_activity"), {
        "from_month": from_month, "until_month": until_month, "district": district,
    }, paging)


@router.get("/review-outcomes", response_model=Page[ReviewOutcome])
def review_outcomes(conn: DB, paging: Pagination, opened_from: AwareDatetime, opened_to: AwareDatetime):
    check_range(opened_from, opened_to)
    return page(conn, sql_report("08_review_outcomes"), {"opened_from": opened_from, "opened_to": opened_to}, paging)


@router.get("/examination-register", response_model=Page[ExaminationRegister])
def examination_register(conn: DB, paging: Pagination, case_id: EntityId):
    return page(conn, """
        SELECT examination_id AS id, evidence_id, kind, requested_on, due_on, status,
               finished_on, conclusion, inventory_number, episode_id, case_id
        FROM forensic.v_examination_register WHERE case_id=:case_id
        ORDER BY due_on, examination_id LIMIT :limit OFFSET :offset
    """, {"case_id": case_id}, paging)


@router.get("/monthly-summary", response_model=Page[MonthlySummary])
def monthly_summary(conn: DB, paging: Pagination):
    return page(conn, """
        SELECT month, district, category, episode_count FROM forensic.mv_monthly_episode_counts
        ORDER BY month DESC, district, category LIMIT :limit OFFSET :offset
    """, {}, paging)


@router.post("/monthly-summary/refresh", status_code=204)
def refresh_monthly_summary(conn: DB):
    conn.execute(text("SELECT forensic.refresh_monthly_episode_counts()"))
    return Response(status_code=204)
