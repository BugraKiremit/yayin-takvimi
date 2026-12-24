import re
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

NOW = datetime(2026, 12, 21, 12, 0)
PASSWORD = "test-parola"


def make_app(**over):
    base = {
        "env": "test",
        "database_url": "sqlite://",
        "secret_key": "test",
        "editor_password": PASSWORD,
        "seed_demo": False,
    }
    return create_app(Settings(**(base | over)), now=lambda: NOW)


class Browser:
    """Formdaki CSRF anahtarını taşıyan ince test istemcisi."""

    def __init__(self, client: TestClient):
        self.http = client

    def post(self, path: str, page: str = "/giris", **data):
        found = re.search(r'name="csrf" value="([^"]+)"', self.http.get(page).text)
        return self.http.post(path, data={"csrf": found.group(1), **data})

    def login(self, password: str = PASSWORD):
        return self.post("/giris", password=password)

    def add(self, **over) -> str:
        """İçerik ekler, sayfasının adresini döndürür."""
        form = {
            "title": "Fragman",
            "platform": "X",
            "text": "Kıyı çok yakında.",
            "publish_at": "2026-12-22T20:00",
        }
        reply = self.post("/icerik/yeni", "/icerik/yeni", **(form | over))
        assert reply.status_code == 200, reply.text
        return reply.url.path

    def move(self, page: str, target: str, **data):
        return self.post(f"{page}/durum", page, hedef=target, **data)

    def plan(self, **over) -> str:
        page = self.add(**over)
        for target in ("taslak", "onayda", "planlandı"):
            self.move(page, target)
        return page


@pytest.fixture
def browser():
    with TestClient(make_app()) as client:
        yield Browser(client)


@pytest.fixture
def editor(browser):
    browser.login()
    return browser
