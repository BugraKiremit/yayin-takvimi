"""Platformlar ve metin sınırları."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Platform(StrEnum):
    INSTAGRAM = "Instagram"
    YOUTUBE = "YouTube"
    TIKTOK = "TikTok"
    X = "X"
    LINKEDIN = "LinkedIn"


@dataclass(frozen=True)
class Limits:
    text: int
    needs_media: bool


LIMITS = {
    Platform.INSTAGRAM: Limits(text=2200, needs_media=True),
    Platform.YOUTUBE: Limits(text=5000, needs_media=True),
    Platform.TIKTOK: Limits(text=4000, needs_media=True),
    Platform.X: Limits(text=280, needs_media=False),
    Platform.LINKEDIN: Limits(text=3000, needs_media=False),
}


def text_problems(platform: Platform, text: str, media_url: str) -> list[str]:
    """Metnin platforma uymayan yönlerini, hepsini birden, döndürür."""
    limits = LIMITS[platform]
    problems = []
    if not text.strip():
        problems.append("Metin boş.")
    if len(text) > limits.text:
        problems.append(f"Metin {len(text)} karakter, {platform} sınırı {limits.text}.")
    if limits.needs_media and not media_url:
        problems.append(f"{platform} içeriği için görsel ya da video bağlantısı gerekli.")
    if media_url and not media_url.startswith("https://"):
        problems.append("Medya bağlantısı https:// ile başlamalı.")
    return problems
