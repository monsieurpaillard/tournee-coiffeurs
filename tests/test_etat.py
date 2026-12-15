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


def test_vider_un_emplacement_demande_un_geste_explicite(client_seede, seede):
    client_seede.post(f"/etat/{emplacement(seede, 'Mozart')}", data={"vider": "1"})
    assert bouquet(seede, 24).statut == "atelier"


def test_corriger_sans_numero_ne_change_rien(client_seede, seede):
    r = client_seede.post(f"/etat/{emplacement(seede, 'République')}", data={"numero": ""}, follow_redirects=False)
    assert r.status_code == 303
    b = bouquet(seede, 60)
    assert b.statut == "en_place" and b.emplacement.lieu.nom == "Dessange République"


def test_confirmer_une_ligne_a_confirmer(client_seede, seede):
    from tests.helpers import lieu
    e = lieu(seede, "Roquette").emplacements[0]
    assert e.bouquets[0].a_confirmer
    client_seede.post(f"/etat/{e.id}", data={"confirmer": "1"})
    seede.expire_all()
    assert e.bouquets[0].a_confirmer is False and e.bouquets[0].statut == "en_place"
    assert "C'est bon" in client_seede.get("/").text or "C&#39;est bon" in client_seede.get("/").text


def test_corriger_l_etat_met_a_jour_la_tournee_en_preparation(client_seede, seede):
    from datetime import date
    from coiffeurs import services
    from tests.helpers import mouvement_de
    e = emplacement(seede, "République")
    client_seede.post(f"/etat/{e}", data={"vider": "1"})
    t = services.creer_tournee(seede, date(2027, 1, 6))
    assert mouvement_de(seede, t, "République").bouquet_repris_id is None
    client_seede.post(f"/etat/{e}", data={"numero": "60"})
    seede.expire_all()
    m = mouvement_de(seede, t, "République")
    assert m.bouquet_repris.numero == 60
    assert m.bouquet_pose is None or m.bouquet_pose.numero != 60
