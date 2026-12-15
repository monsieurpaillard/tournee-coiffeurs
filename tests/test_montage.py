"""L'appli montée sous un préfixe (dans l'outil interne) : liens, redirections, photos, accès."""
import re

from fastapi.testclient import TestClient

from coiffeurs.main import create_app


def monte(engine):
    return TestClient(create_app(acces_libre=True), root_path="/coiffeurs")


def test_acces_libre_par_parametre(engine):
    assert TestClient(create_app(acces_libre=True)).get("/", follow_redirects=False).status_code == 200


def test_tous_les_liens_portent_le_prefixe(seede, engine):
    c = monte(engine)
    c.post("/tournees", data={"date": "2027-01-06"}, follow_redirects=False)
    for chemin in ("/", "/tournees", "/catalogue", "/tournees/13", "/tournees/13/swipe"):
        html = c.get(chemin).text
        liens = re.findall(r'(?:href|action|src)="(/[^"]*)"', html)
        assert liens and all(l.startswith("/coiffeurs/") or l == "/" for l in liens), (chemin, liens)


def test_les_redirections_portent_le_prefixe(seede, engine):
    r = monte(engine).post("/tournees", data={"date": "2027-01-06"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/coiffeurs/tournees/13/swipe"


def test_sans_prefixe_rien_ne_change(client_seede):
    r = client_seede.post("/tournees", data={"date": "2027-01-06"}, follow_redirects=False)
    assert r.headers["location"] == "/tournees/13/swipe"


def test_retour_vers_l_outil_interne_seulement_si_monte(seede, engine, client_seede):
    assert "Outil interne" in monte(engine).get("/").text
    assert "Outil interne" not in client_seede.get("/").text


def test_photos_servies_depuis_le_dossier_de_donnees(engine, session, tmp_path, monkeypatch):
    from coiffeurs import storage
    monkeypatch.setattr(storage, "DOSSIER_LOCAL", tmp_path)
    adresse = storage.enregistrer("bouquet-99.jpg", b"\xff\xd8contenu")
    assert adresse == "/photos/bouquet-99.jpg"
    r = TestClient(create_app(acces_libre=True)).get(adresse)
    assert r.status_code == 200 and r.content == b"\xff\xd8contenu"


def test_cookie_de_session_distinct_de_celui_de_l_outil_interne(engine):
    r = TestClient(create_app()).post("/login", data={"password": "test"}, follow_redirects=False)
    assert "tc_session=" in r.headers["set-cookie"] and not r.headers["set-cookie"].startswith("session=")


def test_fichiers_statiques_servis_et_pas_d_evasion(engine):
    c = TestClient(create_app())
    r = c.get("/static/app.css")
    assert r.status_code == 200 and "text/css" in r.headers["content-type"]
    assert c.get("/static/../main.py").status_code == 404
    assert c.get("/static/%2e%2e/main.py").status_code == 404
    assert c.get("/photos/..%2fcoiffeurs.db").status_code == 404
