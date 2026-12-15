import os

os.environ.setdefault("APP_PASSWORD", "test")
os.environ.setdefault("SECRET_KEY", "cle-de-test")
os.environ.setdefault("PHOTO_BACKEND", "local")
os.environ.setdefault("CONTACTS", "Romain 06 00 00 00 01;Lauranne 06 00 00 00 02")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from coiffeurs import db
from coiffeurs.main import create_app


@pytest.fixture()
def engine():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    db.Base.metadata.create_all(eng)
    db.configure(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def session(engine):
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    yield s
    s.close()


@pytest.fixture()
def anon_client(engine):
    return TestClient(create_app())


@pytest.fixture()
def client(engine):
    c = TestClient(create_app())
    c.post("/login", data={"password": "test"})
    return c


@pytest.fixture()
def seede(session):
    from coiffeurs.seed.seed import charger
    charger(session, None)
    return session


@pytest.fixture()
def client_seede(seede, client):
    return client


@pytest.fixture()
def tournee_validee(seede):
    """La tournée du 6 janvier 2027, tous arrêts validés."""
    from datetime import date
    from coiffeurs import services
    t = services.creer_tournee(seede, date(2027, 1, 6))
    for a in t.arrets:
        for m in a.mouvements:
            services.valider(seede, m.id)
    seede.refresh(t)
    return t
