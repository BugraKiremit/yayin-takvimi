"""İçeriğin durumları ve izin verilen geçişler."""

from __future__ import annotations

from enum import StrEnum

from app.domain.errors import PlanError


class Status(StrEnum):
    IDEA = "fikir"
    DRAFT = "taslak"
    REVIEW = "onayda"
    PLANNED = "planlandı"
    PUBLISHED = "yayınlandı"
    CANCELLED = "iptal"


TRANSITIONS: dict[Status, tuple[Status, ...]] = {
    Status.IDEA: (Status.DRAFT, Status.CANCELLED),
    Status.DRAFT: (Status.REVIEW, Status.CANCELLED),
    Status.REVIEW: (Status.PLANNED, Status.DRAFT, Status.CANCELLED),
    Status.PLANNED: (Status.PUBLISHED, Status.DRAFT, Status.CANCELLED),
    Status.PUBLISHED: (),
    Status.CANCELLED: (Status.DRAFT,),
}
EDITABLE = frozenset({Status.IDEA, Status.DRAFT, Status.REVIEW, Status.PLANNED})
DELETABLE = frozenset({Status.IDEA, Status.DRAFT, Status.CANCELLED})


def ensure_transition(current: Status, target: Status) -> None:
    if target not in TRANSITIONS[current]:
        raise PlanError(f"“{current}” durumundaki içerik “{target}” yapılamaz.")
