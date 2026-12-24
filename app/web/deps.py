"""İstek başına bağımlılıklar: veritabanı oturumu, editör girişi, CSRF."""

from __future__ import annotations

import secrets
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Form, HTTPException, Request
from sqlalchemy.orm import Session

from app.security import same_secret
from app.services.planner import Planner


class LoginRequired(Exception):
    pass


def get_db(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as session:
        yield session


Db = Annotated[Session, Depends(get_db)]


def get_planner(request: Request, db: Db) -> Planner:
    return Planner(db, request.app.state.now)


Plan = Annotated[Planner, Depends(get_planner)]


def is_editor(request: Request) -> bool:
    return request.session.get("editor") is True


def require_editor(request: Request) -> None:
    if not is_editor(request):
        raise LoginRequired


def csrf_token(request: Request) -> str:
    return request.session.setdefault("csrf", secrets.token_urlsafe(24))


def check_csrf(request: Request, csrf: Annotated[str, Form()] = "") -> None:
    expected = request.session.get("csrf", "")
    if not expected or not same_secret(csrf, expected):
        raise HTTPException(403, "Form süresi doldu, sayfayı yenileyip tekrar deneyin.")


Csrf = Depends(check_csrf)
Editor = Depends(require_editor)
