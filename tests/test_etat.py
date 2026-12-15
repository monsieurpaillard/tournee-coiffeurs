from tests.helpers import bouquet, emplacement


def test_etat_des_lieux_liste_dans_l_ordre(client_seede):
    html = client_seede.get("/").text
    assert html.index("Dessange République") < html.index("Camille Albane Roquette") < html.index("Castalie")
    assert "à confirmer" in html


def test_corriger_un_emplacement(client_seede, seede):
    r = client_seede.post(f"/etat/{emplacement(seede, 'Mozart')}", data={"numero": "30"}, follow_redirects=False)
    assert r.status_code == 303
    assert bouquet(seede, 30).statut == "en_place" and bouquet(seede, 24).statut == "atelier"


def test_numero_inconnu_refuse(client_seede, seede):
    r = client_seede.post(f"/etat/{emplacement(seede, 'Mozart')}", data={"numero": "999"})
    assert r.status_code == 400 and "existe pas dans le catalogue" in r.text
    assert bouquet(seede, 24).statut == "en_place"


def test_vider_un_emplacement(client_seede, seede):
    client_seede.post(f"/etat/{emplacement(seede, 'Mozart')}", data={"numero": ""})
    assert bouquet(seede, 24).statut == "atelier"
