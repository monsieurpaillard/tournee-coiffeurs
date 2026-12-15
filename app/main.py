"""Création de l'appli."""
import secrets
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app import auth, config, models, services  # noqa: F401  (models : enregistre les tables)
from app.routes import catalogue, etat, feuille, tournees

STATIC = Path(__file__).parent / "static"
_CLE_ALEATOIRE = secrets.token_urlsafe(48)


def cle_de_session() -> str:
    """SECRET_KEY si elle est définie ; sinon une clé aléatoire propre à ce processus (jamais une valeur fixe)."""
    return config.env("SECRET_KEY") or _CLE_ALEATOIRE


def create_app() -> FastAPI:
    app = FastAPI(title="Tournée coiffeurs", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(
        SessionMiddleware,
        secret_key=cle_de_session(),
        max_age=60 * 60 * 24 * 90,
        same_site="lax",
    )
    app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")

    @app.exception_handler(auth.NonConnecte)
    def _vers_login(request, exc):
        return RedirectResponse("/login", status_code=303)

    @app.exception_handler(services.TourneeCloturee)
    def _cloturee(request, exc):
        return auth.templates.TemplateResponse(
            request, "message.html", {"titre": "Tournée clôturée", "texte": str(exc), "onglet": "tournees"},
            status_code=409)

    app.include_router(auth.router)
    app.include_router(etat.router)
    app.include_router(tournees.router)
    app.include_router(feuille.router)
    app.include_router(catalogue.router)
    return app
