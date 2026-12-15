"""Calcul des propositions de bouquets et des chargements du vélo.

Module pur : ni base de données, ni réseau. On lui donne la photographie de la
situation (Contexte), il rend un Plan.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

CAPACITE = 5
DELAI_JOURS = 365
MOIS_SAISON = {
    "toutes": range(1, 13),
    "noel": (11, 12),
    "automne": (9, 10, 11),
    "printemps_ete": range(3, 9),
}


@dataclass(frozen=True)
class BouquetInfo:
    id: int
    couleurs: frozenset[str]
    forme: str | None
    saison: str


@dataclass(frozen=True)
class Slot:
    """Un emplacement à servir lors d'un arrêt."""
    ordre: int
    emplacement_id: int
    lieu_id: int
    demi_journee: str
    en_place: int | None            # bouquet à reprendre
    aime: frozenset[str]
    evite: frozenset[str]
    forme_aimee: str | None
    verrou: int | None = None       # bouquet déjà validé pour ce slot
    sans_pose: bool = False         # validé sans bouquet : rien à poser, mais on reprend en_place


@dataclass
class Contexte:
    date: date
    slots: list[Slot]
    bouquets: dict[int, BouquetInfo]
    atelier: set[int]
    derniere_pose: dict[tuple[int, int], date]
    dernier_mouvement: dict[int, date]
    exclus_tournee: set[int]
    exclus_lieu: set[tuple[int, int]]
    capacite: int = CAPACITE


@dataclass
class Affectation:
    emplacement_id: int
    bouquet_id: int | None
    origine: str | None
    origine_ordre: int | None
    exception: str | None


@dataclass
class Chargement:
    demi_journee: str
    avant_ordre: int
    emporter: list[int] = field(default_factory=list)
    deposer: list[int] = field(default_factory=list)


@dataclass
class Plan:
    affectations: list[Affectation]
    chargements: list[Chargement]


def raisons(ctx: Contexte, slot: Slot, bouquet_id: int) -> list[str]:
    """Toutes les raisons qui interdisent ce bouquet à ce slot (liste vide = permis)."""
    b = ctx.bouquets[bouquet_id]
    r = []
    if bouquet_id in ctx.exclus_tournee:
        r.append("exclu_tournee")
    if (slot.lieu_id, bouquet_id) in ctx.exclus_lieu:
        r.append("exclu_lieu")
    if ctx.date.month not in MOIS_SAISON.get(b.saison, MOIS_SAISON["toutes"]):
        r.append("hors_saison")
    if b.couleurs & slot.evite:
        r.append("couleur_evitee")
    vu = ctx.derniere_pose.get((slot.lieu_id, bouquet_id))
    if vu is not None and (ctx.date - vu).days < DELAI_JOURS:
        r.append("deja_eu")
    return r


def interdit(ctx: Contexte, slot: Slot, bouquet_id: int) -> str | None:
    r = raisons(ctx, slot, bouquet_id)
    return r[0] if r else None


def _cle(ctx: Contexte, slot: Slot, bouquet_id: int):
    """Clé de tri : meilleur score d'abord, puis le plus anciennement déplacé, puis l'id."""
    b = ctx.bouquets[bouquet_id]
    score = min(4, 2 * len(b.couleurs & slot.aime))
    if slot.forme_aimee and b.forme == slot.forme_aimee:
        score += 3
    return (-score, ctx.dernier_mouvement.get(bouquet_id, date.min), bouquet_id)


def proposer(ctx: Contexte) -> Plan:
    reserves = {s.verrou for s in ctx.slots if s.verrou is not None}
    stock = set(ctx.atelier)
    pris: set[int] = set()
    affectations: list[Affectation] = []
    chargements: list[Chargement] = []

    demi_journees: list[str] = []
    for s in sorted(ctx.slots, key=lambda s: s.ordre):
        if s.demi_journee not in demi_journees:
            demi_journees.append(s.demi_journee)

    for dj in demi_journees:
        slots = sorted((s for s in ctx.slots if s.demi_journee == dj), key=lambda s: (s.ordre, s.emplacement_id))
        bord: dict[int, int] = {}                    # bouquet repris -> ordre de l'arrêt où il a été repris
        courant = Chargement(dj, slots[0].ordre)

        def libres(ids):
            return [b for b in ids if b not in pris and b not in reserves]

        for slot in slots:
            exception = None
            if slot.sans_pose:
                choix, origine, exception = None, None, "aucun_candidat"
            elif slot.verrou is not None:
                choix = slot.verrou
                origine = "repris" if choix in bord else "atelier"
            else:
                a_bord = [b for b in libres(bord) if not raisons(ctx, slot, b)]
                au_stock = [b for b in libres(stock) if not raisons(ctx, slot, b)]
                if a_bord:
                    choix, origine = min(a_bord, key=lambda b: _cle(ctx, slot, b)), "repris"
                elif au_stock:
                    choix, origine = min(au_stock, key=lambda b: _cle(ctx, slot, b)), "atelier"
                else:
                    deja = [b for b in libres(list(bord) + list(stock)) if raisons(ctx, slot, b) == ["deja_eu"]]
                    if deja:
                        choix = min(deja, key=lambda b: (ctx.derniere_pose[(slot.lieu_id, b)], b))
                        origine, exception = ("repris" if choix in bord else "atelier"), "deja_eu"
                    else:
                        choix, origine, exception = None, None, "aucun_candidat"

            origine_ordre = None
            if origine == "atelier":
                if len(courant.emporter) >= ctx.capacite:
                    # Vélo plein de bouquets repris : passage au stock avant cet arrêt.
                    courant.deposer = list(bord)
                    chargements.append(courant)
                    stock |= set(bord)
                    bord = {}
                    courant = Chargement(dj, slot.ordre)
                courant.emporter.append(choix)
                stock.discard(choix)
            elif origine == "repris":
                origine_ordre = bord.pop(choix)
            if choix is not None:
                pris.add(choix)
            affectations.append(Affectation(slot.emplacement_id, choix, origine, origine_ordre, exception))
            if slot.en_place is not None:
                bord[slot.en_place] = slot.ordre

        courant.deposer = list(bord)
        chargements.append(courant)
        stock |= set(bord)

    return Plan(affectations, chargements)
