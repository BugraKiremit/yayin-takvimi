"""Uygulamadaki bütün saatler Türkiye saatidir ve saat dilimi bilgisi olmadan saklanır."""

from datetime import datetime, timedelta, timezone

TURKEY = timezone(timedelta(hours=3))


def turkey_now() -> datetime:
    return datetime.now(TURKEY).replace(tzinfo=None)
