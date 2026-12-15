"""Chargement des données de départ : bouquets, lieux, historique, état initial.

Usage : python -m coiffeurs.seed.seed [--photos coiffeurs/seed/photos]
Sans effet si la base est déjà chargée.
"""
import argparse
import datetime as dt
import json
import secrets
from pathlib import Path

from coiffeurs import db, storage
from coiffeurs.models import Arret, Bouquet, Emplacement, Lieu, Mouvement, Tournee

ICI = Path(__file__).parent


def _json(nom):
    return json.loads((ICI / nom).read_text(encoding="utf-8"))


def date_tournee(numero: int) -> dt.date:
    """Tournées 1 à 11 : le 15 du mois, de décembre 2025 à octobre 2026 ; la 12e : 24 novembre 2026."""
    if numero == 12:
        return dt.date(2026, 11, 24)
    mois = 12 + (numero - 1)
    return dt.date(2025 + (mois - 1) // 12, (mois - 1) % 12 + 1, 15)


def charger(session, dossier_photos: Path | None) -> None:
    if session.query(Lieu).count() > 0:
        return

    lieux = {}
    for d in _json("lieux.json"):
        emplacements = d.pop("emplacements")
        lieu = Lieu(**d)
        lieu.emplacements = [Emplacement(**e) for e in emplacements]
        session.add(lieu)
        lieux[lieu.nom] = lieu

    bouquets = {}
    for n, tags in sorted((int(k), v) for k, v in _json("bouquets_tags.json").items()):
        photo = ""
        if dossier_photos is not None:
            fichier = Path(dossier_photos) / f"bouquet-{n:02d}.jpg"
            if fichier.exists():
                photo = storage.enregistrer(fichier.name, fichier.read_bytes())
        b = Bouquet(numero=n, nom=f"Bouquet {n}", photo=photo, couleurs=tags["couleurs"],
                    forme=tags["forme"], saison=tags["saison"], statut="atelier")
        session.add(b)
        bouquets[n] = b
    session.flush()

    par_tournee: dict[int, list] = {}
    for h in _json("historique.json"):
        par_tournee.setdefault(h["tournee"], []).append(h)
    for numero in range(1, 13):
        t = Tournee(numero=numero, date=date_tournee(numero), statut="cloturee", token=secrets.token_urlsafe(16))
        session.add(t)
        arrets = {}
        for h in par_tournee.get(numero, []):
            lieu = lieux[h["salon"]]
            if lieu.nom not in arrets:
                arrets[lieu.nom] = Arret(lieu=lieu, ordre=lieu.ordre, demi_journee=lieu.demi_journee)
                t.arrets.append(arrets[lieu.nom])
            arrets[lieu.nom].mouvements.append(Mouvement(
                emplacement=lieu.emplacements[0], bouquet_pose=bouquets[h["bouquet"]],
                origine="atelier", statut="realise"))

    etat = _json("etat_initial.json")
    for nom, numero in etat["numerotes"].items():
        bouquets[numero].statut = "en_place"
        bouquets[numero].emplacement = lieux[nom].emplacements[0]
    for d in etat["sans_numero"]:
        session.add(Bouquet(numero=None, nom=d["nom"], couleurs=d["couleurs"], saison=d["saison"],
                            statut="en_place", emplacement=lieux[d["lieu"]].emplacements[d["emplacement"]],
                            a_confirmer=True))
    session.commit()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--photos", type=Path, default=None)
    args = p.parse_args()
    db.Base.metadata.create_all(db.get_engine())
    s = next(db.get_session())
    charger(s, args.photos)
    print("Base chargée :", s.query(Lieu).count(), "lieux,", s.query(Bouquet).count(), "bouquets")
