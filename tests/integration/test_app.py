"""Uçtan uca HTTP testleri: gerçek uygulama, bellek içi SQLite."""

import csv
import io
import json
import logging

import pytest
from fastapi.testclient import TestClient

from app.observability import JsonFormatter
from app.security import LoginThrottle
from app.services.seed import seed_demo
from tests.conftest import NOW, make_app


def test_operational_endpoints(editor):
    editor.plan()
    assert editor.http.get("/healthz").json()["status"] == "ok"
    assert editor.http.get("/readyz").json() == {"status": "ready", "database": "up"}
    body = editor.http.get("/metrics").text
    assert 'yayin_contents{status="planlandı"} 1.0' in body
    assert "yayin_overdue_contents 0.0" in body
    for path in ("/", "/healthz", "/readyz"):
        assert editor.http.head(path).status_code == 200


def test_readiness_reports_database_failure():
    app = make_app()

    class Broken:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def execute(self, *_):
            raise RuntimeError("bağlantı yok")

    with TestClient(app) as client:
        app.state.session_factory = Broken
        assert client.get("/readyz").status_code == 503


def test_content_goes_from_idea_to_published(editor):
    page = editor.add()
    assert "fikir" in editor.http.get(page).text
    for target in ("taslak", "onayda", "planlandı"):
        assert f"Durum “{target}” oldu." in editor.move(page, target).text
    refused = editor.move(page, "yayınlandı", published_url="ftp://x")
    assert "https:// bağlantısını" in refused.text
    done = editor.move(page, "yayınlandı", published_url="https://x.example.com/1")
    assert "Durum “yayınlandı” oldu." in done.text
    assert "https://x.example.com/1" in done.text
    assert "yapılamaz" in editor.move(page, "taslak").text
    assert "düzenlenemez" in editor.post(f"{page}/duzenle", title="B", platform="X").text


def test_clash_is_refused_with_a_suggestion(editor):
    editor.plan(title="İlk")
    second = editor.plan(title="İkinci", publish_at="2026-12-22T20:30")
    assert "onayda" in editor.http.get(second).text
    text = editor.move(second, "planlandı").text
    assert "22.12 20:00" in text and "İlk uygun saat: 22.12.2026 21:00" in text
    other = editor.plan(title="Başka platform", platform="LinkedIn")
    assert editor.http.get("/api/contents?status=planlandı").json()[1]["id"] == int(
        other.rsplit("/", 1)[1]
    )


def test_planned_content_cannot_be_edited_into_an_invalid_state(editor):
    page = editor.plan()
    form = {"title": "Uzun", "platform": "X", "publish_at": "2026-12-22T20:00"}
    long = editor.post(f"{page}/duzenle", f"{page}/duzenle", text="a" * 281, **form)
    assert long.status_code == 409 and "sınırı 280" in long.text and "a" * 281 in long.text
    fine = editor.post(f"{page}/duzenle", f"{page}/duzenle", text="kısa", **form)
    assert "Değişiklikler kaydedildi." in fine.text


@pytest.mark.parametrize("when", ["", "2026-12-21T11:59"])
def test_missing_or_past_date_blocks_planning(editor, when):
    page = editor.plan(publish_at=when)
    assert "onayda" in editor.http.get(page).text


def test_empty_text_cannot_go_to_review(editor):
    page = editor.add(text="")
    editor.move(page, "taslak")
    assert "onaya gönderilemez" in editor.move(page, "onayda").text


def test_delete_rules(editor):
    planned = editor.plan()
    assert editor.post(f"{planned}/sil", planned).status_code == 409
    editor.move(planned, "iptal")
    assert "İçerik silindi." in editor.post(f"{planned}/sil", planned).text
    assert editor.http.get(planned).status_code == 404
    assert editor.http.get("/api/contents").json() == []


def test_blank_title_and_bad_date_are_refused(editor):
    blank = editor.post("/icerik/yeni", "/icerik/yeni", title="  ", platform="X", text="kalsın")
    assert blank.status_code == 409 and "kalsın" in blank.text
    bad = editor.post("/icerik/yeni", "/icerik/yeni", title="A", platform="X", publish_at="dün")
    assert bad.status_code == 409


def test_line_breaks_count_as_one_character(editor):
    page = editor.plan(text="a\r\n" * 140)
    assert "planlandı" in editor.http.get(page).text


def test_calendar_month_and_filters(editor):
    editor.plan(title="Fragman")
    assert "Aralık 2026" in editor.http.get("/").text
    assert "Fragman" in editor.http.get("/?ay=2026-12&platform=X").text
    assert "Fragman" not in editor.http.get("/?ay=2026-12&platform=YouTube").text
    assert "Ocak 2027" in editor.http.get("/?ay=2027-01").text
    assert editor.http.get("/?ay=2026-13").status_code == 422
    assert "Fragman" in editor.http.get("/icerikler?durum=planlandı&platform=X&ara=frag").text
    assert "uyan içerik yok" in editor.http.get("/icerikler?ara=%25").text


def test_ics_and_csv(editor):
    editor.plan(title="=Fragman")
    ics = editor.http.get("/takvim.ics")
    assert ics.headers["content-type"].startswith("text/calendar")
    assert "DTSTART:20261222T170000Z" in ics.text
    rows = list(csv.reader(io.StringIO(editor.http.get("/rapor.csv").text.lstrip("\ufeff"))))
    assert rows[1][1] == "'=Fragman" and rows[1][4] == "22.12.2026 20:00"


def test_check_api_saves_nothing(browser):
    body = {"platform": "X", "text": "Merhaba", "publish_at": "2026-12-22T20:00"}
    assert browser.http.post("/api/check", json=body).json() == {"ready": True, "problems": []}
    empty = browser.http.post("/api/check", json={"platform": "TikTok"}).json()
    assert len(empty["problems"]) == 3
    assert browser.http.post("/api/check", json={"platform": "Radyo"}).status_code == 422
    assert sum(browser.http.get("/api/stats").json().values()) == 0


def test_visitors_can_read_but_not_write(browser):
    assert browser.http.get("/icerik/yeni").url.path == "/giris"
    assert browser.post("/icerik/yeni", title="A", platform="X").url.path == "/giris"
    assert browser.http.get("/icerikler").status_code == 200


def test_login_logout_throttle_and_csrf(browser):
    assert browser.login("yanlış").status_code == 401
    assert "Editör olarak girdiniz." in browser.login().text
    assert (
        browser.http.post("/icerik/yeni", data={"title": "A", "platform": "X"}).status_code == 403
    )
    browser.post("/cikis", "/")
    assert browser.http.get("/icerik/yeni").url.path == "/giris"
    for _ in range(5):
        browser.login("yanlış")
    assert browser.login().status_code == 429


def test_throttle_window_expires():
    throttle = LoginThrottle(limit=1, window_seconds=60)
    throttle.fail("a", now=0)
    assert throttle.blocked("a", now=59) and not throttle.blocked("a", now=61)


def test_unknown_page_and_user_text_are_safe(editor):
    assert editor.http.get("/yok").status_code == 404
    page = editor.add(title="<script>alert(1)</script>")
    text = editor.http.get(page).text
    assert "<script>alert" not in text and "&lt;script&gt;" in text
    assert "frame-ancestors 'none'" in editor.http.get("/").headers["content-security-policy"]


def test_demo_data_shows_the_overdue_post():
    app = make_app(seed_demo=True)
    with TestClient(app) as client:
        with app.state.session_factory() as db:
            seed_demo(db, lambda: NOW)  # ikinci açılış veriyi çoğaltmaz
        assert "1 içeriğin yayın saati geçti" in client.get("/").text
        assert sum(client.get("/api/stats").json().values()) == 10
        assert "yayin_overdue_contents 1.0" in client.get("/metrics").text


def test_json_log_line():
    record = logging.LogRecord("yayin.http", logging.INFO, "", 0, "istek", None, None)
    record.path = "/"
    assert json.loads(JsonFormatter().format(record))["path"] == "/"
