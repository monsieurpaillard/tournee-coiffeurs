import re

from tests.helpers import mouvement_de
from coiffeurs.models import Tournee


def action(html, verbe):
    return re.search(rf'action="(/mouvements/\d+/{verbe})"', html).group(1)


def bouquet_affiche(html):
    return re.search(r'data-bouquet="(\d+)"', html).group(1)


def creer(client):
    return client.post("/tournees", data={"date": "2027-01-06"}, follow_redirects=True)


def test_creation_mene_au_premier_arret(client_seede):
    r = creer(client_seede)
    assert r.status_code == 200
    assert "Arrêt 1/21" in r.text and "Dessange République" in r.text
    assert "aime les couleurs gaies" in r.text                 # goûts du salon affichés
    assert "Récupère" in r.text and "Bouquet 60" in r.text


def test_parcours_complet_jusqu_a_la_feuille(client_seede):
    r = creer(client_seede)
    for _ in range(40):
        if "/f/" in str(r.url):
            break
        r = client_seede.post(action(r.text, "valider"), follow_redirects=True)
    assert "/f/" in str(r.url) and "Feuille de route tournée 13" in r.text


def test_refus_propose_un_autre_bouquet(client_seede):
    r = creer(client_seede)
    avant = bouquet_affiche(r.text)
    r = client_seede.post(action(r.text, "refuser"), data={"motif": "pas_en_stock"}, follow_redirects=True)
    assert bouquet_affiche(r.text) != avant and "Arrêt 1/21" in r.text


def test_motif_inconnu_refuse(client_seede):
    r = creer(client_seede)
    assert client_seede.post(action(r.text, "refuser"), data={"motif": "nimporte"}).status_code == 400


def test_choix_deja_eu_demande_confirmation(client_seede, seede):
    creer(client_seede)
    t = seede.query(Tournee).filter_by(numero=13).one()
    m = mouvement_de(seede, t, "Mozart")
    r = client_seede.post(f"/mouvements/{m.id}/choisir", data={"numero": "24"}, follow_redirects=True)
    assert "a déjà eu le bouquet 24" in r.text and "24 novembre 2026" in r.text
    r = client_seede.post(f"/mouvements/{m.id}/choisir", data={"numero": "24", "confirmer": "1"}, follow_redirects=False)
    assert r.status_code == 303
    seede.expire_all()
    assert mouvement_de(seede, t, "Mozart").statut == "valide"


def test_choix_numero_inconnu_ou_pas_a_bord(client_seede, seede):
    creer(client_seede)
    t = seede.query(Tournee).filter_by(numero=13).one()
    m = mouvement_de(seede, t, "République")
    assert "existe pas dans le catalogue" in client_seede.post(f"/mouvements/{m.id}/choisir", data={"numero": "999"}).text
    r = client_seede.post(f"/mouvements/{m.id}/choisir", data={"numero": "67"})
    assert "ne peut pas être sur le vélo" in r.text


def test_retirer_un_arret(client_seede, seede):
    creer(client_seede)
    t = seede.query(Tournee).filter_by(numero=13).one()
    mona = next(a for a in t.arrets if a.lieu.nom == "Mona Coiffure")
    r = client_seede.post(f"/arrets/{mona.id}/retirer", follow_redirects=True)
    assert "20 arrêts" in r.text and "Mona Coiffure" not in r.text.split("Ajouter un arrêt")[0]


def test_deuxieme_tournee_refusee_avec_message(client_seede):
    creer(client_seede)
    r = client_seede.post("/tournees", data={"date": "2027-02-03"}, follow_redirects=True)
    assert "pas encore clôturée" in r.text


def test_liste_des_tournees(client_seede):
    creer(client_seede)
    r = client_seede.get("/tournees")
    assert "Tournée 13" in r.text and "Tournée 12" in r.text


def test_action_sur_tournee_cloturee_ne_plante_pas(client_seede, seede):
    from coiffeurs import services
    creer(client_seede)
    t = seede.query(Tournee).filter_by(numero=13).one()
    m = mouvement_de(seede, t, "Mozart")
    services.cloturer(seede, t, {})
    for chemin, data in ((f"/mouvements/{m.id}/valider", {}), (f"/mouvements/{m.id}/refuser", {"motif": "pas_en_stock"}),
                         (f"/mouvements/{m.id}/choisir", {"numero": "30"}), (f"/arrets/{m.arret_id}/retirer", {})):
        r = client_seede.post(chemin, data=data, follow_redirects=True)
        assert r.status_code == 409 and "clôturée" in r.text
