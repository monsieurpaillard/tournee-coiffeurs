"""Montage dans une appli Flask (comme l'outil interne) : garde d'accès, préfixe, données dans un dossier."""
import pytest
from flask import Flask, session

from coiffeurs import montage


@pytest.fixture()
def outil(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTACTS", "")
    hote = Flask(__name__)
    hote.secret_key = "cle-hote"

    @hote.route("/")
    def accueil():
        return "accueil outil interne"

    @hote.route("/entrer")
    def entrer():
        session["authed"] = True
        return "ok"

    def autorise(environ):
        with hote.request_context(environ):
            return bool(session.get("authed"))

    montage.monter(hote, dossier=tmp_path / "coiffeurs", autorise=autorise)
    return hote.test_client()


def test_l_outil_interne_continue_de_repondre(outil):
    assert outil.get("/").data == b"accueil outil interne"


def test_sans_connexion_on_est_renvoye_vers_la_connexion_de_l_outil(outil):
    r = outil.get("/coiffeurs/tournees")
    assert r.status_code == 302 and r.headers["Location"] == "/login?next=/coiffeurs/tournees"


def test_connecte_on_voit_l_etat_des_lieux_avec_donnees_et_photos(outil):
    outil.get("/entrer")
    r = outil.get("/coiffeurs/")
    html = r.data.decode()
    assert r.status_code == 200 and "Dessange République" in html
    assert 'src="/coiffeurs/photos/bouquet-60.jpg"' in html and 'href="/coiffeurs/tournees"' in html
    photo = outil.get("/coiffeurs/photos/bouquet-60.jpg")
    assert photo.status_code == 200 and photo.data[:2] == b"\xff\xd8"


def test_creer_une_tournee_a_travers_le_montage(outil):
    outil.get("/entrer")
    r = outil.post("/coiffeurs/tournees", data={"date": "2027-01-06"})
    assert r.status_code == 303 and r.headers["Location"] == "/coiffeurs/tournees/13/swipe"
    assert "Arrêt 1/21" in outil.get("/coiffeurs/tournees/13/swipe").data.decode()


def test_la_feuille_du_livreur_reste_publique(outil):
    outil.get("/entrer")
    outil.post("/coiffeurs/tournees", data={"date": "2027-01-06"})
    lien = outil.get("/coiffeurs/tournees/13").data.decode()
    import re
    jeton = re.search(r"/coiffeurs/f/([\w-]+)", outil.get("/coiffeurs/tournees").data.decode() + lien)
    anonyme = outil.application.test_client()
    assert anonyme.get("/coiffeurs/f/inconnu").status_code == 404          # passe la garde, jeton inconnu
    assert anonyme.get("/coiffeurs/static/app.css").status_code == 200


def test_les_donnees_survivent_a_un_redemarrage(tmp_path, monkeypatch):
    from flask import Flask
    for _ in range(2):
        hote = Flask(__name__)
        montage.monter(hote, dossier=tmp_path / "coiffeurs", autorise=lambda environ: True)
        c = hote.test_client()
        assert "Dessange République" in c.get("/coiffeurs/").data.decode()
    assert (tmp_path / "coiffeurs" / "coiffeurs.db").exists()
    assert len(list((tmp_path / "coiffeurs" / "photos").glob("*.jpg"))) == 70
