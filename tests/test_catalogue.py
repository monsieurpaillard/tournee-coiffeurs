import io

from PIL import Image

from tests.helpers import bouquet


def jpeg():
    tampon = io.BytesIO()
    Image.new("RGB", (40, 60), (200, 120, 140)).save(tampon, "JPEG")
    return tampon.getvalue()


def test_catalogue_affiche_les_bouquets_et_leur_position(client_seede):
    html = client_seede.get("/catalogue").text
    assert "Bouquet 61" in html and "Henri IV" in html and "à l'atelier" in html


def test_ajouter_un_bouquet(client_seede, seede, tmp_path, monkeypatch):
    from coiffeurs import storage
    monkeypatch.setattr(storage, "DOSSIER_LOCAL", tmp_path)
    r = client_seede.post("/catalogue", data={"numero": "71", "couleurs": ["rose", "blanc"], "forme": "haut",
                                               "saison": "toutes"},
                          files={"photo": ("b.jpg", jpeg(), "image/jpeg")}, follow_redirects=False)
    assert r.status_code == 303
    b = bouquet(seede, 71)
    assert b.statut == "atelier" and b.photo and b.couleurs == ["rose", "blanc"] and b.forme == "haut"
    assert (tmp_path / "bouquet-71.jpg").exists()


def test_numero_deja_pris_refuse(client_seede):
    r = client_seede.post("/catalogue", data={"numero": "12", "saison": "toutes"})
    assert r.status_code == 400 and "existe déjà" in r.text


def test_etiquette_hors_vocabulaire_refusee(client_seede):
    r = client_seede.post("/catalogue", data={"numero": "72", "couleurs": ["fuchsia"], "saison": "toutes"})
    assert r.status_code == 400


def test_fichier_qui_n_est_pas_une_image_refuse(client_seede, seede):
    r = client_seede.post("/catalogue", data={"numero": "73", "saison": "toutes"},
                          files={"photo": ("x.jpg", b"pas une image", "image/jpeg")})
    assert r.status_code == 400 and "image" in r.text


def test_modifier_les_etiquettes(client_seede, seede):
    b = bouquet(seede, 60)
    r = client_seede.post(f"/catalogue/{b.id}", data={"couleurs": ["rouge"], "forme": "", "saison": "noel"},
                          follow_redirects=False)
    assert r.status_code == 303 and bouquet(seede, 60).saison == "noel"


def test_retirer_un_bouquet(client_seede, seede):
    b = bouquet(seede, 30)
    client_seede.post(f"/catalogue/{b.id}", data={"retirer": "1"})
    seede.expire_all()
    assert seede.get(type(b), b.id).statut == "retire"
