def test_page_protegee_redirige_vers_login(anon_client):
    r = anon_client.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"


def test_mauvais_mot_de_passe_refuse(anon_client):
    assert anon_client.post("/login", data={"password": "faux"}).status_code == 401


def test_bon_mot_de_passe_ouvre_la_session(anon_client):
    r = anon_client.post("/login", data={"password": "test"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/"


def test_sans_secret_key_la_cle_de_session_n_est_pas_devinable(monkeypatch):
    from coiffeurs import main
    monkeypatch.delenv("SECRET_KEY", raising=False)
    a, b = main.cle_de_session(), main.cle_de_session()
    assert a != "dev-seulement" and len(a) >= 32 and a == b      # aléatoire, stable pour le processus


def test_acces_libre_ouvre_l_appli_sans_mot_de_passe(anon_client, monkeypatch):
    monkeypatch.setenv("ACCES_LIBRE", "1")
    assert anon_client.get("/", follow_redirects=False).status_code == 200
    r = anon_client.get("/login", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/"


def test_sans_acces_libre_le_mot_de_passe_reste_exige(anon_client, monkeypatch):
    monkeypatch.setenv("ACCES_LIBRE", "0")
    assert anon_client.get("/", follow_redirects=False).status_code == 303
