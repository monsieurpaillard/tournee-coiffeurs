"""État des lieux : quel bouquet est chez quel salon."""
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from coiffeurs import services
from coiffeurs.auth import require_login, templates
from coiffeurs.db import get_session
from coiffeurs.models import Lieu

router = APIRouter(dependencies=[Depends(require_login)])


def _page(request, session, erreur=None, status_code=200):
    lieux = session.query(Lieu).filter_by(actif=True).order_by(Lieu.ordre).all()
    return templates.TemplateResponse(
        request, "etat.html", {"lieux": lieux, "erreur": erreur, "onglet": "etat"}, status_code=status_code
    )


@router.get("/")
def etat(request: Request, session=Depends(get_session)):
    return _page(request, session)


@router.post("/etat/{emplacement_id}")
def corriger(request: Request, emplacement_id: int, numero: str = Form(""), vider: str = Form(""),
             confirmer: str = Form(""), session=Depends(get_session)):
    numero = numero.strip()
    retour = RedirectResponse(f"/#e{emplacement_id}", status_code=303)
    if confirmer:
        services.confirmer(session, emplacement_id)
        return retour
    if vider:
        services.placer(session, emplacement_id, None)
        return retour
    if not numero:
        return retour                      # « Corriger » sans numéro : on ne touche à rien
    if numero and not numero.isdigit():
        return _page(request, session, f"« {numero} » n'est pas un numéro de bouquet.", 400)
    try:
        services.placer(session, emplacement_id, int(numero))
    except services.NumeroInconnu:
        return _page(request, session, f"Le bouquet {numero} n'existe pas dans le catalogue.", 400)
    return retour
