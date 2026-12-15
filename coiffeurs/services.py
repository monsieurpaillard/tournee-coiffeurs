"""Opérations métier sur l'état des lieux et les tournées."""
from __future__ import annotations

from coiffeurs.models import Bouquet, Emplacement


class NumeroInconnu(Exception):
    pass


def bouquet_par_numero(session, numero: int) -> Bouquet | None:
    return session.query(Bouquet).filter(Bouquet.numero == numero, Bouquet.statut != "retire").one_or_none()


def placer(session, emplacement_id: int, numero: int | None) -> None:
    """Corrige l'état des lieux : ce bouquet (ou aucun) est à cet emplacement."""
    emplacement = session.get(Emplacement, emplacement_id)
    nouveau = None
    if numero is not None:
        nouveau = bouquet_par_numero(session, numero)
        if nouveau is None:
            raise NumeroInconnu(numero)
    for b in list(emplacement.bouquets):
        if b is not nouveau:
            b.statut, b.emplacement, b.a_confirmer = "atelier", None, False
    if nouveau is not None:
        nouveau.statut, nouveau.emplacement, nouveau.a_confirmer = "en_place", emplacement, False
    session.commit()
    _reporter_sur_la_tournee_ouverte(session, emplacement, nouveau)


def confirmer(session, emplacement_id: int) -> None:
    """Le bouquet affiché à cet emplacement est bien le bon : on retire « à confirmer »."""
    emplacement = session.get(Emplacement, emplacement_id)
    for b in emplacement.bouquets:
        b.a_confirmer = False
    session.commit()


def _reporter_sur_la_tournee_ouverte(session, emplacement, bouquet) -> None:
    """La tournée en préparation doit reprendre ce qui est réellement en place."""
    tournee = tournee_ouverte(session)
    if tournee is None:
        return
    touche = False
    for a in tournee.arrets:
        for m in a.mouvements:
            if m.emplacement_id == emplacement.id and m.statut != "realise":
                m.bouquet_repris = bouquet
                touche = True
            elif bouquet is not None and m.bouquet_repris_id == bouquet.id:
                m.bouquet_repris = None                 # il a quitté cet autre emplacement
                touche = True
    if touche:
        replanifier(session, tournee)


# ---------------------------------------------------------------- tournées

import secrets
from dataclasses import asdict, dataclass
from datetime import date

from sqlalchemy import func

from coiffeurs import planner
from coiffeurs.models import Arret, Exclusion, Lieu, Mouvement, Tournee

MOTIFS = ("pas_en_stock", "nexiste_plus", "ne_convient_pas")


class TourneeOuverte(Exception):
    """Une tournée non clôturée existe déjà."""


@dataclass
class Choix:
    ok: bool
    alerte: str | None = None       # inconnu | pas_a_bord | deja_eu
    depuis: date | None = None


def tournee_ouverte(session) -> Tournee | None:
    return session.query(Tournee).filter(Tournee.statut != "cloturee").order_by(Tournee.numero.desc()).first()


def _mouvements(tournee) -> list[Mouvement]:
    return [m for a in tournee.arrets for m in a.mouvements]


def _historique(session, tournee):
    """(lieu, bouquet) -> dernière pose ; bouquet -> dernier mouvement. Tournées clôturées et bouquets en place."""
    derniere_pose: dict[tuple[int, int], date] = {}
    dernier_mouvement: dict[int, date] = {}
    lignes = (
        session.query(Arret.lieu_id, Mouvement.bouquet_pose_id, func.max(Tournee.date))
        .join(Arret, Mouvement.arret_id == Arret.id).join(Tournee, Arret.tournee_id == Tournee.id)
        .filter(Tournee.statut == "cloturee", Mouvement.statut == "realise", Mouvement.bouquet_pose_id.isnot(None))
        .group_by(Arret.lieu_id, Mouvement.bouquet_pose_id).all()
    )
    for lieu_id, bouquet_id, jour in lignes:
        derniere_pose[(lieu_id, bouquet_id)] = jour
        if jour > dernier_mouvement.get(bouquet_id, date.min):
            dernier_mouvement[bouquet_id] = jour
    derniere = session.query(func.max(Tournee.date)).filter(Tournee.statut == "cloturee").scalar() or tournee.date
    for b in session.query(Bouquet).filter(Bouquet.statut == "en_place"):
        if b.emplacement is not None:
            cle = (b.emplacement.lieu_id, b.id)
            derniere_pose[cle] = max(derniere_pose.get(cle, date.min), derniere)
    return derniere_pose, dernier_mouvement


def construire_contexte(session, tournee) -> planner.Contexte:
    bouquets = {
        b.id: planner.BouquetInfo(b.id, frozenset(b.couleurs or ()), b.forme, b.saison)
        for b in session.query(Bouquet).filter(Bouquet.statut != "retire")
    }
    atelier = {b.id for b in session.query(Bouquet).filter(Bouquet.statut == "atelier")}
    repris_a: dict[int, int] = {}
    for a in tournee.arrets:
        for m in a.mouvements:
            if m.bouquet_repris_id:
                repris_a[m.bouquet_repris_id] = a.ordre

    slots = []
    for a in tournee.arrets:
        lieu = a.lieu
        for m in a.mouvements:
            verrou, sans_pose, en_place = None, False, m.bouquet_repris_id
            if m.statut == "valide":
                pose = m.bouquet_pose_id
                if pose is None:
                    sans_pose = True
                elif pose == m.bouquet_repris_id:
                    sans_pose, en_place = True, None           # on laisse le bouquet en place
                elif pose in bouquets and (pose in atelier or repris_a.get(pose, 10**9) < a.ordre):
                    verrou = pose
                else:
                    m.statut = "propose"                        # verrou devenu intenable
            slots.append(planner.Slot(
                ordre=a.ordre, emplacement_id=m.emplacement_id, lieu_id=a.lieu_id, demi_journee=a.demi_journee,
                en_place=en_place if en_place in bouquets else None,
                aime=frozenset(lieu.aime or ()), evite=frozenset(lieu.evite or ()), forme_aimee=lieu.forme_aimee,
                verrou=verrou, sans_pose=sans_pose))
    derniere_pose, dernier_mouvement = _historique(session, tournee)
    exclus_lieu = {(e.lieu_id, e.bouquet_id) for e in session.query(Exclusion)}
    return planner.Contexte(
        date=tournee.date, slots=slots, bouquets=bouquets, atelier=atelier, derniere_pose=derniere_pose,
        dernier_mouvement=dernier_mouvement, exclus_tournee=set(tournee.exclus or ()), exclus_lieu=exclus_lieu)


def replanifier(session, tournee) -> None:
    """Recalcule les propositions ; les mouvements validés gardent leur bouquet."""
    session.flush()
    session.refresh(tournee)
    ctx = construire_contexte(session, tournee)
    plan = planner.proposer(ctx)
    par_emplacement = {m.emplacement_id: m for m in _mouvements(tournee)}
    for aff in plan.affectations:
        m = par_emplacement[aff.emplacement_id]
        if m.statut == "valide":
            if m.bouquet_pose_id is not None and m.bouquet_pose_id != m.bouquet_repris_id:
                m.origine, m.origine_arret_ordre = aff.origine, aff.origine_ordre
            continue
        m.bouquet_pose_id, m.origine = aff.bouquet_id, aff.origine
        m.origine_arret_ordre, m.exception = aff.origine_ordre, aff.exception
    tournee.chargements = [asdict(c) for c in plan.chargements]
    tournee.statut = "validee" if all(m.statut == "valide" for m in _mouvements(tournee)) else "brouillon"
    session.commit()


def _renumeroter(tournee) -> None:
    ordre = {"matin": 0, "aprem": 1}
    arrets = sorted(tournee.arrets, key=lambda a: (ordre.get(a.demi_journee, 2), a.ordre))
    for i, a in enumerate(arrets, 1):
        a.ordre = i


def _ajouter(session, tournee, lieu, ordre) -> Arret:
    arret = Arret(lieu=lieu, ordre=ordre, demi_journee=lieu.demi_journee)
    for e in lieu.emplacements:
        en_place = e.bouquets[0] if e.bouquets else None
        arret.mouvements.append(Mouvement(emplacement=e, bouquet_repris=en_place, statut="propose"))
    tournee.arrets.append(arret)
    return arret


def creer_tournee(session, jour: date) -> Tournee:
    if tournee_ouverte(session) is not None:
        raise TourneeOuverte()
    numero = (session.query(func.max(Tournee.numero)).scalar() or 0) + 1
    tournee = Tournee(numero=numero, date=jour, statut="brouillon", token=secrets.token_urlsafe(16),
                      chargements=[], exclus=[])
    session.add(tournee)
    dernier_passage = dict(
        session.query(Arret.lieu_id, func.max(Tournee.numero)).join(Tournee, Arret.tournee_id == Tournee.id)
        .group_by(Arret.lieu_id).all())
    for lieu in session.query(Lieu).filter_by(actif=True).order_by(Lieu.ordre):
        if lieu.id in dernier_passage and numero - dernier_passage[lieu.id] < lieu.frequence:
            continue
        _ajouter(session, tournee, lieu, lieu.ordre)
    session.flush()
    _renumeroter(tournee)
    replanifier(session, tournee)
    return tournee


class TourneeCloturee(ValueError):
    """On essaie de modifier une tournée clôturée."""


def _modifiable(tournee) -> None:
    if tournee.statut == "cloturee":
        raise TourneeCloturee("Cette tournée est clôturée : elle ne peut plus être modifiée.")


def retirer_arret(session, arret_id: int) -> None:
    arret = session.get(Arret, arret_id)
    tournee = arret.tournee
    _modifiable(tournee)
    tournee.arrets.remove(arret)
    session.flush()
    _renumeroter(tournee)
    replanifier(session, tournee)


def ajouter_arret(session, tournee, lieu_id: int) -> None:
    _modifiable(tournee)
    if any(a.lieu_id == lieu_id for a in tournee.arrets):
        return
    lieu = session.get(Lieu, lieu_id)
    meme = [a.ordre for a in tournee.arrets if a.demi_journee == lieu.demi_journee]
    _ajouter(session, tournee, lieu, (max(meme) if meme else 0) + 0.5)
    _renumeroter(tournee)
    replanifier(session, tournee)


def deplacer_arret(session, arret_id: int, sens: int) -> None:
    arret = session.get(Arret, arret_id)
    tournee = arret.tournee
    _modifiable(tournee)
    voisins = [a for a in tournee.arrets if a.demi_journee == arret.demi_journee]
    i = voisins.index(arret) + (1 if sens > 0 else -1)
    if 0 <= i < len(voisins):
        autre = voisins[i]
        arret.ordre, autre.ordre = autre.ordre, arret.ordre
        replanifier(session, tournee)


def valider(session, mouvement_id: int) -> None:
    m = session.get(Mouvement, mouvement_id)
    tournee = m.arret.tournee
    _modifiable(tournee)
    m.statut = "valide"
    if all(x.statut == "valide" for x in _mouvements(tournee)):
        tournee.statut = "validee"
    session.commit()


def rouvrir(session, mouvement_id: int) -> None:
    """Remet un arrêt validé en proposition (pour revenir dessus)."""
    m = session.get(Mouvement, mouvement_id)
    _modifiable(m.arret.tournee)
    m.statut = "propose"
    replanifier(session, m.arret.tournee)


def refuser(session, mouvement_id: int, motif: str) -> None:
    if motif not in MOTIFS:
        raise ValueError(motif)
    m = session.get(Mouvement, mouvement_id)
    tournee = m.arret.tournee
    _modifiable(tournee)
    b = m.bouquet_pose
    if b is not None:
        if motif == "pas_en_stock":
            tournee.exclus = sorted(set(tournee.exclus or []) | {b.id})
        elif motif == "nexiste_plus":
            b.statut, b.emplacement = "retire", None
        else:
            session.add(Exclusion(lieu_id=m.arret.lieu_id, bouquet_id=b.id))
    m.statut, m.bouquet_pose = "propose", None
    replanifier(session, tournee)


def choisir(session, mouvement_id: int, numero: int, confirmer: bool = False) -> Choix:
    m = session.get(Mouvement, mouvement_id)
    tournee = m.arret.tournee
    _modifiable(tournee)
    b = bouquet_par_numero(session, numero)
    if b is None:
        return Choix(False, "inconnu")
    sur_place = b.id == m.bouquet_repris_id
    if b.statut == "en_place" and not sur_place:
        porteur = next((x for x in _mouvements(tournee) if x.bouquet_repris_id == b.id), None)
        if porteur is None or porteur.arret.ordre >= m.arret.ordre:
            return Choix(False, "pas_a_bord")
    derniere_pose, _ = _historique(session, tournee)
    vu = derniere_pose.get((m.arret.lieu_id, b.id))
    if vu is not None and (tournee.date - vu).days < planner.DELAI_JOURS and not confirmer:
        return Choix(False, "deja_eu", vu)
    for autre in _mouvements(tournee):
        if autre is not m and autre.bouquet_pose_id == b.id:
            autre.bouquet_pose, autre.statut = None, "propose"
    tournee.exclus = [i for i in (tournee.exclus or []) if i != b.id]
    m.bouquet_pose, m.statut, m.exception = b, "valide", None
    if sur_place:
        m.origine, m.origine_arret_ordre = None, None
    replanifier(session, tournee)
    return Choix(True)


def cloturer(session, tournee, corrections: dict[int, dict]) -> None:
    """Écrit ce qui a réellement été fait. corrections : {mouvement_id: {'pose': numéro|None, 'repris': numéro|None}}."""
    if tournee.statut == "cloturee":
        raise ValueError("Cette tournée est déjà clôturée.")

    def resoudre(valeur):
        if valeur is None:
            return None
        b = bouquet_par_numero(session, int(valeur))
        if b is None:
            raise ValueError(f"Le bouquet {valeur} n'existe pas dans le catalogue.")
        return b

    reel = []
    for m in _mouvements(tournee):
        c = corrections.get(m.id, {})
        pose = resoudre(c["pose"]) if "pose" in c else m.bouquet_pose
        repris = resoudre(c["repris"]) if "repris" in c else m.bouquet_repris
        reel.append((m, pose, repris))
    poses = [p.id for _, p, _ in reel if p is not None]
    if len(poses) != len(set(poses)):
        raise ValueError("Un même bouquet ne peut pas être posé à deux endroits.")

    for m, pose, repris in reel:
        if repris is not None:
            repris.statut, repris.emplacement = "atelier", None
    for m, pose, repris in reel:
        if pose is not None:
            for occupant in list(m.emplacement.bouquets):
                if occupant is not pose:
                    occupant.statut, occupant.emplacement = "atelier", None
            pose.statut, pose.emplacement, pose.a_confirmer = "en_place", m.emplacement, False
        m.bouquet_pose, m.bouquet_repris, m.statut = pose, repris, "realise"
    tournee.statut = "cloturee"
    session.commit()
