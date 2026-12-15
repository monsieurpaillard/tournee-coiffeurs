"""Connexion par mot de passe unique."""
import secrets
from pathlib import Path

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from coiffeurs import config, models, texte

def _contexte(request: Request) -> dict:
    """`base` : préfixe sous lequel l'appli est montée (vide quand elle tourne seule)."""
    return {"base": request.scope.get("root_path", "")}


templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"), context_processors=[_contexte])
templates.env.filters["date_fr"] = texte.date_fr
templates.env.globals["pluriel"] = texte.pluriel
templates.env.globals["LIBELLES_FORME"] = models.LIBELLES_FORME
templates.env.globals["LIBELLES_SAISON"] = models.LIBELLES_SAISON
router = APIRouter()


class NonConnecte(Exception):
    pass


def acces_libre(request: Request) -> bool:
    """Accès sans mot de passe : décidé par celui qui crée l'appli (montage derrière la connexion de
    l'outil interne), ou par ACCES_LIBRE=1."""
    return bool(getattr(request.app.state, "acces_libre", False)) or config.env("ACCES_LIBRE") == "1"


def require_login(request: Request) -> None:
    if not acces_libre(request) and not request.session.get("ok"):
        raise NonConnecte()


@router.get("/login")
def page_login(request: Request):
    if acces_libre(request):
        return RedirectResponse("/", status_code=303)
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
