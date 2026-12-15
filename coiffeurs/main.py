"""Création de l'appli."""
import mimetypes
import secrets
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse, Response
from starlette.middleware.sessions import SessionMiddleware

from coiffeurs import auth, config, models, services, storage  # noqa: F401  (models : enregistre les tables)
from coiffeurs.routes import catalogue, etat, feuille, tournees

STATIC = Path(__file__).parent / "static"
_CLE_ALEATOIRE = secrets.token_urlsafe(48)


def cle_de_session() -> str:
    """SECRET_KEY si elle est définie ; sinon une clé aléatoire propre à ce processus (jamais une valeur fixe)."""
    return config.env("SECRET_KEY") or _CLE_ALEATOIRE


class PrefixeDesRedirections:
    """Quand l'appli est montée sous un préfixe, l'ajoute aux redirections internes (Location: /…)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        prefixe = scope.get("root_path", "") if scope["type"] == "http" else ""
        if not prefixe:
            return await self.app(scope, receive, send)

        async def envoyer(message):
            if message["type"] == "http.response.start":
                entetes = []
                for nom, valeur in message.get("headers", []):
                    if nom.lower() == b"location" and valeur.startswith(b"/") and not valeur.startswith(b"//") \
                            and not valeur.startswith(prefixe.encode() + b"/"):
                        valeur = prefixe.encode() + valeur
                    entetes.append((nom, valeur))
                message = {**message, "headers": entetes}
            await send(message)

        await self.app(scope, receive, envoyer)


def create_app(acces_libre: bool = False) -> FastAPI:
    app = FastAPI(title="Tournée coiffeurs", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.acces_libre = acces_libre
    app.add_middleware(PrefixeDesRedirections)
    app.add_middleware(
        SessionMiddleware,
        secret_key=cle_de_session(),
        max_age=60 * 60 * 24 * 90,
        same_site="lax",
        session_cookie="tc_session",
    )

    @app.get("/static/{chemin:path}")
    def statique(chemin: str):
        # Lecture directe (fichiers petits) : pas de réponse fichier asynchrone, pour rester sûr une fois
        # l'appli montée dans une appli WSGI.
        fichier = (STATIC / chemin).resolve()
        if STATIC.resolve() not in fichier.parents or not fichier.is_file():
            raise HTTPException(404)
        genre = mimetypes.guess_type(fichier.name)[0] or "application/octet-stream"
        return Response(fichier.read_bytes(), media_type=genre, headers={"Cache-Control": "public, max-age=3600"})

    @app.exception_handler(auth.NonConnecte)
    def _vers_login(request, exc):
        return RedirectResponse("/login", status_code=303)

    @app.exception_handler(services.TourneeCloturee)
    def _cloturee(request, exc):
        return auth.templates.TemplateResponse(
            request, "message.html", {"titre": "Tournée clôturée", "texte": str(exc), "onglet": "tournees"},
            status_code=409)

    @app.get("/photos/{nom}")
    def photo(nom: str):
        fichier = storage.DOSSIER_LOCAL / nom
        if "/" in nom or nom.startswith(".") or not fichier.is_file():
            raise HTTPException(404)
        return Response(fichier.read_bytes(), media_type="image/jpeg",
                        headers={"Cache-Control": "public, max-age=86400"})

    app.include_router(auth.router)
    app.include_router(etat.router)
    app.include_router(tournees.router)
    app.include_router(feuille.router)
    app.include_router(catalogue.router)
    return app
