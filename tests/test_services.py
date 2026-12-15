from datetime import date

import pytest

from coiffeurs.models import Mouvement
from coiffeurs.services import (TourneeOuverte, ajouter_arret, choisir, cloturer, creer_tournee, deplacer_arret,
                          refuser, retirer_arret, valider)
from tests.helpers import bouquet, bouquet_libre, lieu, mouvement_de, mouvements

JOUR = date(2027, 1, 6)


def test_creer_tournee_janvier(seede):
    t = creer_tournee(seede, JOUR)
    assert t.numero == 13 and len(t.arrets) == 21
    assert len(mouvements(seede, t)) == 23
    assert all(m.bouquet_pose is None or m.bouquet_pose.saison != "noel" for m in mouvements(seede, t))


def test_aucun_bouquet_propose_deux_fois(seede):
    t = creer_tournee(seede, JOUR)
    poses = [m.bouquet_pose_id for m in mouvements(seede, t) if m.bouquet_pose_id]
    assert len(poses) == len(set(poses)) == 23


def test_chargements_de_janvier_respectent_le_velo(seede):
    t = creer_tournee(seede, JOUR)
    assert all(len(c["emporter"]) <= 5 for c in t.chargements)
    assert sum(len(c["emporter"]) for c in t.chargements) == sum(
        1 for m in mouvements(seede, t) if m.origine == "atelier")


def test_pas_de_seconde_tournee_ouverte(seede):
    creer_tournee(seede, JOUR)
    with pytest.raises(TourneeOuverte):
        creer_tournee(seede, date(2027, 2, 3))


def test_refus_pas_en_stock_exclut_pour_toute_la_tournee(seede):
    t = creer_tournee(seede, JOUR)
    m = mouvements(seede, t)[0]
    refuse = m.bouquet_pose_id
    refuser(seede, m.id, "pas_en_stock")
    assert refuse not in {x.bouquet_pose_id for x in mouvements(seede, t)}


def test_refus_nexiste_plus_retire_le_bouquet(seede):
    t = creer_tournee(seede, JOUR)
    m = mouvements(seede, t)[0]
    b = m.bouquet_pose
    refuser(seede, m.id, "nexiste_plus")
    seede.refresh(b)
    assert b.statut == "retire"


def test_refus_ne_convient_pas_vaut_pour_les_tournees_suivantes(seede):
    t = creer_tournee(seede, JOUR)
    m = mouvements(seede, t)[0]
    refuse, lieu_id = m.bouquet_pose_id, m.arret.lieu_id
    refuser(seede, m.id, "ne_convient_pas")
    cloturer(seede, t, {})
    t2 = creer_tournee(seede, date(2027, 2, 3))
    assert all(x.bouquet_pose_id != refuse for x in mouvements(seede, t2) if x.arret.lieu_id == lieu_id)


def test_refus_ne_touche_pas_aux_arrets_valides(seede):
    t = creer_tournee(seede, JOUR)
    m0, m1 = mouvements(seede, t)[:2]
    garde = m0.bouquet_pose_id
    valider(seede, m0.id)
    refuser(seede, m1.id, "ne_convient_pas")
    assert seede.get(Mouvement, m0.id).bouquet_pose_id == garde


def test_refus_en_serie_finit_par_aucun_candidat(seede):
    t = creer_tournee(seede, JOUR)
    m = mouvements(seede, t)[0]
    for _ in range(80):
        seede.expire_all()
        if seede.get(Mouvement, m.id).bouquet_pose_id is None:
            break
        refuser(seede, m.id, "pas_en_stock")
    seede.expire_all()
    assert seede.get(Mouvement, m.id).exception == "aucun_candidat"


def test_tout_valider_passe_la_tournee_en_validee(seede):
    t = creer_tournee(seede, JOUR)
    for m in mouvements(seede, t):
        valider(seede, m.id)
    seede.refresh(t)
    assert t.statut == "validee"


def test_choisir_par_numero(seede):
    t = creer_tournee(seede, JOUR)
    m = mouvement_de(seede, t, "Mozart")
    assert choisir(seede, m.id, 999).alerte == "inconnu"
    c = choisir(seede, m.id, 24)                       # Mozart a le 24 depuis novembre
    assert (c.ok, c.alerte, c.depuis) == (False, "deja_eu", date(2026, 11, 24))
    assert choisir(seede, m.id, 24, confirmer=True).ok
    assert choisir(seede, mouvement_de(seede, t, "République").id, 67).alerte == "pas_a_bord"  # 67 est à Rémusat


def test_choisir_un_bouquet_prevu_ailleurs_le_reprend(seede):
    t = creer_tournee(seede, JOUR)
    m0, m1 = mouvements(seede, t)[:2]
    voulu = m1.bouquet_pose
    assert choisir(seede, m0.id, voulu.numero, confirmer=True).ok
    seede.expire_all()
    assert seede.get(Mouvement, m0.id).bouquet_pose_id == voulu.id
    assert seede.get(Mouvement, m1.id).bouquet_pose_id not in (voulu.id, None)


def test_retirer_ajouter_deplacer_un_arret(seede):
    t = creer_tournee(seede, JOUR)
    mona = next(a for a in t.arrets if a.lieu.nom == "Mona Coiffure")
    retirer_arret(seede, mona.id)
    seede.refresh(t)
    assert len(t.arrets) == 20 and [a.ordre for a in t.arrets] == list(range(1, 21))
    ajouter_arret(seede, t, lieu(seede, "Mona").id)
    seede.refresh(t)
    assert len(t.arrets) == 21 and [a.ordre for a in t.arrets] == list(range(1, 22))
    premier, second = t.arrets[0], t.arrets[1]
    deplacer_arret(seede, premier.id, +1)
    seede.refresh(t)
    assert [t.arrets[0].id, t.arrets[1].id] == [second.id, premier.id]


def test_cloture_avec_correction(seede):
    t = creer_tournee(seede, JOUR)
    m = mouvement_de(seede, t, "Mozart")
    prevu = m.bouquet_pose
    libre = bouquet_libre(seede, t)
    cloturer(seede, t, {m.id: {"pose": libre.numero}})
    seede.expire_all()
    mozart = lieu(seede, "Mozart").emplacements[0]
    assert libre.statut == "en_place" and libre.emplacement_id == mozart.id
    assert prevu.statut == "atelier"
    assert bouquet(seede, 24).emplacement_id != mozart.id      # repris à Mozart (et reposé plus loin)
    with pytest.raises(ValueError):
        cloturer(seede, t, {})


def test_cloture_refuse_le_meme_bouquet_a_deux_endroits(seede):
    t = creer_tournee(seede, JOUR)
    m0, m1 = mouvements(seede, t)[:2]
    with pytest.raises(ValueError):
        cloturer(seede, t, {m1.id: {"pose": m0.bouquet_pose.numero}})
