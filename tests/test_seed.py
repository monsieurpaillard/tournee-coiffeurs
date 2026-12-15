from coiffeurs.models import Bouquet, Emplacement, Lieu, Mouvement, Tournee
from coiffeurs.seed.seed import charger
from tests.helpers import bouquet


def test_seed_charge_tout(session):
    charger(session, None)
    assert session.query(Bouquet).filter(Bouquet.numero.isnot(None)).count() == 70
    assert session.query(Lieu).count() == 21 and session.query(Emplacement).count() == 23
    assert session.query(Tournee).filter_by(statut="cloturee").count() == 12
    assert session.query(Mouvement).filter_by(statut="realise").count() == 191


def test_seed_idempotent(session):
    charger(session, None)
    charger(session, None)
    assert session.query(Lieu).count() == 21
    assert session.query(Bouquet).filter(Bouquet.numero.isnot(None)).count() == 70


def test_etat_initial(session):
    charger(session, None)
    b = bouquet(session, 61)
    assert b.statut == "en_place" and b.emplacement.lieu.nom.endswith("Henri IV")
    assert bouquet(session, 30).statut == "atelier"


def test_bouquets_de_noel_etiquetes(session):
    charger(session, None)
    assert all(bouquet(session, n).saison == "noel" for n in range(62, 71))
    assert bouquet(session, 61).saison == "toutes"
