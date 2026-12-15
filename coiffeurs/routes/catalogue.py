"""Catalogue des bouquets : consulter, ajouter, étiqueter, retirer."""
import io

from fastapi import APIRouter, Depends, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse
from PIL import Image

from coiffeurs import services, storage
from coiffeurs.auth import require_login, templates
from coiffeurs.db import get_session
from coiffeurs.models import COULEURS, FORMES, SAISONS, Bouquet

router = APIRouter(dependencies=[Depends(require_login)])
TAILLE_MAX = 15 * 1024 * 1024


class Refus(Exception):
    pass


def _page(request, session, erreur=None, status_code=200):
    bouquets = session.query(Bouquet).filter(Bouquet.statut != "retire").all()
    bouquets.sort(key=lambda b: (b.numero is None, b.numero or 0, b.id))
    return templates.TemplateResponse(request, "catalogue.html", {
        "bouquets": bouquets, "erreur": erreur, "COULEURS": COULEURS, "FORMES": FORMES, "SAISONS": SAISONS,
        "onglet": "catalogue"}, status_code=status_code)


def _etiquettes(couleurs, forme, saison):
    if any(c not in COULEURS for c in couleurs):
        raise Refus("Couleur inconnue.")
    if forme and forme not in FORMES:
        raise Refus("Forme inconnue.")
    if saison not in SAISONS:
        raise Refus("Saison inconnue.")
    return list(couleurs), (forme or None), saison


async def _photo(photo: UploadFile | None, nom: str) -> str | None:
    if photo is None or not photo.filename:
        return None
    brut = await photo.read(TAILLE_MAX + 1)
    if len(brut) > TAILLE_MAX:
        raise Refus("La photo est trop lourde (15 Mo au plus).")
    try:
        image = Image.open(io.BytesIO(brut))
        image.load()
        image = image.convert("RGB")
    except Exception:
        raise Refus("Ce fichier n'est pas une image lisible.")
    image.thumbnail((1000, 1000))
    sortie = io.BytesIO()
    image.save(sortie, "JPEG", quality=85)
    return storage.enregistrer(nom, sortie.getvalue())


def _numero(texte: str, session, sauf_id=None) -> int:
    texte = texte.strip()
    if not texte.isdigit() or int(texte) < 1:
        raise Refus("Le numéro doit être un nombre.")
    n = int(texte)
    existant = session.query(Bouquet).filter(Bouquet.numero == n).one_or_none()
    if existant is not None and existant.id != sauf_id:
        raise Refus(f"Le bouquet {n} existe déjà.")
    return n


def _replanifier_si_besoin(session):
    ouverte = services.tournee_ouverte(session)
    if ouverte is not None and ouverte.statut == "brouillon":
        services.replanifier(session, ouverte)


@router.get("/catalogue")
def catalogue(request: Request, session=Depends(get_session)):
    return _page(request, session)


@router.post("/catalogue")
async def ajouter(request: Request, numero: str = Form(""), couleurs: list[str] = Form([]), forme: str = Form(""),
                  saison: str = Form("toutes"), photo: UploadFile | None = None, session=Depends(get_session)):
    try:
        n = _numero(numero, session)
        couleurs, forme, saison = _etiquettes(couleurs, forme, saison)
        adresse = await _photo(photo, f"bouquet-{n:02d}.jpg")
    except Refus as e:
        return _page(request, session, str(e), 400)
    session.add(Bouquet(numero=n, nom=f"Bouquet {n}", photo=adresse or "", couleurs=couleurs, forme=forme,
                        saison=saison, statut="atelier"))
    session.commit()
    _replanifier_si_besoin(session)
    return RedirectResponse("/catalogue", status_code=303)


@router.post("/catalogue/{bouquet_id}")
async def modifier(request: Request, bouquet_id: int, retirer: str = Form(""), numero: str = Form(""),
                   couleurs: list[str] = Form([]), forme: str = Form(""), saison: str = Form("toutes"),
                   photo: UploadFile | None = None, session=Depends(get_session)):
    b = session.get(Bouquet, bouquet_id)
    if b is None:
        raise HTTPException(404)
    if retirer:
        b.statut, b.emplacement = "retire", None
    else:
        try:
            if numero.strip():
                b.numero = _numero(numero, session, sauf_id=b.id)
                b.nom = f"Bouquet {b.numero}"
            b.couleurs, b.forme, b.saison = _etiquettes(couleurs, forme, saison)
            nom = f"bouquet-{b.numero:02d}.jpg" if b.numero is not None else f"bouquet-id{b.id}.jpg"
            adresse = await _photo(photo, nom)
            if adresse:
                b.photo = adresse
        except Refus as e:
            session.rollback()
            return _page(request, session, str(e), 400)
    session.commit()
    _replanifier_si_besoin(session)
    return RedirectResponse(f"/catalogue#b{bouquet_id}", status_code=303)
