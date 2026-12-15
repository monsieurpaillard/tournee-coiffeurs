"""Montage de l'appli dans une appli Flask hôte (l'outil interne Maison Amarante).

    from coiffeurs import montage
    montage.monter(app, dossier="/data/coiffeurs", autorise=lambda environ: ...)

L'appli répond alors sous /coiffeurs, derrière la connexion de l'hôte. Ses données (base SQLite et
photos) vivent dans `dossier`. Rien n'est initialisé avant la première requête sous le préfixe.
"""
from __future__ import annotations

import fcntl
import logging
import threading
from pathlib import Path

journal = logging.getLogger("coiffeurs")
PUBLICS = ("/f/", "/static/", "/photos/")     # feuille du livreur, styles, photos
PHOTOS_DE_DEPART = Path(__file__).parent / "seed" / "photos"


def _preparer(dossier: Path) -> None:
    """Crée la base et la charge si elle est vide. Sûr avec plusieurs processus (verrou fichier)."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from coiffeurs import db, models, storage  # noqa: F401
    from coiffeurs.seed.seed import charger

    dossier.mkdir(parents=True, exist_ok=True)
    storage.DOSSIER_LOCAL = dossier / "photos"
    moteur = create_engine(f"sqlite:///{dossier / 'coiffeurs.db'}",
                           connect_args={"check_same_thread": False, "timeout": 30})
    db.configure(moteur)
    with open(dossier / ".verrou", "w") as verrou:
        fcntl.flock(verrou, fcntl.LOCK_EX)
        try:
            db.Base.metadata.create_all(moteur)
            session = sessionmaker(bind=moteur, expire_on_commit=False)()
            try:
                charger(session, PHOTOS_DE_DEPART)
            finally:
                session.close()
        finally:
            fcntl.flock(verrou, fcntl.LOCK_UN)


def monter(hote, dossier, autorise, prefixe: str = "/coiffeurs", connexion: str = "/login") -> None:
    """Branche l'appli sous `prefixe` dans l'appli Flask `hote`.

    autorise(environ) -> bool : vrai si la requête est connectée côté hôte.
    """
    from a2wsgi import ASGIMiddleware
    from werkzeug.middleware.dispatcher import DispatcherMiddleware

    from coiffeurs.main import create_app

    dossier = Path(dossier)
    appli = ASGIMiddleware(create_app(acces_libre=True))
    etat = {"pret": False, "erreur": None}
    verrou = threading.Lock()

    def garde(environ, start_response):
        chemin = environ.get("PATH_INFO", "") or "/"
        if not chemin.startswith(PUBLICS) and not autorise(environ):
            suite = prefixe + chemin
            start_response("302 Found", [("Location", f"{connexion}?next={suite}"), ("Content-Length", "0")])
            return [b""]
        if not etat["pret"]:
            with verrou:
                if not etat["pret"]:
                    try:
                        _preparer(dossier)
                        etat["pret"], etat["erreur"] = True, None
                    except Exception as e:                      # l'hôte ne doit jamais tomber à cause de nous
                        journal.exception("Tournée coiffeurs : préparation impossible")
                        etat["erreur"] = str(e)
        if not etat["pret"]:
            corps = "La tournée coiffeurs est momentanément indisponible.".encode()
            start_response("503 Service Unavailable", [("Content-Type", "text/plain; charset=utf-8"),
                                                        ("Content-Length", str(len(corps)))])
            return [corps]
        return appli(environ, start_response)

    hote.wsgi_app = DispatcherMiddleware(hote.wsgi_app, {prefixe: garde})
