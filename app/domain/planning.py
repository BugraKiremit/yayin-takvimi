"""Yayın saati kuralları: çakışma, uygun saat önerisi, gecikme ve ay görünümü."""

from __future__ import annotations

from calendar import Calendar
from collections.abc import Iterable
from datetime import date, datetime, timedelta

MIN_GAP = timedelta(minutes=60)
STEP = timedelta(minutes=15)


def clashes(moment: datetime, taken: Iterable[datetime]) -> list[datetime]:
    """Aynı platformda bir saatten yakın planlanmış yayınlar."""
    return sorted(t for t in taken if abs(t - moment) < MIN_GAP)


def next_free(moment: datetime, taken: Iterable[datetime]) -> datetime:
    """İstenen saatten başlayıp 15 dakikalık adımlarla ilk uygun saati bulur."""
    booked = sorted(taken)
    while clashes(moment, booked):
        moment += STEP
    return moment


def is_overdue(planned: bool, publish_at: datetime | None, now: datetime) -> bool:
    """Saati geçtiği hâlde yayınlandı olarak işaretlenmemiş içerik gecikmiştir."""
    return planned and publish_at is not None and publish_at < now


def month_weeks(year: int, month: int) -> list[list[date]]:
    """Pazartesiyle başlayan tam haftalar; komşu ayların günleri de gelir."""
    return Calendar(firstweekday=0).monthdatescalendar(year, month)


def shift_month(year: int, month: int, by: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + by
    return index // 12, index % 12 + 1
