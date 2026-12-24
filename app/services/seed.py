"""Kurmaca demo verisi: “Kıyı” adlı bir kısa filmin tanıtım planı."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.platforms import Platform as P
from app.domain.status import Status as S
from app.models import Content, StatusChange

PATH = (S.IDEA, S.DRAFT, S.REVIEW, S.PLANNED, S.PUBLISHED)
# başlık, platform, durum, bugünden kaç gün sonra, saat, metin
ROWS = [
    ("Afiş paylaşımı", P.INSTAGRAM, S.PUBLISHED, -6, 19, "Kıyı’nın afişi hazır. İlk sen gör."),
    ("Fragman", P.YOUTUBE, S.PUBLISHED, -4, 20, "Kıyı, resmî fragman. Yönetmen: Ada Yıldız."),
    ("Set fotoğrafları", P.INSTAGRAM, S.PLANNED, -1, 18, "Üç gün, bir sahil, on iki kişi."),
    ("Gala duyurusu", P.X, S.PLANNED, 1, 12, "Kıyı ilk kez perdede. Biletler açıldı."),
    ("Gala duyurusu", P.INSTAGRAM, S.PLANNED, 1, 13, "Kıyı ilk kez perdede. Yerini ayır."),
    ("Kamera arkası", P.TIKTOK, S.PLANNED, 3, 19, "Dalga sesini nasıl kaydettik?"),
    ("Yönetmen söyleşisi", P.YOUTUBE, S.REVIEW, 5, 20, "Ada Yıldız ile Kıyı üzerine."),
    ("Yapım süreci yazısı", P.LINKEDIN, S.DRAFT, 7, 10, "Kısa filmde bütçe planlamak."),
    ("Müzik kesiti", P.TIKTOK, S.DRAFT, None, 0, "Jenerik müziğinden on beş saniye."),
    ("Seyirci yorumları", P.X, S.IDEA, None, 0, ""),
]


def seed_demo(db: Session, now) -> None:
    if db.scalar(select(Content.id).limit(1)):
        return
    today = now().replace(hour=0, minute=0, second=0, microsecond=0)
    for title, platform, status, offset, hour, text in ROWS:
        when = None if offset is None else today + timedelta(days=offset, hours=hour)
        content = Content(
            title=title,
            platform=platform,
            text=text,
            status=status,
            publish_at=when,
            media_url="https://medya.example.com/kiyi.mp4" if text else "",
            published_url="https://example.com/kiyi" if status == S.PUBLISHED else "",
            created_at=now(),
        )
        steps = PATH[: PATH.index(status) + 1]
        for old, new in zip(("", *steps), steps, strict=False):
            content.history.append(StatusChange(at=now(), old=old, new=new))
        db.add(content)
    db.commit()
