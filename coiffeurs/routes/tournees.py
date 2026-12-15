"""Préparer une tournée et la valider arrêt par arrêt."""
import datetime as dt

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse

from coiffeurs import services, texte
from coiffeurs.auth import require_login, templates
from coiffeurs.db import get_session
from coiffeurs.models import Arret, Lieu, Mouvement, Tournee

router = APIRouter(dependencies=[Depends(require_login)])


def _tournee(session, tournee_id: int) -> Tournee:
    t = session.get(Tournee, tournee_id)
    if t is None:
        raise HTTPException(404)
    return t


def _mouvement(session, mouvement_id: int) -> Mouvement:
    m = session.get(Mouvement, mouvement_id)
    if m is None:
        raise HTTPException(404)
    return m


def _liste(request, session, erreur=None, status_code=200):
    tournees = session.query(Tournee).order_by(Tournee.numero.desc()).all()
    return templates.TemplateResponse(request, "tournees.html", {
        "tournees": tournees, "ouverte": services.tournee_ouverte(session), "erreur": erreur,
        "aujourdhui": dt.date.today().isoformat(), "onglet": "tournees"}, status_code=status_code)


@router.get("/tournees")
def liste(request: Request, session=Depends(get_session)):
    return _liste(request, session)


@router.post("/tournees")
def creer(request: Request, date: str = Form(...), session=Depends(get_session)):
    try:
        jour = dt.date.fromisoformat(date)
    except ValueError:
        return _liste(request, session, "Date invalide.", 400)
    try:
        t = services.creer_tournee(session, jour)
    except services.TourneeOuverte:
        ouverte = services.tournee_ouverte(session)
        return _liste(request, session,
                      f"La tournée {ouverte.numero} n'est pas encore clôturée. Clôture-la avant d'en préparer une autre.",
                      409)
    return RedirectResponse(f"/tournees/{t.id}/swipe", status_code=303)


@router.get("/tournees/{tournee_id}")
def detail(request: Request, tournee_id: int, session=Depends(get_session)):
    t = _tournee(session, tournee_id)
    presents = {a.lieu_id for a in t.arrets}
    autres = [l for l in session.query(Lieu).filter_by(actif=True).order_by(Lieu.ordre) if l.id not in presents]
    return templates.TemplateResponse(request, "tournee.html", {"t": t, "autres": autres, "onglet": "tournees"})


def _carte(request, session, t: Tournee, m: Mouvement, alerte=None, numero=None, status_code=200):
    lieux_par_ordre = {a.ordre: a.lieu.nom for a in t.arrets}
    restants = sum(1 for a in t.arrets for x in a.mouvements if x.statut == "propose")
    return templates.TemplateResponse(request, "swipe.html", {
        "t": t, "m": m, "arret": m.arret, "total": len(t.arrets), "restants": restants,
        "origine_lieu": lieux_par_ordre.get(m.origine_arret_ordre), "alerte": alerte, "numero": numero,
        "onglet": "tournees"}, status_code=status_code)


@router.get("/tournees/{tournee_id}/swipe")
def swipe(request: Request, tournee_id: int, m: int | None = None, session=Depends(get_session)):
    t = _tournee(session, tournee_id)
    if t.statut == "cloturee":
        return RedirectResponse(f"/f/{t.token}", status_code=303)
    mouvements = [x for a in t.arrets for x in a.mouvements]
    courant = next((x for x in mouvements if x.id == m), None) if m else None
    if courant is None:
        courant = next((x for x in mouvements if x.statut == "propose"), None)
    if courant is None:
        return RedirectResponse(f"/f/{t.token}", status_code=303)
    return _carte(request, session, t, courant)


def _suite(m: Mouvement):
    return RedirectResponse(f"/tournees/{m.arret.tournee_id}/swipe", status_code=303)


@router.post("/mouvements/{mouvement_id}/valider")
def valider(mouvement_id: int, session=Depends(get_session)):
    m = _mouvement(session, mouvement_id)
    services.valider(session, m.id)
    return _suite(m)


@router.post("/mouvements/{mouvement_id}/refuser")
def refuser(mouvement_id: int, motif: str = Form(""), session=Depends(get_session)):
    m = _mouvement(session, mouvement_id)
    if motif not in services.MOTIFS:
        raise HTTPException(400, "Motif inconnu.")
    services.refuser(session, m.id, motif)
    return RedirectResponse(f"/tournees/{m.arret.tournee_id}/swipe?m={m.id}", status_code=303)


@router.post("/mouvements/{mouvement_id}/rouvrir")
def rouvrir(mouvement_id: int, session=Depends(get_session)):
    m = _mouvement(session, mouvement_id)
    services.rouvrir(session, m.id)
    return RedirectResponse(f"/tournees/{m.arret.tournee_id}/swipe?m={m.id}", status_code=303)


@router.post("/mouvements/{mouvement_id}/choisir")
def choisir(request: Request, mouvement_id: int, numero: str = Form(""), confirmer: str = Form(""),
            session=Depends(get_session)):
    m = _mouvement(session, mouvement_id)
    t = m.arret.tournee
    numero = numero.strip()
    if not numero.isdigit():
        return _carte(request, session, t, m, {"type": "inconnu", "texte": "Tape un numéro de bouquet."}, None, 400)
    n = int(numero)
    choix = services.choisir(session, m.id, n, confirmer=bool(confirmer))
    if choix.ok:
        return _suite(m)
    if choix.alerte == "inconnu":
        alerte = {"type": "inconnu", "texte": f"Le bouquet {n} n'existe pas dans le catalogue."}
    elif choix.alerte == "pas_a_bord":
        b = services.bouquet_par_numero(session, n)
        ou = b.emplacement.lieu.nom if b.emplacement else "un autre client"
        alerte = {"type": "pas_a_bord", "texte": f"Le bouquet {n} est encore chez {ou}, qui n'est pas servi avant "
                  "cet arrêt : il ne peut pas être sur le vélo ici."}
    else:
        alerte = {"type": "deja_eu", "texte": f"{m.arret.lieu.nom} a déjà eu le bouquet {n} le "
                  f"{texte.date_fr(choix.depuis, jour=False)}."}
    return _carte(request, session, t, m, alerte, n)


@router.post("/arrets/{arret_id}/retirer")
def retirer(arret_id: int, session=Depends(get_session)):
    a = session.get(Arret, arret_id)
    if a is None:
        raise HTTPException(404)
    tournee_id = a.tournee_id
    services.retirer_arret(session, arret_id)
    return RedirectResponse(f"/tournees/{tournee_id}", status_code=303)


@router.post("/arrets/{arret_id}/deplacer")
def deplacer(arret_id: int, sens: int = Form(...), session=Depends(get_session)):
    a = session.get(Arret, arret_id)
    if a is None:
        raise HTTPException(404)
    services.deplacer_arret(session, arret_id, sens)
    return RedirectResponse(f"/tournees/{a.tournee_id}#a{arret_id}", status_code=303)


@router.post("/tournees/{tournee_id}/arrets")
def ajouter(tournee_id: int, lieu_id: int = Form(...), session=Depends(get_session)):
    t = _tournee(session, tournee_id)
    services.ajouter_arret(session, t, lieu_id)
    return RedirectResponse(f"/tournees/{tournee_id}", status_code=303)


def _page_cloture(request, t, erreur=None, saisie=None, status_code=200):
    return templates.TemplateResponse(request, "cloture.html", {
        "t": t, "erreur": erreur, "saisie": saisie or {}, "onglet": "tournees"}, status_code=status_code)


@router.get("/tournees/{tournee_id}/cloture")
def page_cloture(request: Request, tournee_id: int, session=Depends(get_session)):
    t = _tournee(session, tournee_id)
    if t.statut == "cloturee":
        return RedirectResponse("/tournees", status_code=303)
    return _page_cloture(request, t)


@router.post("/tournees/{tournee_id}/cloture")
async def cloturer(request: Request, tournee_id: int, session=Depends(get_session)):
    t = _tournee(session, tournee_id)
    saisie = {k: str(v).strip() for k, v in (await request.form()).items()}
    corrections: dict[int, dict] = {}
    erreur = None
    for a in t.arrets:
        for m in a.mouvements:
            c = {}
            if saisie.get(f"pasfait_{m.id}"):
                c = {"pose": None, "repris": None}
            else:
                for champ in ("pose", "repris"):
                    valeur = saisie.get(f"{champ}_{m.id}", "")
                    if valeur and not valeur.isdigit():
                        erreur = f"« {valeur} » n'est pas un numéro de bouquet."
                    elif valeur:
                        c[champ] = int(valeur)
            if c:
                corrections[m.id] = c
    if erreur is None:
        try:
            services.cloturer(session, t, corrections)
        except ValueError as e:
            session.rollback()
            erreur = str(e)
    if erreur:
        return _page_cloture(request, t, erreur, saisie, 400)
    return RedirectResponse("/tournees", status_code=303)
