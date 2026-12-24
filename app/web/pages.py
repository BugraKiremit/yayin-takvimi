"""HTML sayfaları."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app.domain.errors import NotFoundError, PlanError
from app.domain.planning import month_weeks, shift_month
from app.domain.platforms import LIMITS, Platform
from app.domain.status import DELETABLE, EDITABLE, TRANSITIONS, Status
from app.security import same_secret
from app.services.planner import Draft, as_draft
from app.web.deps import Csrf, Editor, Plan, csrf_token, is_editor

router = APIRouter(default_response_class=HTMLResponse, include_in_schema=False)
templates = Jinja2Templates(directory=Path(__file__).parent.parent / "templates")
MONTHS = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()
ACTIONS = {
    Status.DRAFT: "Taslağa al",
    Status.REVIEW: "Onaya gönder",
    Status.PLANNED: "Onayla ve planla",
    Status.CANCELLED: "İptal et",
}


def render(request: Request, name: str, status: int = 200, **ctx) -> Response:
    base = {
        "editor": is_editor(request),
        "csrf": csrf_token(request),
        "flash": request.session.pop("flash", None),
        "settings": request.app.state.settings,
        "platforms": list(Platform),
        "statuses": list(Status),
    }
    return templates.TemplateResponse(request, name, base | ctx, status_code=status)


def go(request: Request, path: str, message: str = "", ok: bool = True) -> RedirectResponse:
    if message:
        request.session["flash"] = {"text": message, "ok": ok}
    return RedirectResponse(path, status_code=303)


def show_form(
    request: Request, content_id: int | None, values: Draft | None = None, error: str = ""
) -> Response:
    """Hata olursa yazılanlar kaybolmadan formu geri gösterir."""
    return render(
        request,
        "form.html",
        409 if error else 200,
        content_id=content_id,
        v=values,
        error=error,
        limits=LIMITS,
    )


def content_form(
    title: Annotated[str, Form(max_length=120)],
    platform: Annotated[Platform, Form()],
    text: Annotated[str, Form(max_length=10000)] = "",
    media_url: Annotated[str, Form(max_length=500)] = "",
    publish_at: Annotated[str, Form()] = "",
) -> Draft:
    try:
        when = datetime.fromisoformat(publish_at).replace(tzinfo=None) if publish_at else None
    except ValueError:
        raise PlanError("Yayın tarihi okunamadı.") from None
    # Tarayıcı satır sonlarını \r\n gönderir; karakter sayısı ekrandakiyle aynı kalmalı.
    return Draft(title, platform, text.replace("\r\n", "\n"), media_url, when)


ContentForm = Annotated[Draft, Depends(content_form)]


@router.head("/")
@router.get("/")
def month(
    request: Request,
    planner: Plan,
    ay: Annotated[str, Query(pattern=r"^20\d\d-(0[1-9]|1[0-2])$")] = "",
    platform: Platform | None = None,
):
    now = planner.now()
    year, number = map(int, ay.split("-")) if ay else (now.year, now.month)
    weeks = month_weeks(year, number)
    before, after = (shift_month(year, number, step) for step in (-1, 1))
    return render(
        request,
        "month.html",
        weeks=weeks,
        days=planner.between(weeks[0][0], weeks[-1][-1], platform or ""),
        month=number,
        heading=f"{MONTHS[number - 1]} {year}",
        before=f"{before[0]}-{before[1]:02d}",
        after=f"{after[0]}-{after[1]:02d}",
        current=f"{year}-{number:02d}",
        today=now.date(),
        platform=platform,
        counts=planner.counts(),
        late=[c for c in planner.planned() if planner.overdue(c)],
        overdue=planner.overdue,
    )


@router.get("/icerikler")
def listing(request: Request, planner: Plan, durum: str = "", platform: str = "", ara: str = ""):
    return render(
        request,
        "list.html",
        contents=planner.search(durum, platform, ara),
        overdue=planner.overdue,
        chosen={"durum": durum, "platform": platform, "ara": ara},
    )


@router.get("/rapor.csv")
def report(planner: Plan) -> Response:
    return Response(
        "\ufeff" + planner.report_csv(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="yayin-raporu.csv"'},
    )


@router.get("/icerik/yeni", dependencies=[Editor])
def new_form(request: Request):
    return show_form(request, None)


@router.post("/icerik/yeni", dependencies=[Editor, Csrf])
def create(request: Request, planner: Plan, draft: ContentForm):
    try:
        content = planner.add(draft)
    except PlanError as problem:
        return show_form(request, None, draft, str(problem))
    return go(request, f"/icerik/{content.id}", "İçerik eklendi.")


@router.get("/icerik/{content_id}")
def detail(request: Request, planner: Plan, content_id: int):
    content = planner.get(content_id)
    status = Status(content.status)
    return render(
        request,
        "detail.html",
        content=content,
        actions=[(t, ACTIONS[t]) for t in TRANSITIONS[status] if t in ACTIONS],
        can_publish=Status.PUBLISHED in TRANSITIONS[status],
        can_edit=status in EDITABLE,
        can_delete=status in DELETABLE,
        late=planner.overdue(content),
    )


@router.get("/icerik/{content_id}/duzenle", dependencies=[Editor])
def edit_form(request: Request, planner: Plan, content_id: int):
    return show_form(request, content_id, as_draft(planner.get(content_id)))


@router.post("/icerik/{content_id}/duzenle", dependencies=[Editor, Csrf])
def edit(request: Request, planner: Plan, content_id: int, draft: ContentForm):
    try:
        planner.update(content_id, draft)
    except NotFoundError:
        raise
    except PlanError as problem:
        return show_form(request, content_id, draft, str(problem))
    return go(request, f"/icerik/{content_id}", "Değişiklikler kaydedildi.")


@router.post("/icerik/{content_id}/durum", dependencies=[Editor, Csrf])
def move(
    request: Request,
    planner: Plan,
    content_id: int,
    hedef: Annotated[Status, Form()],
    published_url: Annotated[str, Form(max_length=500)] = "",
):
    try:
        planner.move(content_id, hedef, published_url)
    except NotFoundError:
        raise
    except PlanError as problem:
        return go(request, f"/icerik/{content_id}", str(problem), ok=False)
    return go(request, f"/icerik/{content_id}", f"Durum “{hedef}” oldu.")


@router.post("/icerik/{content_id}/sil", dependencies=[Editor, Csrf])
def remove(request: Request, planner: Plan, content_id: int):
    planner.delete(content_id)
    return go(request, "/icerikler", "İçerik silindi.")


@router.get("/giris")
def login_form(request: Request):
    return go(request, "/") if is_editor(request) else render(request, "login.html")


@router.post("/giris", dependencies=[Csrf])
def login(request: Request, password: Annotated[str, Form()]):
    throttle = request.app.state.throttle
    key = request.client.host if request.client else "-"
    if throttle.blocked(key):
        error = "Çok fazla hatalı deneme. Bir dakika sonra tekrar deneyin."
        return render(request, "login.html", 429, error=error)
    if not same_secret(password, request.app.state.settings.editor_password):
        throttle.fail(key)
        return render(request, "login.html", 401, error="Parola hatalı.")
    throttle.reset(key)
    request.session.clear()
    request.session["editor"] = True
    return go(request, "/", "Editör olarak girdiniz.")


@router.post("/cikis", dependencies=[Csrf])
def logout(request: Request):
    request.session.clear()
    return go(request, "/")
