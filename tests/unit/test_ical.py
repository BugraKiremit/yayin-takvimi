from datetime import UTC, datetime

from app.domain.ical import CalendarEvent, build_calendar

STAMP = datetime(2026, 12, 21, 18, 0, tzinfo=UTC)


def event(**changes) -> CalendarEvent:
    base = dict(
        uid="1@takvim",
        title="Kıyı",
        description="Metin",
        starts_at=datetime(2027, 5, 7, 12, 0),
        ends_at=datetime(2027, 5, 7, 12, 20),
    )
    return CalendarEvent(**(base | changes))


def test_turkey_time_is_written_as_utc():
    text = build_calendar("Takvim", [event()], STAMP)
    assert "DTSTART:20270507T090000Z" in text and "DTEND:20270507T092000Z" in text


def test_special_characters_cannot_break_the_file():
    text = build_calendar("Takvim", [event(title="A; B, C\\D\r\nEND:VEVENT")], STAMP)
    assert "SUMMARY:A\\; B\\, C\\\\D\\nEND:VEVENT\r\n" in text
    assert text.count("\r\nEND:VEVENT\r\n") == 1


def test_long_lines_are_folded_without_breaking_letters():
    title = "Şiğ" * 60
    text = build_calendar("Takvim", [event(title=title)], STAMP)
    assert all(len(line.encode()) <= 75 for line in text.split("\r\n"))
    assert title in text.replace("\r\n ", "")


def test_empty_plan_is_still_a_valid_calendar():
    text = build_calendar("Takvim", [], STAMP)
    assert text.startswith("BEGIN:VCALENDAR\r\n") and text.endswith("END:VCALENDAR\r\n")
