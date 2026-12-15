"""Modèle de vue de la feuille de route (page du livreur et PDF)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from coiffeurs import config
from coiffeurs.models import Bouquet, Tournee

NOMS = {"matin": "MATIN", "aprem": "APRÈS-MIDI"}

INTRO_QUALITE = (
    "Tournée mensuelle – Livraison & Reprise de bouquets",
    "Objectif : garantir que chaque bouquet installé chez nos clients respecte les standards luxe Maison Amarante "
    "et offrir une expérience de livraison haut de gamme à chaque client",
)
RAPPEL = (
    "Chez Maison Amarante, l'expérience client est au coeur du modèle et nos livreurs sont de véritables "
    "ambassadeurs de la marque. On attend de nos livreurs :",
    [
        "une tenue correcte",
        "une attitude souriante et courtoise lors de livraisons",
        "Si le client fait une remarque lors des livraisons (exemple, je souhaiterais un bouquet jaune pour la "
        "prochaine fois), ouvrir une note sur chaque client et la transmettre en fin de tournée pour qu'on puisse "
        "suivre leurs souhaits (le livreur est parfois leur seul interlocuteur donc le rôle est primordial)",
    ],
)
AVANT_CLIENT = ("Attention à faire cette procédure avant de rentrer chez le client de manière à ne pas faire de "
                "nettoyage ou retouches devant lui")
CHECKLIST = [
    ("1. Contrôle du bouquet AVANT installation", [
        "✔ Vérifier que le bouquet correspond bien au client (modèle / taille / emplacement prévu) - les numéros "
        "sont indiqués sous les vases",
        "✔ Vérifier que la composition est harmonieuse et bien positionnée dans le vase",
        "✔ Redresser délicatement les tiges si nécessaire",
        "État des fleurs",
        "☐ Aucune fleur pliée ou écrasée",
        "☐ Aucun pétale froissé ou abîmé",
        "☐ Aucune fleur décrochée ou mal fixée",
        "Propreté",
        "☐ Passer un plumeau doux si présence de poussière",
        "☐ Si une fleur est tachée → nettoyer délicatement avec lingette humide",
        "☐ Vérifier qu'aucun fil, colle ou support technique n'est visible",
    ]),
    ("2. Contrôle du vase", [
        "✔ Le vase participe à l'image luxe — il doit être impeccable.",
        "☐ Aucune trace de doigts",
        "☐ Aucune poussière",
        "☐ Aucune tache ou éclaboussure",
        "☐ Aucune rayure visible (si défaut majeur → signaler)",
        "Si nécessaire",
        "☐ Nettoyer avec lingette douce humide",
        "Puis une fois chez le client",
    ]),
    ("3. Installation chez le client", [
        "☐ Positionner le bouquet exactement à l'emplacement prévu",
        "☐ Vérifier la stabilité du vase",
        "☐ Orienter la face la plus esthétique vers la zone visible",
        "☐ Ajuster les fleurs pour un rendu naturel et élégant",
        "☐ Vérifier l'ensemble à 1–2 mètres de distance (vue client)",
        "Question à se poser : “Est-ce digne d'un décor d'hôtel ou d'une boutique de luxe ?”",
    ]),
    ("4. Reprise de l'ancien bouquet", [
        "☐ Vérifier que le bouquet repris correspond bien au bouquet indiqué sur la feuille de route. Si ce n'est "
        "pas le cas, le noter et nous informer en fin de tournée",
    ]),
    ("5. Vérification finale avant départ", [
        "☐ Faire une photo du bouquet installé et transmettre toutes les photos à chaque livraison en temps réel "
        "sur whatsapp à Romain !",
    ]),
]


def contacts() -> list[tuple[str, str]]:
    """Numéros à appeler pendant la tournée, lus dans la variable CONTACTS (« Nom 06 00 00 00 00;Nom … »).

    Ils ne sont pas écrits dans le code : le dépôt est public.
    """
    resultat = []
    for bloc in config.env("CONTACTS").split(";"):
        m = re.match(r"\s*(.+?)\s+((?:\+?\d[\d .]{8,}))\s*$", bloc)
        if m:
            resultat.append((m.group(1), m.group(2).strip()))
    return resultat


def titre_amene(n: int) -> str:
    if n == 0:
        return "Amène : aucun nouveau bouquet"
    return f"Amène : {n} nouveau bouquet" if n == 1 else f"Amène : {n} nouveaux bouquets"


@dataclass
class Ligne:
    emplacement: str
    consigne: str
    amene: Bouquet | None
    recupere: Bouquet | None
    du_stock: bool
    provenance: str            # « de l'atelier », « repris à … », ou vide
    laisse: bool               # le bouquet en place reste


@dataclass
class Passage:
    avant_lieu: str
    emporter: list[Bouquet]
    deposer: list[Bouquet]
    depart: bool               # premier chargement de la demi-journée


@dataclass
class ArretVue:
    ordre: int
    lieu: str
    adresse: str
    lignes: list[Ligne]
    passage: Passage | None = None     # passage au stock juste avant cet arrêt (hors départ)


@dataclass
class DemiJournee:
    nom: str
    passages: list[Passage] = field(default_factory=list)
    arrets: list[ArretVue] = field(default_factory=list)
    retour: list[Bouquet] = field(default_factory=list)   # à ramener au bureau en fin de demi-journée

    @property
    def nb_nouveaux(self) -> int:
        return sum(len(p.emporter) for p in self.passages)


def construire(session, tournee: Tournee) -> list[DemiJournee]:
    bouquets = {b.id: b for b in session.query(Bouquet)}
    lieux = {a.ordre: a.lieu.nom for a in tournee.arrets}
    resultat: list[DemiJournee] = []
    for cle in ("matin", "aprem"):
        arrets = [a for a in tournee.arrets if a.demi_journee == cle]
        if not arrets:
            continue
        dj = DemiJournee(NOMS[cle])
        chargements = [c for c in (tournee.chargements or []) if c["demi_journee"] == cle]
        passages_par_ordre = {}
        for i, c in enumerate(chargements):
            p = Passage(
                avant_lieu=lieux.get(c["avant_ordre"], ""),
                emporter=[bouquets[i_] for i_ in c["emporter"] if i_ in bouquets],
                deposer=[], depart=(i == 0))
            if i > 0:
                p.deposer = [bouquets[i_] for i_ in chargements[i - 1]["deposer"] if i_ in bouquets]
            dj.passages.append(p)
            passages_par_ordre[c["avant_ordre"]] = p
        if chargements:
            dj.retour = [bouquets[i_] for i_ in chargements[-1]["deposer"] if i_ in bouquets]
        for a in arrets:
            lignes = []
            for m in a.mouvements:
                laisse = m.bouquet_pose_id is not None and m.bouquet_pose_id == m.bouquet_repris_id
                if laisse or m.bouquet_pose is None:
                    provenance = ""
                elif m.origine == "repris":
                    provenance = f"repris à {lieux.get(m.origine_arret_ordre, 'un arrêt précédent')}"
                else:
                    provenance = "de l'atelier"
                lignes.append(Ligne(
                    emplacement=m.emplacement.libelle, consigne=m.emplacement.consigne,
                    amene=None if laisse else m.bouquet_pose, recupere=None if laisse else m.bouquet_repris,
                    du_stock=(not laisse and m.bouquet_pose is not None and m.origine == "atelier"),
                    provenance=provenance, laisse=laisse))
            adresse = ", ".join(x for x in (a.lieu.adresse, a.lieu.ville) if x)
            passage = passages_par_ordre.get(a.ordre)
            dj.arrets.append(ArretVue(a.ordre, a.lieu.nom, adresse, lignes,
                                      passage if passage and not passage.depart else None))
        resultat.append(dj)
    return resultat
