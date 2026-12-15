from coiffeurs.feuille import construire
from coiffeurs import services
from tests.helpers import mouvement_de


def test_feuille_publique_sans_connexion(anon_client, tournee_validee):
    r = anon_client.get(f"/f/{tournee_validee.token}")
    assert r.status_code == 200
    assert "Feuille de route tournée 13" in r.text and "mercredi 6 janvier 2027" in r.text
    assert "MATIN" in r.text and "APRÈS-MIDI" in r.text
    assert "Check List contrôle qualité livraison" in r.text
    assert "06 00 00 00 01" in r.text and "Lauranne" in r.text


def test_feuille_sans_lien_vers_l_appli(anon_client, tournee_validee):
    html = anon_client.get(f"/f/{tournee_validee.token}").text
    assert 'href="/catalogue"' not in html and "/mouvements/" not in html


def test_jeton_inconnu(anon_client):
    assert anon_client.get("/f/nimportequoi").status_code == 404
    assert anon_client.get("/f/nimportequoi.pdf").status_code == 404


def test_plan_de_chargement_coherent(seede, tournee_validee):
    demi_journees = construire(seede, tournee_validee)
    assert [d.nom for d in demi_journees] == ["MATIN", "APRÈS-MIDI"]
    for dj in demi_journees:
        assert dj.passages and all(len(p.emporter) <= 5 for p in dj.passages)
        du_stock = sum(1 for a in dj.arrets for l in a.lignes if l.du_stock)
        assert sum(len(p.emporter) for p in dj.passages) == du_stock


def test_amene_et_recupere_par_arret(seede, tournee_validee):
    matin = construire(seede, tournee_validee)[0]
    republique = matin.arrets[0]
    assert republique.lieu == "Dessange République" and republique.lignes[0].recupere.numero == 60
    castalie = construire(seede, tournee_validee)[1].arrets[0]
    assert castalie.lieu == "Castalie" and len(castalie.lignes) == 3
    assert "hall" in castalie.lignes[0].consigne


def test_bouquet_sans_numero_ni_photo(anon_client, tournee_validee):
    assert "Bouquet de Noël sans numéro (Roquette)" in anon_client.get(f"/f/{tournee_validee.token}").text


def test_arret_sans_bouquet_reste_lisible(anon_client, seede):
    from datetime import date
    t = services.creer_tournee(seede, date(2027, 1, 6))
    m = mouvement_de(seede, t, "République")
    for _ in range(80):
        seede.expire_all()
        if seede.get(type(m), m.id).bouquet_pose_id is None:
            break
        services.refuser(seede, m.id, "pas_en_stock")
    r = anon_client.get(f"/f/{t.token}")
    assert r.status_code == 200 and "Aucun bouquet à poser" in r.text
    assert "Brouillon" in r.text                                 # tournée pas encore validée


def test_pdf(anon_client, tournee_validee):
    r = anon_client.get(f"/f/{tournee_validee.token}.pdf")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf" and r.content[:4] == b"%PDF"
    assert len(r.content) > 3000


def test_titre_amene_s_accorde():
    from coiffeurs.feuille import titre_amene
    assert titre_amene(1) == "Amène : 1 nouveau bouquet"
    assert titre_amene(5) == "Amène : 5 nouveaux bouquets"
    assert titre_amene(0) == "Amène : aucun nouveau bouquet"


def test_sans_contacts_configures_la_rubrique_disparait(anon_client, tournee_validee, monkeypatch):
    monkeypatch.setenv("CONTACTS", "")
    assert "Numéros à contacter" not in anon_client.get(f"/f/{tournee_validee.token}").text
