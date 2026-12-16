from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
EntityId = Annotated[int, Field(gt=0, le=2**63 - 1)]
CaseStatus = Literal["open", "suspended", "closed"]
ExaminationStatus = Literal["pending", "completed", "cancelled"]
ReviewStatus = Literal["pending", "closed"]
ReviewResult = Literal["confirmed", "rejected", "inconclusive"]
T = TypeVar("T")


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Page(BaseModel, Generic[T]):
    items: list[T]
    limit: int
    offset: int
    has_more: bool


class CaseInput(Input):
    case_number: Name
    registered_on: date
    status: CaseStatus = "open"


class Case(CaseInput):
    id: EntityId


class SceneInput(Input):
    address: Name
    district: Name
    place_type: Name
    latitude: Annotated[Decimal, Field(ge=-90, le=90, max_digits=8, decimal_places=6)] | None = None
    longitude: Annotated[Decimal, Field(ge=-180, le=180, max_digits=9, decimal_places=6)] | None = None


class Scene(SceneInput):
    id: EntityId


class IndicatorInput(Input):
    name: Name
    category: Name
    description: Description


class Indicator(IndicatorInput):
    id: EntityId


class IndicatorNote(Input):
    indicator_id: EntityId
    rationale: Description


class EpisodeEdit(Input):
    category: Name
    description: Description


class EpisodeInput(EpisodeEdit):
    case_id: EntityId
    scene_id: EntityId
    occurred_at: AwareDatetime
    indicators: Annotated[list[IndicatorNote], Field(max_length=100)] = Field(default_factory=list)


class Episode(EpisodeEdit):
    id: EntityId
    case_id: EntityId
    scene_id: EntityId
    occurred_at: datetime


class EpisodeDetail(Episode):
    indicators: list[IndicatorNote]


class EvidenceInput(Input):
    episode_id: EntityId
    inventory_number: Name
    kind: Name
    collected_on: date
    description: Description
    examination_kind: Name
    requested_on: date
    due_on: date


class EvidenceEdit(Input):
    description: Description


class Evidence(EvidenceEdit):
    id: EntityId
    episode_id: EntityId
    inventory_number: Name
    kind: Name
    collected_on: date


class Examination(BaseModel):
    id: EntityId
    evidence_id: EntityId
    kind: Name
    status: ExaminationStatus
    requested_on: date
    due_on: date
    finished_on: date | None
    conclusion: str | None


class EvidenceRegistration(BaseModel):
    evidence: Evidence
    examination: Examination


class ExaminationDate(Input):
    finished_on: date


class FinishExamination(ExaminationDate):
    summary: Description


class ReviewInput(Input):
    first_episode_id: EntityId
    second_episode_id: EntityId
    rationale: Description


class Review(BaseModel):
    id: EntityId
    episode_low_id: EntityId
    episode_high_id: EntityId
    rationale: str
    status: ReviewStatus
    opened_at: datetime
    closed_at: datetime | None
    result: ReviewResult | None
    comment: str | None


class FinishReview(Input):
    result: ReviewResult
    comment: Description
