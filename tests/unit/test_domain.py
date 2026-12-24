from datetime import date, datetime, timedelta

import pytest

from app.domain.errors import PlanError
from app.domain.planning import clashes, is_overdue, month_weeks, next_free, shift_month
from app.domain.platforms import LIMITS, Platform, text_problems
from app.domain.status import TRANSITIONS, Status, ensure_transition

AT = datetime(2026, 12, 22, 20, 0)


@pytest.mark.parametrize("platform", list(Platform))
def test_text_limit_boundaries(platform):
    limit = LIMITS[platform].text
    media = "https://medya.example.com/a.mp4"
    assert text_problems(platform, "a" * limit, media) == []
    assert len(text_problems(platform, "a" * (limit + 1), media)) == 1


def test_all_problems_are_reported_together():
    assert len(text_problems(Platform.INSTAGRAM, "  ", "")) == 2
    assert text_problems(Platform.X, "Merhaba", "") == []
    assert "https" in text_problems(Platform.X, "Merhaba", "http://a.example.com")[0]


def test_clash_boundary_is_exactly_one_hour():
    assert clashes(AT, [AT + timedelta(minutes=59)])
    assert clashes(AT, [AT - timedelta(minutes=59)])
    assert not clashes(AT, [AT + timedelta(minutes=60), AT - timedelta(minutes=60)])


def test_next_free_skips_back_to_back_posts():
    taken = [AT, AT + timedelta(hours=1), AT + timedelta(hours=2)]
    assert next_free(AT, taken) == AT + timedelta(hours=3)
    assert next_free(AT, []) == AT


def test_allowed_and_forbidden_transitions():
    ensure_transition(Status.REVIEW, Status.PLANNED)
    with pytest.raises(PlanError):
        ensure_transition(Status.IDEA, Status.PLANNED)
    assert TRANSITIONS[Status.PUBLISHED] == ()
    assert set(TRANSITIONS) == set(Status)


def test_overdue_only_for_planned_and_past():
    now = AT
    assert is_overdue(True, AT - timedelta(minutes=1), now)
    assert not is_overdue(True, AT, now)
    assert not is_overdue(False, AT - timedelta(days=1), now)
    assert not is_overdue(True, None, now)


def test_month_grid_and_year_change():
    weeks = month_weeks(2027, 1)
    assert weeks[0][0] == date(2026, 12, 28) and all(len(w) == 7 for w in weeks)
    assert shift_month(2026, 12, 1) == (2027, 1)
    assert shift_month(2027, 1, -1) == (2026, 12)
