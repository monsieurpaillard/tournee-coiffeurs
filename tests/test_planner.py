from datetime import date

from coiffeurs.planner import BouquetInfo, Contexte, Slot, interdit, proposer


def slot(ordre, lieu, en_place=None, aime=(), evite=(), forme=None, verrou=None, dj="matin"):
    return Slot(ordre=ordre, emplacement_id=ordre, lieu_id=lieu, demi_journee=dj, en_place=en_place,
                aime=frozenset(aime), evite=frozenset(evite), forme_aimee=forme, verrou=verrou)


def ctx(slots, atelier, derniere_pose=None, jour=date(2026, 6, 3), saisons=None, couleurs=None,
        exclus_tournee=(), exclus_lieu=()):
    saisons, couleurs = saisons or {}, couleurs or {}
    ids = set(atelier) | {s.en_place for s in slots if s.en_place} | {s.verrou for s in slots if s.verrou}
    ids |= {b for (_, b) in (derniere_pose or {})}
    bouquets = {i: BouquetInfo(id=i, couleurs=frozenset(couleurs.get(i, ())), forme=None,
                               saison=saisons.get(i, "toutes")) for i in ids}
    return Contexte(date=jour, slots=slots, bouquets=bouquets, atelier=set(atelier),
                    derniere_pose=derniere_pose or {}, dernier_mouvement={},
                    exclus_tournee=set(exclus_tournee), exclus_lieu=set(exclus_lieu))


def test_jamais_un_bouquet_eu_depuis_moins_de_12_mois():
    c = ctx(slots=[slot(1, lieu=1)], atelier={10, 11},
            derniere_pose={(1, 10): date(2026, 3, 1)}, jour=date(2027, 1, 6))
    assert proposer(c).affectations[0].bouquet_id == 11


def test_bouquet_eu_il_y_a_plus_de_365_jours_redevient_permis():
    c = ctx(slots=[slot(1, lieu=1)], atelier={10},
            derniere_pose={(1, 10): date(2025, 12, 1)}, jour=date(2027, 1, 6))
    assert interdit(c, c.slots[0], 10) is None


def test_reutilise_un_bouquet_repris_plus_tot():
    c = ctx(slots=[slot(1, lieu=1, en_place=20), slot(2, lieu=2, en_place=21)], atelier={10, 11})
    a = proposer(c).affectations[1]
    assert (a.bouquet_id, a.origine, a.origine_ordre) == (20, "repris", 1)


def test_noel_interdit_en_janvier_et_reste_sur_le_velo():
    c = ctx(slots=[slot(i, lieu=i, en_place=100 + i) for i in range(1, 8)],
            atelier=set(range(10, 20)), saisons={100 + i: "noel" for i in range(1, 8)},
            jour=date(2027, 1, 6))
    p = proposer(c)
    assert all(a.origine == "atelier" for a in p.affectations)
    assert [len(ch.emporter) for ch in p.chargements] == [5, 2]
    assert p.chargements[0].deposer == [101, 102, 103, 104, 105]


def test_capacite_jamais_depassee():
    c = ctx(slots=[slot(i, lieu=i) for i in range(1, 13)], atelier=set(range(10, 40)))
    assert all(len(ch.emporter) <= 5 for ch in proposer(c).chargements)


def test_couleur_evitee_interdite_et_gouts_departagent():
    c = ctx(slots=[slot(1, lieu=1, aime={"blanc"}, evite={"jaune"})], atelier={10, 11, 12},
            couleurs={10: {"jaune"}, 11: {"rose"}, 12: {"blanc"}})
    assert proposer(c).affectations[0].bouquet_id == 12


def test_verrou_respecte_et_bouquet_unique():
    c = ctx(slots=[slot(1, lieu=1, verrou=11), slot(2, lieu=2)], atelier={10, 11})
    ids = [a.bouquet_id for a in proposer(c).affectations]
    assert ids == [11, 10]


def test_verrou_plus_loin_reserve_d_avance():
    c = ctx(slots=[slot(1, lieu=1), slot(2, lieu=2, verrou=10)], atelier={10, 11})
    assert [a.bouquet_id for a in proposer(c).affectations] == [11, 10]


def test_chaque_demi_journee_repart_du_stock():
    c = ctx(slots=[slot(1, lieu=1, en_place=20, dj="matin"), slot(2, lieu=2, dj="aprem")], atelier={10, 11})
    p = proposer(c)
    assert [ch.demi_journee for ch in p.chargements] == ["matin", "aprem"]


def test_jamais_de_bouquet_deja_eu_meme_s_il_n_y_a_rien_d_autre():
    c = ctx(slots=[slot(1, lieu=1)], atelier={10}, derniere_pose={(1, 10): date(2026, 6, 1)},
            jour=date(2027, 1, 6))
    a = proposer(c).affectations[0]
    assert (a.bouquet_id, a.exception) == (None, "aucun_candidat")


def test_jamais_de_bouquet_deja_eu_meme_repris_en_route():
    c = ctx(slots=[slot(1, lieu=1, en_place=20), slot(2, lieu=2)], atelier={10},
            derniere_pose={(2, 20): date(2026, 9, 1), (2, 10): date(2026, 10, 1)}, jour=date(2027, 1, 6))
    assert proposer(c).affectations[1].bouquet_id is None


def test_stock_vide_donne_aucun_candidat_sans_erreur():
    a = proposer(ctx(slots=[slot(1, lieu=1)], atelier=set())).affectations[0]
    assert (a.bouquet_id, a.exception) == (None, "aucun_candidat")


def test_bouquet_exclu_de_la_tournee_ou_du_lieu():
    c = ctx(slots=[slot(1, lieu=1)], atelier={10, 11, 12}, exclus_tournee={10}, exclus_lieu={(1, 11)})
    assert proposer(c).affectations[0].bouquet_id == 12


def test_slot_sans_pose_ne_recoit_rien_mais_son_bouquet_est_repris():
    from dataclasses import replace
    s1 = replace(slot(1, lieu=1, en_place=20), sans_pose=True)
    p = proposer(ctx(slots=[s1, slot(2, lieu=2)], atelier={10}))
    assert (p.affectations[0].bouquet_id, p.affectations[0].exception) == (None, "aucun_candidat")
    assert p.affectations[1].bouquet_id == 20
