"""Connexion par mot de passe unique."""
import secrets
from pathlib import Path

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app import config, models, texte

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
templates.env.filters["date_fr"] = texte.date_fr
templates.env.globals["pluriel"] = texte.pluriel
templates.env.globals["LIBELLES_FORME"] = models.LIBELLES_FORME
templates.env.globals["LIBELLES_SAISON"] = models.LIBELLES_SAISON
router = APIRouter()


class NonConnecte(Exception):
    pass


def require_login(request: Request) -> None:
    if not request.session.get("ok"):
        raise NonConnecte()


@router.get("/login")
def page_login(request: Request):
    return templates.TemplateResponse(request, "login.html", {"erreur": False})


@router.post("/login")
def login(request: Request, password: str = Form("")):
    attendu = config.env("APP_PASSWORD")
    if not attendu or not secrets.compare_digest(password.encode(), attendu.encode()):
        return templates.TemplateResponse(request, "login.html", {"erreur": True}, status_code=401)
    request.session["ok"] = True
    return RedirectResponse("/", status_code=303)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)
