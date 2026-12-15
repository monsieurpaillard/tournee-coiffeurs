from datetime import date

from coiffeurs import planner, services
from coiffeurs.models import Mouvement, Tournee
from tests.helpers import bouquet, bouquet_libre, mouvement_de, mouvements


def test_page_de_cloture_liste_les_arrets(client_seede, tournee_validee):
    r = client_seede.get(f"/tournees/{tournee_validee.id}/cloture")
    assert r.status_code == 200 and "Dessange République" in r.text and "Castalie" in r.text


def test_cloture_par_defaut_ecrit_l_historique(client_seede, tournee_validee, seede):
    r = client_seede.post(f"/tournees/{tournee_validee.id}/cloture", data={}, follow_redirects=False)
    assert r.status_code == 303
    seede.expire_all()
    assert seede.get(Tournee, tournee_validee.id).statut == "cloturee"
    assert seede.query(Mouvement).filter_by(statut="realise").count() == 191 + 23


def test_cloture_avec_correction_saisie(client_seede, tournee_validee, seede):
    m = mouvement_de(seede, tournee_validee, "Mozart")
    libre = bouquet_libre(seede, tournee_validee)
    client_seede.post(f"/tournees/{tournee_validee.id}/cloture", data={f"pose_{m.id}": str(libre.numero)})
    seede.expire_all()
    assert bouquet(seede, libre.numero).emplacement.lieu.nom.endswith("Mozart")


def test_cloture_numero_inconnu_ne_cloture_pas(client_seede, tournee_validee, seede):
    m = mouvement_de(seede, tournee_validee, "Mozart")
    r = client_seede.post(f"/tournees/{tournee_validee.id}/cloture", data={f"pose_{m.id}": "999"})
    assert r.status_code == 400 and "999" in r.text
    seede.expire_all()
    assert seede.get(Tournee, tournee_validee.id).statut == "validee"


def test_tournee_suivante_tient_compte_de_la_cloture(client_seede, tournee_validee, seede):
    client_seede.post(f"/tournees/{tournee_validee.id}/cloture", data={})
    seede.expire_all()
    t2 = services.creer_tournee(seede, date(2027, 2, 3))
    ctx = services.construire_contexte(seede, t2)
    slots = {s.emplacement_id: s for s in ctx.slots}
    for m in mouvements(seede, t2):
        if m.bouquet_pose_id and m.exception is None:
            assert planner.interdit(ctx, slots[m.emplacement_id], m.bouquet_pose_id) is None
    republique = mouvement_de(seede, t2, "République")
    assert republique.bouquet_repris_id == mouvement_de(seede, tournee_validee, "République").bouquet_pose_id
