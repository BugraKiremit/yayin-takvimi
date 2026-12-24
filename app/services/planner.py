"""İş kurallarını veritabanıyla birleştirir."""

from __future__ import annotations

import csv
import io
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.errors import NotFoundError, PlanError
from app.domain.planning import clashes, is_overdue, next_free
from app.domain.platforms import Platform, text_problems
from app.domain.status import DELETABLE, EDITABLE, Status, ensure_transition
from app.models import Content, StatusChange


@dataclass(frozen=True)
class Draft:
    title: str
    platform: Platform
    text: str = ""
    media_url: str = ""
    publish_at: datetime | None = None


class Planner:
    def __init__(self, db: Session, now: Callable[[], datetime]) -> None:
        self.db = db
        self.now = now

    # --- F1: içerik ekleme ve düzenleme --------------------------------------
    def get(self, content_id: int) -> Content:
        content = self.db.get(Content, content_id)
        if content is None:
            raise NotFoundError("İçerik bulunamadı.")
        return content

    def add(self, draft: Draft) -> Content:
        content = Content(status=Status.IDEA, created_at=self.now())
        self._fill(content, draft)
        content.history.append(StatusChange(at=self.now(), new=Status.IDEA))
        self.db.add(content)
        self.db.commit()
        return content

    def update(self, content_id: int, draft: Draft) -> Content:
        content = self.get(content_id)
        if content.status not in EDITABLE:
            raise PlanError(f"“{content.status}” durumundaki içerik düzenlenemez.")
        if content.status == Status.PLANNED:
            self._require_plannable(draft, content.id)
        self._fill(content, draft)
        self.db.commit()
        return content

    def delete(self, content_id: int) -> None:
        content = self.get(content_id)
        if content.status not in DELETABLE:
            raise PlanError(f"“{content.status}” durumundaki içerik silinemez, önce iptal edin.")
        self.db.delete(content)
        self.db.commit()

    @staticmethod
    def _fill(content: Content, draft: Draft) -> None:
        if not draft.title.strip():
            raise PlanError("Başlık boş olamaz.")
        content.title = draft.title.strip()
        content.platform = draft.platform
        content.text = draft.text.strip()
        content.media_url = draft.media_url.strip()
        content.publish_at = draft.publish_at

    # --- F2: yayın tarihi ----------------------------------------------------
    def problems(self, draft: Draft, content_id: int | None = None) -> list[str]:
        """İçeriğin planlanmasına engel olan her şeyi birlikte döndürür."""
        found = text_problems(draft.platform, draft.text, draft.media_url)
        if draft.publish_at is None:
            return [*found, "Yayın tarihi seçilmedi."]
        if draft.publish_at <= self.now():
            return [*found, "Yayın tarihi geçmişte."]
        taken = self._taken(draft.platform, content_id)
        if near := clashes(draft.publish_at, taken):
            free = next_free(draft.publish_at, taken)
            found.append(
                f"{near[0]:%d.%m %H:%M} saatinde başka bir {draft.platform} yayını var. "
                f"İlk uygun saat: {free:%d.%m.%Y %H:%M}."
            )
        return found

    def _taken(self, platform: Platform, except_id: int | None) -> list[datetime]:
        stmt = select(Content.publish_at).where(
            Content.platform == platform, Content.status == Status.PLANNED
        )
        if except_id is not None:
            stmt = stmt.where(Content.id != except_id)
        return [moment for moment in self.db.scalars(stmt) if moment]

    def _require_plannable(self, draft: Draft, content_id: int) -> None:
        if found := self.problems(draft, content_id):
            raise PlanError(" ".join(found))

    # --- F3: durum takibi ----------------------------------------------------
    def move(self, content_id: int, target: Status, published_url: str = "") -> Content:
        content = self.get(content_id)
        ensure_transition(Status(content.status), target)
        if target == Status.REVIEW and not content.text:
            raise PlanError("Metni boş içerik onaya gönderilemez.")
        if target == Status.PLANNED:
            self._require_plannable(as_draft(content), content.id)
        if target == Status.PUBLISHED:
            if not published_url.startswith("https://"):
                raise PlanError("Yayınlanan gönderinin https:// bağlantısını girin.")
            content.published_url = published_url.strip()
        content.history.append(StatusChange(at=self.now(), old=content.status, new=target))
        content.status = target
        self.db.commit()
        return content

    def overdue(self, content: Content) -> bool:
        return is_overdue(content.status == Status.PLANNED, content.publish_at, self.now())

    # --- F4: takvim ----------------------------------------------------------
    def between(self, first: date, last: date, platform: str = "") -> dict[date, list[Content]]:
        start = datetime.combine(first, datetime.min.time())
        stmt = (
            select(Content)
            .where(Content.publish_at >= start)
            .where(Content.publish_at < start + (last - first) + timedelta(days=1))
            .where(Content.status != Status.CANCELLED)
            .order_by(Content.publish_at, Content.id)
        )
        if platform:
            stmt = stmt.where(Content.platform == platform)
        days: dict[date, list[Content]] = {}
        for content in self.db.scalars(stmt):
            days.setdefault(content.publish_at.date(), []).append(content)
        return days

    def planned(self) -> list[Content]:
        stmt = select(Content).where(Content.status == Status.PLANNED)
        return list(self.db.scalars(stmt.order_by(Content.publish_at)))

    # --- F5: liste ve rapor --------------------------------------------------
    def search(self, status: str = "", platform: str = "", query: str = "") -> list[Content]:
        stmt = select(Content).order_by(Content.publish_at.is_(None), Content.publish_at)
        if status:
            stmt = stmt.where(Content.status == status)
        if platform:
            stmt = stmt.where(Content.platform == platform)
        if query.strip():
            stmt = stmt.where(Content.title.icontains(query.strip(), autoescape=True))
        return list(self.db.scalars(stmt))

    def counts(self) -> dict[str, int]:
        rows = self.db.execute(select(Content.status, func.count()).group_by(Content.status))
        found = {status: count for status, count in rows}
        return {str(status): found.get(status, 0) for status in Status}

    def report_csv(self) -> str:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            ["No", "Başlık", "Platform", "Durum", "Yayın tarihi", "Gecikti", "Bağlantı"]
        )
        for c in self.search():
            when = f"{c.publish_at:%d.%m.%Y %H:%M}" if c.publish_at else ""
            late = "evet" if self.overdue(c) else ""
            cells = [c.title, c.platform, c.status, when, late, c.published_url]
            writer.writerow([c.id, *map(_safe_cell, cells)])
        return out.getvalue()


def as_draft(content: Content) -> Draft:
    return Draft(
        content.title,
        Platform(content.platform),
        content.text,
        content.media_url,
        content.publish_at,
    )


def _safe_cell(value: str) -> str:
    """Tablo programlarının formül sanabileceği hücreleri etkisizleştirir."""
    return f"'{value}" if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value
