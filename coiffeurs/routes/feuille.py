"""Feuille de route : page publique à jeton (lecture seule) et PDF."""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response

from coiffeurs import feuille, pdf
from coiffeurs.auth import templates
from coiffeurs.db import get_session
from coiffeurs.models import Tournee

router = APIRouter()


def _tournee(session, token: str) -> Tournee:
    t = session.query(Tournee).filter_by(token=token).one_or_none()
    if t is None:
        raise HTTPException(404)
    return t


@router.get("/f/{token}.pdf")
def feuille_pdf(token: str, session=Depends(get_session)):
    t = _tournee(session, token)
    return Response(pdf.pdf(session, t), media_type="application/pdf", headers={
        "Content-Disposition": f'inline; filename="feuille-de-route-tournee-{t.numero}.pdf"'})


@router.get("/f/{token}")
def feuille_html(request: Request, token: str, session=Depends(get_session)):
    t = _tournee(session, token)
    return templates.TemplateResponse(request, "feuille.html", {
        "t": t, "demi_journees": feuille.construire(session, t), "f": feuille, "contacts": feuille.contacts(),
        "connecte": bool(request.session.get("ok"))})
