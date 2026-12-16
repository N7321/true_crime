from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response
from psycopg.types.json import Jsonb
from sqlalchemy import text

from forensic.api_db import DB, Pagination, SortDirection, collection, one
from forensic.schemas import (
    EntityId, Episode, EpisodeDetail, EpisodeEdit, EpisodeInput, Evidence, EvidenceEdit,
    EvidenceInput, EvidenceRegistration, Examination, ExaminationDate, ExaminationStatus,
    FinishExamination, FinishReview, Page, Review, ReviewInput, ReviewStatus,
)


router = APIRouter()
EPISODES = "SELECT t.* FROM forensic.episodes t"
EVIDENCE = "SELECT t.* FROM forensic.evidence t"
EXAMINATIONS = """
    SELECT t.*, c.summary AS conclusion FROM forensic.examinations t
    LEFT JOIN forensic.examination_conclusions c ON c.examination_id=t.id
"""
REVIEWS = "SELECT t.* FROM forensic.link_reviews t"


def episode_detail(conn, episode_id):
    episode = one(conn, EPISODES + " WHERE t.id=:id", {"id": episode_id})
    indicators = conn.execute(text("""
        SELECT indicator_id, rationale FROM forensic.episode_indicators
        WHERE episode_id=:id ORDER BY indicator_id
    """), {"id": episode_id}).mappings()
    return episode | {"indicators": [dict(row) for row in indicators]}


@router.get("/episodes", response_model=Page[Episode], tags=["Эпизоды"])
def list_episodes(
    conn: DB, paging: Pagination, case_id: EntityId | None = None,
    category: Annotated[str | None, Query(min_length=1, max_length=160)] = None,
    sort: Literal["id", "occurred_at", "category"] = "occurred_at",
    direction: SortDirection = "desc",
):
    return collection(
        conn, EPISODES, paging, {"case_id": ("t.case_id=:case_id", case_id), "category": ("t.category=:category", category)},
        sort, direction, {name: f"t.{name}" for name in ("id", "occurred_at", "category")},
    )


@router.get("/episodes/{episode_id}", response_model=EpisodeDetail, tags=["Эпизоды"])
def get_episode(conn: DB, episode_id: EntityId):
    return episode_detail(conn, episode_id)


@router.post("/episodes", response_model=EpisodeDetail, status_code=201, tags=["Эпизоды"])
def register_episode(conn: DB, body: EpisodeInput):
    values = body.model_dump()
    values["indicators"] = Jsonb(values["indicators"])
    episode_id = conn.execute(text("""
        SELECT forensic.register_episode(:case_id, :scene_id, :occurred_at, :category, :description, :indicators)
    """), values).scalar_one()
    return episode_detail(conn, episode_id)


@router.put("/episodes/{episode_id}", response_model=EpisodeDetail, tags=["Эпизоды"])
def edit_episode(conn: DB, episode_id: EntityId, body: EpisodeEdit):
    one(conn, """
        UPDATE forensic.episodes SET category=:category, description=:description WHERE id=:id RETURNING id
    """, body.model_dump() | {"id": episode_id})
    return episode_detail(conn, episode_id)


@router.delete("/episodes/{episode_id}", status_code=204, tags=["Эпизоды"])
def delete_episode(conn: DB, episode_id: EntityId):
    one(conn, "DELETE FROM forensic.episodes WHERE id=:id RETURNING id", {"id": episode_id})
    return Response(status_code=204)


@router.get("/evidence", response_model=Page[Evidence], tags=["Доказательства"])
def list_evidence(
    conn: DB, paging: Pagination, episode_id: EntityId | None = None,
    sort: Literal["id", "collected_on", "inventory_number"] = "collected_on",
    direction: SortDirection = "desc",
):
    return collection(
        conn, EVIDENCE, paging, {"episode_id": ("t.episode_id=:episode_id", episode_id)}, sort, direction,
        {name: f"t.{name}" for name in ("id", "collected_on", "inventory_number")},
    )


@router.post("/evidence", response_model=EvidenceRegistration, status_code=201, tags=["Доказательства"])
def register_evidence(conn: DB, body: EvidenceInput):
    ids = one(conn, """
        SELECT * FROM forensic.register_evidence_and_examination(
            :episode_id, :inventory_number, :kind, :collected_on, :description,
            :examination_kind, :requested_on, :due_on
        )
    """, body.model_dump())
    return {
        "evidence": one(conn, EVIDENCE + " WHERE t.id=:id", {"id": ids["evidence_id"]}),
        "examination": one(conn, EXAMINATIONS + " WHERE t.id=:id", {"id": ids["examination_id"]}),
    }


@router.get("/evidence/{evidence_id}", response_model=Evidence, tags=["Доказательства"])
def get_evidence(conn: DB, evidence_id: EntityId):
    return one(conn, EVIDENCE + " WHERE t.id=:id", {"id": evidence_id})


@router.patch("/evidence/{evidence_id}", response_model=Evidence, tags=["Доказательства"])
def edit_evidence(conn: DB, evidence_id: EntityId, body: EvidenceEdit):
    return one(conn, """
        UPDATE forensic.evidence SET description=:description WHERE id=:id RETURNING *
    """, {"id": evidence_id, "description": body.description})


@router.get("/examinations", response_model=Page[Examination], tags=["Экспертизы"])
def list_examinations(
    conn: DB, paging: Pagination, evidence_id: EntityId | None = None,
    status: ExaminationStatus | None = None,
    sort: Literal["id", "due_on", "requested_on"] = "due_on",
    direction: SortDirection = "asc",
):
    filters = {"evidence_id": ("t.evidence_id=:evidence_id", evidence_id), "status": ("t.status=:status", status)}
    return collection(
        conn, EXAMINATIONS, paging, filters, sort, direction,
        {name: f"t.{name}" for name in ("id", "due_on", "requested_on")},
    )


@router.get("/examinations/{examination_id}", response_model=Examination, tags=["Экспертизы"])
def get_examination(conn: DB, examination_id: EntityId):
    return one(conn, EXAMINATIONS + " WHERE t.id=:id", {"id": examination_id})


@router.post("/examinations/{examination_id}/complete", response_model=Examination, tags=["Экспертизы"])
def complete_examination(conn: DB, examination_id: EntityId, body: FinishExamination):
    conn.execute(
        text("SELECT forensic.finish_examination(:id, :finished_on, :summary)"),
        body.model_dump() | {"id": examination_id},
    )
    return get_examination(conn, examination_id)


@router.post("/examinations/{examination_id}/cancel", response_model=Examination, tags=["Экспертизы"])
def cancel_examination(conn: DB, examination_id: EntityId, body: ExaminationDate):
    conn.execute(
        text("SELECT forensic.cancel_examination(:id, :finished_on)"),
        body.model_dump() | {"id": examination_id},
    )
    return get_examination(conn, examination_id)


@router.get("/reviews", response_model=Page[Review], tags=["Проверка связей"])
def list_reviews(
    conn: DB, paging: Pagination, status: ReviewStatus | None = None,
    sort: Literal["id", "opened_at", "closed_at"] = "opened_at",
    direction: SortDirection = "desc",
):
    return collection(
        conn, REVIEWS, paging, {"status": ("t.status=:status", status)}, sort, direction,
        {name: f"t.{name}" for name in ("id", "opened_at", "closed_at")},
    )


@router.get("/reviews/{review_id}", response_model=Review, tags=["Проверка связей"])
def get_review(conn: DB, review_id: EntityId):
    return one(conn, REVIEWS + " WHERE t.id=:id", {"id": review_id})


@router.post("/reviews", response_model=Review, status_code=201, tags=["Проверка связей"])
def start_review(conn: DB, body: ReviewInput):
    review_id = conn.execute(text("""
        SELECT forensic.start_review(:first_episode_id, :second_episode_id, :rationale)
    """), body.model_dump()).scalar_one()
    return get_review(conn, review_id)


@router.post("/reviews/{review_id}/close", response_model=Review, tags=["Проверка связей"])
def close_review(conn: DB, review_id: EntityId, body: FinishReview):
    conn.execute(
        text("SELECT forensic.finish_review(:id, :result, :comment)"), body.model_dump() | {"id": review_id},
    )
    return get_review(conn, review_id)
