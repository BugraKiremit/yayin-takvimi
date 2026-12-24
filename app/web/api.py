"""JSON API ve operasyon uçları (sağlık, hazırlık, metrik)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from app.domain.ical import CalendarEvent, build_calendar
from app.domain.platforms import Platform
from app.domain.status import Status
from app.services.planner import Draft
from app.web.deps import Db, Plan

router = APIRouter()


class ContentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    platform: Platform
    status: Status
    publish_at: datetime | None
    published_url: str


class CheckIn(BaseModel):
    title: str = Field(default="-", max_length=120)
    platform: Platform
    text: str = Field(default="", max_length=10000)
    media_url: str = Field(default="", max_length=500)
    publish_at: datetime | None = None
    content_id: int | None = None


class CheckOut(BaseModel):
    ready: bool
    problems: list[str]


@router.get("/api/contents", tags=["içerik"])
def contents(
    planner: Plan, status: Status | None = None, platform: Platform | None = None
) -> list[ContentOut]:
    return [ContentOut.model_validate(c) for c in planner.search(status or "", platform or "")]


@router.post("/api/check", tags=["içerik"])
def check(body: CheckIn, planner: Plan) -> CheckOut:
    """İçerik bu hâliyle planlanabilir mi? Kayıt oluşturmaz."""
    when = body.publish_at.replace(tzinfo=None) if body.publish_at else None
    draft = Draft(body.title, body.platform, body.text, body.media_url, when)
    found = planner.problems(draft, body.content_id)
    return CheckOut(ready=not found, problems=found)


@router.get("/api/stats", tags=["içerik"])
def stats(planner: Plan) -> dict[str, int]:
    return planner.counts()


@router.get("/takvim.ics", tags=["takvim"])
def calendar_file(planner: Plan) -> Response:
    """Planlanan yayınları telefon ve bilgisayar takvimine eklenebilen dosya olarak verir."""
    events = [
        CalendarEvent(
            uid=f"icerik-{c.id}@yayin-takvimi",
            title=f"{c.platform}: {c.title}",
            description=c.text,
            starts_at=c.publish_at,
            ends_at=c.publish_at,
        )
        for c in planner.planned()
    ]
    return Response(
        build_calendar("Yayın Takvimi", events, planner.now()),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="yayin-takvimi.ics"'},
    )


@router.head("/healthz", include_in_schema=False)
@router.get("/healthz", tags=["operasyon"])
def healthz(request: Request) -> dict:
    """Süreç ayakta mı? Veritabanına bakmaz."""
    s = request.app.state.settings
    return {"status": "ok", "version": s.version, "commit": s.commit[:7]}


@router.head("/readyz", include_in_schema=False)
@router.get("/readyz", tags=["operasyon"])
def readyz(db: Db):
    """Trafik alabilir mi? Veritabanını yoklar."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        return JSONResponse({"status": "unavailable", "database": "down"}, 503)
    return {"status": "ready", "database": "up"}


@router.get("/metrics", include_in_schema=False)
def metrics(request: Request, planner: Plan) -> Response:
    m = request.app.state.metrics
    for status, count in planner.counts().items():
        m.contents.labels(status).set(count)
    m.overdue.set(sum(planner.overdue(c) for c in planner.planned()))
    return Response(generate_latest(m.registry), media_type=CONTENT_TYPE_LATEST)
